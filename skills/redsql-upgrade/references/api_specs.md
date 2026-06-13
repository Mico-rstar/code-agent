# DMS API 响应规范参考 (API Response Specs)

本文件用于记录 `dms_client.py` 调用的 DMS 平台接口真实响应格式，供 AI 逻辑分析及开发者参考。

## 1. get-db-identifier-list
**用途**: 检查已存在的 1.0/2.0 标识符。
**URL**: `/dms-api/v1/base/get-db-identifier-list?db_type=mysql&db_name={db}&cluster_name={cluster}`
**响应样例**:
```json
{
    "code": 0,
    "data": [
        {
            "dbname": "sample_db",
            "clusterName": "biz_sit",
            "connectIdentifier": "mysql@biz_sit@sample_db@online",
            "version": "1.0",
            "apolloAppId": "Sample-App",
            "isEnabled": 1
        },
        {
            "dbname": "sample_db",
            "clusterName": "biz_sit",
            "connectIdentifier": "mysql@biz_sit@sample_db@random@online@v2",
            "version": "2.0",
            "isEnabled": 1
        }
    ]
}
```

## 2. get-db-connect-info
**用途**: 获取数据库底层连接信息（如 accessType），用于提交申请单。
**URL**: `/dms-api/v1/base/get-db-connect-info?dbname={db}&cluster_name={cluster}`
**响应样例**:
```json
{
    "code": 0,
    "data": [
        {
            "id": 12345,
            "clusterName": "biz_sit",
            "accessType": "eds",
            "address": "myhub-staging-biz",
            "dbname": "sample_db",
            "mode": "online"
        }
    ]
}
```

## 3. get-scene-tree
**用途**: 同步服务树，获取应用对应的 tree_path。
**URL**: `/dms-api/v1/base/get-scene-tree?type=prodline`
**响应样例**:
```json
{
    "code": 0,
    "data": {
        "data": {
            "name": "xhs",
            "path": "root",
            "child": [
                {
                    "name": "biz_line",
                    "path": "root.biz_line",
                    "child": [
                        {
                            "name": "app_name",
                            "path": "root.biz_line.sub_biz.app_name",
                            "alias": "root.biz_line.sub_biz.app_name",
                            "child": null
                        }
                    ]
                }
            ]
        }
    }
}
```

## 4. get-apollo-app-env-clusters
**用途**: 获取 Apollo 环境与集群配置，用于填充申请单的 `env_clusters`。
**URL**: `/dms-api/v1/base/get-apollo-app-env-clusters?appid={appid}&country_code=CN`
**响应样例**:
```json
{
    "code": 0,
    "data": [
        {
            "env": "DEV",
            "clusters": ["default"]
        },
        {
            "env": "SIT",
            "clusters": ["default"]
        },
        {
            "env": "PRO",
            "clusters": ["default", "other-cluster"]
        }
    ]
}
```

## 5. get-apollo-namespace-info
**用途**: 获取指定 Namespace 的配置项，用于继承旧标识符的连接池参数（如 `maximumPoolSize`, `urlparams` 等）。
**URL**: `/dms-api/v1/base/get-apollo-namespace-info?appid={appid}&env={env}&cluster_name={cluster}&namespace={ns}&country_code=CN`
**响应关键结构**:
- `data.items`: 包含 `key` 和 `value` 的列表。
- 逻辑：匹配 `db-mysql.{old_id}.{property}` 格式的 key 并提取。

## 6. get-apollo-app-info-by-appid
**用途**: 获取 Apollo 应用详情，提取 `admins` 作为申请单的 `secondary_approvers`。
**URL**: `/dms-api/v1/base/get-apollo-app-info-by-appid?app_id={appid}&country_code=CN`
**响应关键结构**:
- `data[0].admins`: 包含负责人邮箱的列表，需提取前缀用户名。

## 7. get-db-list
**用途**: 根据关键字搜索数据库。
**URL**: `/dms-api/v1/mysql/db-management/get-db-list?keyword={db}&env={env}&type=my`
**响应关键结构**:
- `data`: 一个包含数据库信息的列表。
- 注意：此处的 `cluster_name` 可能是物理集群名（如 `biz_sit_single`）。

## 8. get-db-detail-by-id
**用途**: 获取数据库详细元数据，包含代理集群名。
**URL**: `/dms-api/v1/mysql/base/get-db-detail-by-id?id={id}&env={env}`
**响应关键结构**:
- `data.proxyCluster`: 代理集群名（如 `biz_sit`），对应业务侧常用的 `cluster_name`。
- `data.db.dbOwner`: 数据库负责人（第一审批人）。

## 9. create-flow (提交申请单)
**用途**: 提交 2.0 标识符申请流程。
**URL**: `/dms-api/v1/workflow-core/base/create-flow` (POST)
**Payload 关键字段**:
- `mode`: "online" 或 "offline" (由外部参数决定)。
- `tree_path`: 节点名数组，例如 `["biz_line", "sub_biz", "app_name"]`。
- `identifier_version`: 2 (固定值)。
