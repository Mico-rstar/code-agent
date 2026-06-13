import json
import urllib.request
import urllib.parse
import argparse
import sys
import re
import time
from pathlib import Path

class DMSClient:
    """处理 DMS 平台自动化申请请求的专家客户端"""
    
    def __init__(self, cookie_str, env="SIT"):
        self.cookie = cookie_str
        self.env = env.upper()
        if self.env in ["PROD", "BETA"]:
            self.domain = "https://dms.devops.xiaohongshu.com"
        else:
            self.domain = "https://dms-sit.devops.xiaohongshu.com"
            
        self.cache_dir = Path("~/.redsql_upgrade_cache").expanduser()
        try:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
        except Exception:
            pass
        
    def _get_headers(self):
        return {
            "Cookie": self.cookie,
            "Content-Type": "application/json",
            "User-Agent": "RedSQL-Upgrade-Bot/2.0"
        }

    def _http_request(self, url, method="GET", data=None, retries=1, delay=3):
        """通用的 HTTP 请求封装，支持 GET/POST，带重试逻辑"""
        data_bytes = None
        if data:
            data_bytes = json.dumps(data).encode('utf-8')
            
        for i in range(retries + 1):
            req = urllib.request.Request(url, data=data_bytes, headers=self._get_headers(), method=method)
            try:
                with urllib.request.urlopen(req, timeout=30) as response:
                    content = response.read().decode('utf-8')
                    return json.loads(content) if content else {}
            except Exception as e:
                # 处理 HTTP 错误响应（如 400），尝试读取错误体
                if hasattr(e, 'read'):
                    try:
                        err_content = e.read().decode('utf-8')
                        if err_content:
                            return json.loads(err_content)
                    except Exception:
                        pass
                
                sys.stderr.write("DEBUG: {} {} failed (attempt {}/{}): {}\n".format(method, url, i+1, retries + 1, str(e)))
                if i < retries:
                    time.sleep(delay)
        return None

    def _http_get(self, url):
        return self._http_request(url, method="GET")

    def clean_identifier(self, raw_id):
        """
        万能清洗：从任何格式（JDBC URL、带后缀标识符等）中提取纯净的 1.0 标识符。
        """
        if not raw_id:
            return ""
        # 匹配标准的 4 段式 mysql@cluster@db@status，遇到 / 或 ? 或 空格停止
        match = re.search(r'(mysql@[^@\s\/\?]+@[^@\s\/\?]+@[^@\s\/\?]+)', raw_id)
        if match:
            return match.group(1)
        return raw_id

    def fetch_service_tree(self):
        url = "{}/dms-api/v1/base/get-scene-tree?type=prodline".format(self.domain)
        return self._http_get(url)

    def search_tree_path(self, app_name):
        raw_data = self.fetch_service_tree()
        if not raw_data:
            return None
        # 安全获取嵌套数据
        data_wrapper = raw_data.get("data") or {}
        root_node = data_wrapper.get("data")
        if not root_node:
            return None

        # 使用 list 模拟闭包状态，避免使用 nonlocal
        result_holder = [None]
        
        def _dfs(node):
            if node.get("name") == app_name or node.get("alias") == app_name:
                result_holder[0] = node.get("path")
                return True
            children = node.get("child")
            if isinstance(children, list):
                for child in children:
                    if _dfs(child):
                        return True
            return False

        _dfs(root_node)
        target_path_str = result_holder[0]
        if not target_path_str:
            return None
        parts = target_path_str.split(".")
        return [".".join(parts[:i]) for i in range(2, len(parts) + 1)]

    def get_db_detail(self, db_name, proxy_cluster_hint):
        api_env = "sit" if self.env == "SIT" else "prod"
        quoted_db = urllib.parse.quote(db_name)
        list_url = "{}/dms-api/v1/mysql/db-management/get-db-list?keyword={}&env={}&type=my".format(
            self.domain, quoted_db, api_env
        )
        
        res_data = self._http_get(list_url)
        if res_data and res_data.get("code") == 0:
            for cand in (res_data.get("data") or []):
                if cand.get("dbname") == db_name:
                    db_id = cand.get("id")
                    detail_url = "{}/dms-api/v1/mysql/base/get-db-detail-by-id?id={}&env={}".format(
                        self.domain, db_id, api_env
                    )
                    detail_res = self._http_get(detail_url)
                    if detail_res and detail_res.get("code") == 0:
                        d = detail_res.get("data") or {}
                        if not proxy_cluster_hint or d.get("proxyCluster") == proxy_cluster_hint:
                            db_meta = d.get("db") or {}
                            owner_str = db_meta.get("dbOwner") or ""
                            return {
                                "approvers": [o.strip() for o in owner_str.split(",") if o.strip()],
                                "physical_cluster": db_meta.get("clusterName"),
                                "proxy_cluster": d.get("proxyCluster")
                            }
        return None

    def get_apollo_admins(self, app_id):
        url = "{}/dms-api/v1/base/get-apollo-app-info-by-appid?app_id={}&country_code=CN".format(
            self.domain, app_id
        )
        res_data = self._http_get(url)
        if res_data and res_data.get("code") == 0 and res_data.get("data"):
            first_app = res_data["data"][0] or {}
            admins = first_app.get("admins") or []
            return [email.split('@')[0] for email in admins if email]
        return []

    def get_apollo_env_clusters(self, app_id):
        url = "{}/dms-api/v1/base/get-apollo-app-env-clusters?appid={}&country_code=CN".format(
            self.domain, app_id
        )
        res_data = self._http_get(url)
        if res_data and res_data.get("code") == 0:
            return res_data.get("data") or []
        return []

    def get_apollo_namespace_info(self, app_id, env, cluster, namespace):
        params = urllib.parse.urlencode({
            "appid": app_id,
            "env": env,
            "cluster_name": cluster,
            "namespace": namespace,
            "country_code": "CN"
        })
        url = "{}/dms-api/v1/base/get-apollo-namespace-info?{}".format(self.domain, params)
        res_data = self._http_get(url)
        if res_data and res_data.get("code") == 0:
            return res_data.get("data")
        return None

    def get_base_packages(self, app_id, old_ids, env):
        """从 Apollo 批量抓取 basePackages 配置"""
        if not old_ids:
            return {}
        
        # 将传入的 old_ids 统一转换为列表处理
        if isinstance(old_ids, str):
            try:
                id_list = json.loads(old_ids)
            except Exception:
                id_list = [old_ids]
        else:
            id_list = old_ids

        # 清洗标识符并构建 Target Keys 映射
        # key_to_orig: { "db-mysql.mysql@xxx.basePackages": "com.xxx" }
        key_to_orig = {}
        for oid in id_list:
            clean_id = self.clean_identifier(oid)
            if clean_id:
                target_key = "db-mysql.{}.basePackages".format(clean_id)
                key_to_orig[target_key] = oid

        apollo_env = "BETA" if env == "BETA" else ("PRO" if env == "PROD" else "SIT")
        results = {oid: None for oid in id_list}
        
        found_count = 0
        total_targets = len(key_to_orig)

        for ns in ["ds_mysql", "application"]:
            if found_count >= total_targets:
                break
                
            data = self.get_apollo_namespace_info(app_id, apollo_env, "default", ns)
            if not data:
                continue
            
            items = data.get("items") or []
            for item in items:
                key = item.get("key")
                if key in key_to_orig:
                    orig_id = key_to_orig[key]
                    if results[orig_id] is None:
                        results[orig_id] = item.get("value")
                        found_count += 1
                        if found_count >= total_targets:
                            break
        return results

    def get_db_connect_info(self, db_name, cluster_name, target_mode):
        params = urllib.parse.urlencode({
            "dbname": db_name,
            "cluster_name": cluster_name
        })
        url = "{}/dms-api/v1/base/get-db-connect-info?{}".format(self.domain, params)
        res_data = self._http_get(url)
        if res_data and res_data.get("code") == 0 and res_data.get("data"):
            # 精确匹配 mode (online/offline)
            for item in res_data["data"]:
                if item and item.get("mode") == target_mode:
                    return item
        return None

    def inherit_params(self, app_id, old_id, env_clusters):
        inherited = {}
        if not old_id:
            return inherited
        
        # 核心逻辑：万能清洗提取纯净的标识符作为 Apollo Key
        clean_id = self.clean_identifier(old_id)
        
        mapping = {
            "urlparams": "url_params",
            "hikariConfig.connectionTimeout": "connection_timeout",
            "hikariConfig.idleTimeout": "idle_timeout",
            "hikariConfig.minimumIdle": "minimum_idle",
            "hikariConfig.isAutoCommit": "is_auto_commit",
            "hikariConfig.maxLifetime": "max_lifetime",
            "hikariConfig.maximumPoolSize": "maximum_pool_size"
        }

        ref_env = env_clusters[0]['env']
        apollo_env = "BETA" if ref_env == "BETA" else ("PRO" if ref_env == "PROD" else "SIT")
        
        for ns in ["ds_mysql", "application"]:
            data = self.get_apollo_namespace_info(app_id, apollo_env, "default", ns)
            if not data:
                continue
            
            items = data.get("items") or []
            prefix = "db-mysql.{}.".format(clean_id)
            
            for item in items:
                k = item.get("key") or ""
                if k.startswith(prefix):
                    prop_name = k[len(prefix):]
                    if prop_name in mapping:
                        val = item.get("value")
                        target_key = mapping[prop_name]
                        if any(x in target_key for x in ["timeout", "size", "idle", "lifetime"]):
                            try:
                                inherited[target_key] = int(val)
                            except (ValueError, TypeError):
                                pass
                        elif "is_auto_commit" in target_key:
                            inherited[target_key] = str(val).lower() == "true"
                        else:
                            inherited[target_key] = val
            # 如果在当前 namespace 找到了部分参数，继续找，直到 mapping 中的参数都找齐或找完所有 namespace
            if len(inherited) == len(mapping):
                break

        # 校验：如果 mapping 中的任何一个参数缺失，直接报错中止
        missing_props = [k for k in mapping.values() if k not in inherited]
        if missing_props:
            raise ValueError("继承参数失败：标识符 {} 在 Apollo (AppId: {}, Env: {}) 中缺失必要配置项: {}".format(
                clean_id, app_id, apollo_env, missing_props
            ))
            
        return inherited

    def get_existing_identifiers(self, db_name, cluster_name):
        params = urllib.parse.urlencode({
            "db_type": "mysql",
            "db_name": db_name,
            "cluster_name": cluster_name
        })
        url = "{}/dms-api/v1/base/get-db-identifier-list?{}".format(self.domain, params)
        res_data = self._http_get(url)
        if res_data and res_data.get("code") == 0:
            return res_data.get("data") or []
        return []

    def prepare_payload(self, creator, proxy_cluster, db, app_id, app_name, old_id=None):
        existing_identifiers = self.get_existing_identifiers(db, proxy_cluster)
        
        targets = ["SIT"] if self.env == "SIT" else ["BETA", "PROD"]
        matches = []
        for t in targets:
            env_prefix = "BETA" if t == "BETA" else ("PRO" if t == "PROD" else "SIT")
            
            match = next((id_info for id_info in (existing_identifiers or [])
                        if id_info.get("dbname") == db 
                        and id_info.get("clusterName") == proxy_cluster
                        and id_info.get("apolloAppId") == app_id
                        and (id_info.get("apolloAppEnv") or "").startswith("{}/".format(env_prefix))
                        and str(id_info.get("version")) == "2.0"), None)
            if match:
                matches.append({"env": t, "identifier": match.get("connectIdentifier")})
        
        if len(matches) == len(targets):
            ids_str = ", ".join(["{}:{}".format(m['env'], m['identifier']) for m in matches])
            return {
                "status": "EXISTED", 
                "message": "库 {} 在 {} 集群下已存在 2.0 标识符: {}，无需重复申请。".format(db, proxy_cluster, ids_str)
            }

        db_info = self.get_db_detail(db, proxy_cluster)
        if not db_info or not db_info.get('approvers'):
            return {
                "status": "ERROR", 
                "message": "无法通过 /get-db-list 获取 {} 的详情。这通常是因为该库不存在，或者当前登录用户缺少该库的查询权限，请前往 DMS 确认。".format(db)
            }

        admins = self.get_apollo_admins(app_id)
        if not admins:
            return {"status": "ERROR", "message": "无法通过 /get-apollo-app-info-by-appid 获取应用 {} 的负责人".format(app_id)}

        tree_path = self.search_tree_path(app_name)
        if not tree_path:
            return {"status": "ERROR", "message": "在 /get-scene-tree 中找不到应用 {}".format(app_name)}

        a_envs = self.get_apollo_env_clusters(app_id)
        if not a_envs:
            return {"status": "ERROR", "message": "应用 {} 在 Apollo 中未配置任何环境信息，无法确定集群范围".format(app_id)}

        env_clusters = []
        for t in targets:
            ak = "BETA" if t == "BETA" else ("PRO" if t == "PROD" else "SIT")
            found_env = next((e for e in a_envs if e.get("env") == ak), None)
            if not found_env or not (found_env.get("clusters")):
                return {"status": "ERROR", "message": "应用 {} 缺少 Apollo {} 环境或集群配置".format(app_id, ak)}
            # 填充以接口返回的 env 为准（例如 PROD 对应 PRO）
            env_clusters.append({"env": found_env.get("env"), "cluster": found_env.get("clusters")})

        # 5. 连接与模式渲染 (从 old_id 提取期望的 mode)
        target_mode = "online"
        clean_old_id = self.clean_identifier(old_id)
        if clean_old_id:
            if "@offline" in clean_old_id.lower():
                target_mode = "offline"
            elif "@online" in clean_old_id.lower():
                target_mode = "online"

        conn = self.get_db_connect_info(db, db_info['proxy_cluster'], target_mode)
        if not conn:
            return {
                "status": "ERROR", 
                "message": "无法获取库 {} 在模式 [{}] 下的连接信息 (accessType/mode)".format(db, target_mode)
            }
        
        inherited = self.inherit_params(app_id, old_id, env_clusters)
        
        params = {
            "apollo_appid": app_id, "dbname": db, "cluster_name": db_info['proxy_cluster'],
            "tree_path": tree_path, "env_clusters": env_clusters,
            "access_type": "eds", "mode": conn.get("mode"),
            "programming_language": "java", "change_by": "{}@xiaohongshu.com".format(creator), "cluster_group": ""
        }
        params.update(inherited)

        if "url_params" in params and params["url_params"] and "?" in str(params["url_params"]):
            url_p_str = str(params["url_params"])
            if not url_p_str.startswith("{}?".format(db)):
                params["url_params"] = "{}?{}".format(db, url_p_str.split('?', 1)[1])

        req_keys = ["url_params", "maximum_pool_size", "connection_timeout", "access_type", "mode",
                    "idle_timeout", "minimum_idle", "is_auto_commit", "max_lifetime", "change_by"]
        missing = [k for k in req_keys if params.get(k) is None]
        if missing:
            return {"status": "MISSING", "keys": missing, "params": params}

        payload = {
            "title": "申请MySQL连接标识符", 
            "description": "{}集群{}库申请标识符".format(params['cluster_name'], db),
            "creator": creator, 
            "approvers": db_info['approvers'], 
            "secondary_approvers": admins,
            "dag_id": "mysql_identifier_apply_v2", 
            "cluster": db_info['physical_cluster'],
            "db_type": "MySQL", 
            "db": db,
            "rcm_params": {"operation_type": "创建", "change_title": "创建连接标识符"},
            "params": params, 
            "identifier_version": 2
        }
        return {"status": "SUCCESS", "payload": payload}

    def submit(self, payload):
        """提交单个工单 Payload"""
        # 参数全量性校验（兜底）
        required_top = ["creator", "approvers", "secondary_approvers", "db", "cluster", "params"]
        missing_top = [k for k in required_top if k not in payload or not payload[k]]
        if missing_top:
            sys.stderr.write("ERROR: 提交工单失败，Payload 缺失顶层必填字段: {}\n".format(missing_top))
            return None
        
        params = payload.get("params") or {}
        required_params = [
            "apollo_appid", "dbname", "cluster_name", "tree_path", "env_clusters", 
            "access_type", "mode", "url_params", "maximum_pool_size", "connection_timeout",
            "idle_timeout", "minimum_idle", "is_auto_commit", "max_lifetime", "change_by"
        ]
        missing_params = [k for k in required_params if k not in params or params[k] is None]
        if missing_params:
            sys.stderr.write("ERROR: 提交工单失败，Payload params 缺失必填字段: {}\n".format(missing_params))
            return None

        url = "{}/dms-api/v1/workflow-core/base/create-flow".format(self.domain)
        res = self._http_request(url, method="POST", data=payload, retries=1, delay=3)
        if res and res.get("code") == 0:
            return (res.get("data") or {}).get("id")
        return None

    def confirm_flow(self, flow_id):
        """自动确认工单（仅限生产环境）"""
        url = "{}/dms-api/v1/workflow-core/base/mark-step-state".format(self.domain)
        payload = {
            "flow_id": int(flow_id),
            "task_id": "wait_confirm",
            "state": "success",
            "comment": "变更完成",
            "operate_log_title": "变更完成"
        }
        res = self._http_request(url, method="POST", data=payload)
        if not res:
            return False
            
        # 情况 1: 直接确认成功
        if res.get("code") == 0:
            return True
            
        # 情况 2: 用户已确认或系统正在处理中（400 错误但 userMessage 包含特定提示）
        if res.get("code") == 400 and "加速处理" in res.get("userMessage", ""):
            return True
            
        return False

    def get_apollo_identifiers(self, app_id, env):
        identifiers = []
        apollo_env = "BETA" if env == "BETA" else ("PRO" if env == "PROD" else "SIT")
        
        for ns in ["ds_mysql", "application"]:
            data = self.get_apollo_namespace_info(app_id, apollo_env, "default", ns)
            if not data:
                continue
            
            items = data.get("items") or []
            for item in items:
                key = item.get("key") or ""
                # 直接从 Key 中提取，严格匹配 db-mysql.mysql@... 格式
                if key.startswith("db-mysql.mysql@"):
                    # 匹配 mysql@ 段，遇到点号（.）停止，确保只提取标识符部分
                    match = re.search(r'(mysql@[^@\s\.]+@[^@\s\.]+@[^@\s\.]+)', key)
                    if match:
                        m = match.group(1)
                        if '@v2' not in m:
                            identifiers.append(m)
        return list(set(identifiers))

    def prepare_batch_payloads(self, creator, app_id, app_name, db_items, is_utils_mysql=False):
        if is_utils_mysql:
            envs_to_check = ["SIT"] if self.env == "SIT" else ["BETA", "PROD"]
            for e in envs_to_check:
                apollo_ids = self.get_apollo_identifiers(app_id, e)
                for aid in apollo_ids:
                    parts = aid.split('@')
                    if len(parts) >= 4:
                        db_name = parts[2]
                        cluster_name = parts[1]
                        if not any(it.get('old_id') == aid for it in db_items):
                            db_items.append({"db": db_name, "cluster": cluster_name, "old_id": aid})

        results = []
        tree_path = self.search_tree_path(app_name)
        if not tree_path:
            return {"status": "ERROR", "message": "在服务树中找不到应用: {}".format(app_name)}

        for item in db_items:
            res = self.prepare_payload(
                creator=creator,
                proxy_cluster=item.get("cluster"),
                db=item.get("db"),
                app_id=app_id,
                app_name=app_name,
                old_id=item.get("old_id")
            )
            results.append(res)
        
        return {"status": "BATCH_SUCCESS", "results": results}

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="RedSQL 2.0 自动化申请专家工具")
    subparsers = parser.add_subparsers(dest="cmd", help="子命令")
    
    bp = subparsers.add_parser("batch-preview", help="聚合应用下所有库表的申请参数并生成预览 Payload")
    bp.add_argument("--cookie", required=True)
    bp.add_argument("--env", required=True, choices=["SIT", "PROD"])
    bp.add_argument("--app-name", required=True)
    bp.add_argument("--apollo-id", required=True)
    bp.add_argument("--creator", required=True)
    bp.add_argument("--items", required=True)
    bp.add_argument("--is-utils-mysql", action="store_true")

    ba = subparsers.add_parser("batch-apply", help="将确认后的 Payload 数组批量提交至 DMS")
    ba.add_argument("--cookie", required=True)
    ba.add_argument("--env", required=True)
    ba.add_argument("--payloads", required=True, help="JSON 数组字符串，包含多个工单 Payload")

    li = subparsers.add_parser("list-identifiers", help="获取已有的 2.0 标识符列表")
    li.add_argument("--cookie", required=True)
    li.add_argument("--env", required=True, choices=["SIT", "BETA", "PROD"])
    li.add_argument("--apollo-id", required=True)
    li.add_argument("--items", required=True)

    gbp = subparsers.add_parser("get-base-packages", help="从 Apollo 批量抓取标识符的 basePackages")
    gbp.add_argument("--cookie", required=True)
    gbp.add_argument("--env", required=True, choices=["SIT", "BETA", "PROD"])
    gbp.add_argument("--apollo-id", required=True)
    gbp.add_argument("--old-ids", required=True, help="1.0 标识符列表 (JSON 数组) 或单个字符串")

    bc = subparsers.add_parser("batch-confirm", help="批量自动确认工单 (仅限生产环境)")
    bc.add_argument("--cookie", required=True)
    bc.add_argument("--flow-ids", required=True, help="工单 ID 列表 (JSON 数组)")

    args = parser.parse_args()
    if not args.cmd:
        parser.print_help()
        sys.exit(0)

    client = DMSClient(args.cookie, args.env)
    
    try:
        if args.cmd == "batch-preview":
            items_data = json.loads(args.items)
            res_bp = client.prepare_batch_payloads(args.creator, args.apollo_id, args.app_name, items_data, is_utils_mysql=args.is_utils_mysql)
            sys.stdout.write(json.dumps(res_bp, ensure_ascii=False) + "\n")
        elif args.cmd == "batch-apply":
            payloads = json.loads(args.payloads)
            flow_ids = []
            for i, p in enumerate(payloads):
                if i > 0:
                    time.sleep(1)
                fid = client.submit(p)
                flow_ids.append(fid)
            sys.stdout.write(json.dumps({"flow_ids": flow_ids}, ensure_ascii=False) + "\n")
        elif args.cmd == "list-identifiers":
            items_li = json.loads(args.items)
            v2_results = []
            
            # 精准环境映射
            env_map = {
                "SIT": "SIT/",
                "BETA": "BETA/",
                "PROD": "PRO/"
            }
            target_prefix = env_map.get(args.env)
            
            for item in items_li:
                db = item['db']
                cluster = item['cluster']
                ids_li = client.get_existing_identifiers(db, cluster)
                
                matches = []
                for id_info in (ids_li or []):
                    if (str(id_info.get("version")) == "2.0" and 
                        id_info.get("apolloAppId") == args.apollo_id and 
                        (id_info.get("apolloAppEnv") or "").startswith(target_prefix)):
                        matches.append(id_info)
                
                if matches:
                    # 如果有多个，取最新的一个
                    matches.sort(key=lambda x: x.get("updateTime", ""), reverse=True)
                    best_match = matches[0]
                    v2_results.append(best_match)
            
            sys.stdout.write(json.dumps(v2_results, ensure_ascii=False) + "\n")
        elif args.cmd == "get-base-packages":
            base_pkgs = client.get_base_packages(args.apollo_id, args.old_ids, args.env)
            sys.stdout.write(json.dumps(base_pkgs, ensure_ascii=False) + "\n")
        elif args.cmd == "batch-confirm":
            f_ids = json.loads(args.flow_ids)
            confirm_results = {}
            for fid in f_ids:
                success = client.confirm_flow(fid)
                confirm_results[fid] = "SUCCESS" if success else "FAILED"
            sys.stdout.write(json.dumps(confirm_results, ensure_ascii=False) + "\n")
    except Exception as global_e:
        sys.stderr.write(json.dumps({"status": "CRASH", "message": str(global_e)}) + "\n")
        sys.exit(1)
