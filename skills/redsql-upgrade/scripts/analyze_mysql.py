import os
import re
import sys

def analyze_pom(pom_path):
    """识别连接方案与版本"""
    schemes = set()
    is_utils_mysql = False
    if not os.path.exists(pom_path):
        return schemes, False
    try:
        with open(pom_path, 'r', encoding='utf-8') as f:
            content = f.read()
            if 'utils-mysql' in content:
                schemes.add('utils-mysql')
                is_utils_mysql = True
            if 'myhub-springboot-starter' in content:
                schemes.add('myhub-springboot-starter')
            if 'redsql-spring-boot-starter' in content:
                schemes.add('redsql-spring-boot-starter')
            if 'infra-root-pom' in content:
                schemes.add('infra-root-pom')
    except:
        pass
    return schemes, is_utils_mysql

def infer_env(filename):
    fn = filename.lower()
    if '-sit' in fn: return 'SIT'
    if '-beta' in fn: return 'BETA'
    if '-prod' in fn: return 'PROD'
    if '-test' in fn: return 'TEST'
    return 'Common'

def parse_identifier_components(value, env_hint):
    # 1. 优先处理复杂的 jdbc:mysql:identifier://mysql@cluster@db@status/db 模式
    # 支持可选的查询参数 (?:\?.*)?
    m_jdbc = re.match(r'^jdbc:mysql:identifier://([^/]+)/([^?\s]+)(?:\?.*)?$', value)
    if m_jdbc:
        inner_id = m_jdbc.group(1)
        real_db = m_jdbc.group(2)
        # 再次解析内部的标识符部分 (严格 1.0 格式)
        m_inner = re.match(r'^mysql@([^@\s]+)@([^@\s]+)@([^@\s]+)$', inner_id)
        if m_inner:
            return {"cluster": m_inner.group(1), "db": real_db, "status": m_inner.group(3), "env": env_hint}
        else:
            return {"cluster": inner_id, "db": real_db, "status": "Online", "env": env_hint}

    # 2. 匹配标准的 1.0 标识符模式 (严格 4 段式)
    m1 = re.match(r'^mysql@([^@\s]+)@([^@\s]+)@([^@\s]+)$', value)
    if m1:
        return {"cluster": m1.group(1), "db": m1.group(2), "status": m1.group(3), "env": env_hint}
    
    if value.startswith('${'):
        return {"cluster": "See_Apollo", "db": "See_Apollo", "status": "Placeholder", "env": env_hint}
    return None

def find_identifiers_in_file(file_path):
    found = []
    env_hint = infer_env(os.path.basename(file_path))
    # 使用更宽泛的捕获正则，避免截断标识符
    # 匹配规则：遇到空格、引号、逗号、括号等常见分隔符停止
    pattern = re.compile(r'(jdbc:mysql:identifier://[^\s,"\'\'><()]+|mysql@[^\s,"\'\'><()]+|\$\{mysql_identifier_[^}]+\})')
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
            # 使用 finditer 获取所有匹配
            for match in pattern.finditer(content):
                m = match.group(0)
                # 严格跳过 2.0：包含 @v2 或总段数 >= 6 (即 @ 数量 >= 5)
                if '@v2' in m or m.count('@') >= 5:
                    continue
                
                comp = parse_identifier_components(m, env_hint)
                if comp:
                    # 计算行号
                    line_no = content.count('\n', 0, match.start()) + 1
                    found.append({
                        "value": m,
                        "env": comp['env'],
                        "cluster": comp['cluster'],
                        "db": comp['db'],
                        "status": comp['status'],
                        "line": line_no,
                        "file_path": file_path
                    })
    except:
        pass
    return found


def abbreviate_path(rel_path):
    """保持完整路径显示，禁止任何省略"""
    return rel_path

def find_apollo_id(resources_root):
    """尝试在 resources 目录下寻找 app.id"""
    app_props = os.path.join(resources_root, "META-INF", "app.properties")
    if os.path.exists(app_props):
        try:
            with open(app_props, 'r', encoding='utf-8') as f:
                content = f.read()
                match = re.search(r'app\.id\s*=\s*([^\s#]+)', content)
                if match:
                    return match.group(1)
        except:
            pass
    return None

