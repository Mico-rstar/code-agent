# DMSClient 自动化工具使用指南 (v2.0)

`scripts/dms_client.py` 是 RedSQL 2.0 升级的核心工具，集成了参数聚合、Apollo 配置继承、查重及工单提交功能。

## 1. 核心工作流

### Phase 2.A: 自动化申请预览 (`batch-preview`)

**目的**：一次性识别应用下所有库的负责人、物理集群，并从 Apollo 继承连接池参数。

```bash
python scripts/dms_client.py batch-preview \
  --cookie "[COOKIE]" \
  --env "[ENV]" \
  --app-name "[APP_NAME]" \
  --apollo-id "[APOLLO_ID]" \
  --creator "[USERNAME]" \
  --items '[{"db": "db1", "cluster": "cls1", "old_id": "id1"}, ...]'
```

**关键输出解释**：
- `approvers`: 自动从 DMS 获取的 `dbOwner`。
- `secondary_approvers`: 自动从 Apollo 获取的 `admins`。
- `inherited_params`: 从 Apollo 命名空间 (`ds_mysql` 或 `application`) 继承的参数（如 `maximum_pool_size`, `connection_timeout`）。

### Phase 2.B: 执行工单提交 (`apply`)

**目的**：将用户确认后的完整 JSON Payload 发送给 DMS 接口创建审批流。

```bash
python scripts/dms_client.py apply \
  --cookie "[COOKIE]" \
  --env "[ENV]" \
  --payload '[CONFIRMED_JSON]'
```

## 2. 自动化继承逻辑 (Inheritance)

工具会尝试在 Apollo 的 `ds_mysql` 或 `application` 命名空间中寻找格式为 `db-mysql.{old_id}.{property}` 的配置项。

| Apollo Key 示例 | 继承后的 Payload 参数 | 备注 |
| :--- | :--- | :--- |
| `db-mysql.{id}.hikariConfig.maximumPoolSize` | `maximum_pool_size` | 自动转为 int |
| `db-mysql.{id}.hikariConfig.connectionTimeout` | `connection_timeout` | 自动转为 int |

## 3. 常见卡点与熔断

- **Missing Approvers**: 如果 `dbOwner` 为空，脚本返回 `ERROR`。**禁止提交**。
- **Missing Required Params**: 如果 `maximum_pool_size` 或 `connection_timeout` 无法从 Apollo 继承，脚本返回 `MISSING`。**必须手动补充**。
- **Tree Path Failure**: 如果应用名在服务树中无法匹配，脚本返回 `ERROR`。

## 4. 开发者参考

- **环境判断**：`SIT` 使用独立域名 `dms-sit.devops.xiaohongshu.com`；`BETA/PROD` 联动使用 `dms.devops.xiaohongshu.com`。
- **Payload 结构**：遵循 `dag_id: mysql_identifier_apply_v2` 的标准格式。