def analyze_project(root_dir):
    all_schemes = set()
    app_contexts = {} # resources_root -> {apollo_id, items, schemes, is_utils_mysql}
    pom_data = [] # List of (dir, schemes, is_utils)
    
    # 第一步：收集所有应用入口和 POM 信息
    for root, dirs, files in os.walk(root_dir):
        if any(exc in root for exc in ['target', '.git', '.idea', 'node_modules', 'test']):
            continue
            
        if any(f.startswith('application') and f.endswith(('.yml', '.yaml', '.properties')) for f in files):
            res_root = root
            if res_root not in app_contexts:
                app_contexts[res_root] = {"apollo_id": find_apollo_id(res_root), "items": [], "schemes": set(), "is_utils_mysql": False}
        
        if 'pom.xml' in files:
            s, is_utils = analyze_pom(os.path.join(root, 'pom.xml'))
            all_schemes.update(s)
            pom_data.append((root, s, is_utils))

    # 第二步：将 POM 方案关联到所属的应用入口
    for res_root in app_contexts:
        for pom_dir, s, is_utils in pom_data:
            # 如果 res_root 在 pom_dir 目录下，说明受该 POM 影响
            if res_root.startswith(pom_dir):
                app_contexts[res_root]["schemes"].update(s)
                app_contexts[res_root]["is_utils_mysql"] = app_contexts[res_root]["is_utils_mysql"] or is_utils

    # 第三步：扫描项目内所有配置，将其归类到最近的“应用入口”
    for root, dirs, files in os.walk(root_dir):
        if any(exc in root for exc in ['target', '.git', '.idea', 'node_modules', 'test']):
            continue
        for file in files:
            if file.endswith(('.yml', '.yaml', '.properties', '.xml')):
                file_path = os.path.join(root, file)
                ids = find_identifiers_in_file(file_path)
                if ids:
                    # 找到该文件所属的应用上下文（向上找最近的 resources 根，且该根曾被标记为应用入口）
                    best_context = None
                    current_parent = root
                    while current_parent != os.path.dirname(root_dir):
                        if current_parent in app_contexts:
                            best_context = current_parent
                            break
                        current_parent = os.path.dirname(current_parent)
                    
                    if best_context:
                        for item in ids:
                            rel_file_path = os.path.relpath(file_path, root_dir)
                            item['display_path'] = abbreviate_path(rel_file_path)
                            app_contexts[best_context]["items"].append(item)
                            
    return all_schemes, app_contexts

if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(1)
    project_root = sys.argv[1]
    schemes, config_map = analyze_project(project_root)
    
    print(f"FOUND_SCHEMES: {','.join(schemes) if schemes else 'None'}")
    print(f"INFRA_ROOT_POM_DETECTED: {'YES' if 'infra-root-pom' in schemes else 'NO'}")
    
    idx = 1
    for context_path, data in config_map.items():
        if not data['items'] and not data['is_utils_mysql']: continue # 忽略没有标识符且不是 utils-mysql 的应用
        
        rel_context = os.path.relpath(context_path, project_root)
        scheme_str = ",".join(data['schemes']) if data['schemes'] else "None"
        print(f"APP_ENTRY | Idx:{idx} | Path:{rel_context} | ApolloId:{data['apollo_id'] if data['apollo_id'] else 'MISSING'} | Schemes:{scheme_str} | IsUtilsMysql:{data['is_utils_mysql']}")
        
        items = data['items']
        ENV_ORDER = {'SIT': 0, 'BETA': 1, 'PROD': 2, 'TEST': 3, 'Common': 4}
        items.sort(key=lambda x: (ENV_ORDER.get(x['env'], 99), x['cluster'], x['db']))
        
        for item in items:
            print(f"ID_ROW | AppIdx:{idx} | Env:{item['env']} | Cluster:{item['cluster']} | Database:{item['db']} | Status:{item['status']} | Identifier:{item['value']} | Location:{item['display_path']}:{item['line']}")
        idx += 1
