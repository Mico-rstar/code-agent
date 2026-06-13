---
name: redsql-upgrade-v2
description: "MySQL 数据库连接升级工具。用于将 Java 项目中的 MySQL 连接从旧方案升级到最新的 redsql-spring-boot-starter + 2.0 标识符。支持自动扫描、手动/自动化申请标识符及代码改造。触发词：MySQL升级、RedSQL升级、数据库连接升级、2.0标识符。"
---

# RedSQL 2.0 升级导航 (标准化工作流)

**⚠️ 参数获取与展示准则 (Zero-Omission Policy):**
1.  **全量展示铁律**：在任何阶段生成的表格（包括 Phase 1 的审计表 and Phase 2 的参数预览表）必须**完整展示**所有内容。**严禁**使用省略号（`...`）、截断或隐藏任何技术字段。必须原样显示：完整的文件路径、完整的 `approvers` 列表、完整的 `params` 字典内容。
2.  **禁止自我排查 (No Self-Troubleshooting)**：如果脚本执行出现任何非 SUCCESS 状态（如 `ERROR`, `MISSING`, `CRASH`），**你绝对禁止尝试自行修复脚本逻辑、绝对禁止通过搜索代码来猜测缺失的参数**。你必须将脚本返回的错误原因完整告知用户，由用户检查权限或配置。
3.  **缺失即封杀 (Hard Stop)**：如果有任何信息缺失（如：`approvers` 为空、Apollo 缺少连接池参数、服务树路径匹配失败），**你绝对禁止向用户展示工单预览，也绝对禁止提交工单**。你必须立即停止当前流程，明确指出缺失的字段，并提示用户补充。
3.  **`approvers` (第一审批人)**：必须为 **DMS 数据库负责人 (dbOwner)**。AI 应通过 `get_db_detail_by_id` 接口获取该字段，禁止使用任何默认值或兜底。
4.  **`secondary_approvers` (第二审批人)**：必须为 **Apollo 应用负责人 (admins)**。AI 应通过 `get-apollo-app-info-by-appid` 接口获取，禁止猜测。
5.  **环境隔离铁律 (Environment Isolation)**：
    -   **三权分立**：`SIT`、`BETA`、`PROD` 是三个完全独立的环境。在回显（Phase 2.5）和代码改造（Phase 3）阶段，**严禁混用**标识符。
    -   **一一对应**：每个环境必须拥有自己唯一的 2.0 标识符。AI 必须确保将 `list-identifiers` 返回的对应环境标识符精准填入对应的配置文件。
    -   **BETA/PROD 联动申请**：虽然申请时为提高效率在 Phase 2 采用联动模式，但生成的标识符是隔离的，AI 必须分别获取并精准回填。
6.  **禁止幻觉**：严禁 AI 自行对库名、集群名进行后缀拼接（如禁止擅自加减 `_single`）。一切以 API 返回的 `dbname` 和 `cluster_name` 为准。

---

## 🚀 Phase 1: 扫描与现状审计

1.  **项目分析**：建议运行以下脚本以获得最准确的层级分析结果：
    ```bash
    python3 [SKILL_ROOT]/scripts/analyze_mysql.py [待升级项目绝对路径]
    ```
2.  **结果展示**：建议通过以下两个表格向用户呈现扫描现状：
    -   **表格 1 (现状)**：展示应用名、ApolloId、环境、集群、数据库、当前 1.0 标识符、配置位置。
        -   **注意**：针对 `utils-mysql` 方案，本地扫描可能无结果，AI 在 Phase 2 会自动通过 Apollo 补充提取。
    -   **表格 2 (2.0 规划)**：展示集群、库名、环境、ApolloId 和应用名。
        -   **环境逻辑参考**：若库在 SIT 发现，规划 SIT；若在 BETA/PROD 发现，建议同时规划 BETA 和 PROD（以符合 2.0 隔离规范）。
3.  **强制性用户确认与模式选择 (Prerequisite for Phase 2)**：
    AI 在 Phase 1 结束后，**必须明确获得用户对以下信息的逐项确认，否则禁止进入 Phase 2**：
    -   **应用名 (App Name)**：必须由用户确认用于 DMS 服务树路径匹配。
    -   **ApolloId**：必须由用户确认用于继承连接池配置。
    -   **申请人/邮箱前缀**：AI 必须执行 `whoami` 获取当前用户名，并**明确告知用户并请求确认**，作为 `creator` 传参。
    -   **申请模式选择**：确认用户选择 **“自动申请”**（AI 代为提交工单）还是 **“手动申请”**（AI 仅生成参数，用户自行复制提交）。

---

## 🛠 Phase 2: 标识符申请 (自动化/手动辅助)

**⚠️ 脚本调用指南 (AI必读):**
1.  **数据源权威性**：`env_clusters` 的填充必须严格以接口响应结果（如 `get-apollo-app-env-clusters` 返回的 JSON）为主。例如，若 API 返回 `env: "PRO"`，则 `env_clusters` 中必须填 `PRO` 而不是 `PROD`。
2.  **执行预览**：无论用户选择何种模式，AI 都必须执行 `batch-preview` 以生成准确的参数。

### 1. `batch-preview` 参数映射表 (数据源：Phase 1 结果)
| 脚本参数 | 来源字段 (Phase 1 审计结果) | 说明 |
| :--- | :--- | :--- |
| `--app-name` | `APP_ENTRY` 中的 `Service` / `Path` 对应应用名 | 严禁缩写 |
| `--apollo-id` | `APP_ENTRY` 中的 `ApolloId` | 若为 MISSING 则触发熔断 |
| `--items` | `ID_ROW` 列表的 JSON 封装 | 格式：`[{"db": "Database", "cluster": "Cluster", "old_id": "Identifier"}]` |
| `--is-utils-mysql` | `APP_ENTRY` 中的 `IsUtilsMysql:True` | **必须携带**，否则会导致配置遗漏 |

### 2. 自动化申请步骤

**Step 1: 环境引导与登录**
AI 必须根据当前要申请的环境侧选择正确的地址。注意：SIT 与生产侧（BETA/PROD）的登录地址不同。
-   **环境地址判断**：
    -   若处理 **SIT** 规划项：使用 `--url "https://dms-sit.devops.xiaohongshu.com/r1/mysql/db-management"`
    -   若处理 **生产侧 (BETA/PROD)** 规划项：使用 `--url "https://dms.devops.xiaohongshu.com/r1/mysql/db-management"`
-   **引导话术**：“我现在将为您打开 [SIT/生产] 环境的登录页面，请在窗口中完成登录。进入系统后请**直接关闭窗口**。”
-   **执行脚本**：`python3 [SKILL_ROOT]/scripts/cookie_manager.py --url "[选定的地址]"`
-   **获取凭证**：脚本运行成功后**不会**在终端打印 Cookie。AI 必须主动使用 `read` 工具读取缓存文件以获取凭证：
    -   SIT 路径：`~/.redsql_upgrade_cache/cookies_dms-sit.devops.xiaohongshu.com.json`
    -   生产路径：`~/.redsql_upgrade_cache/cookies_dms.devops.xiaohongshu.com.json`
    -   **提取字段**：从 JSON 中读取 `cookies_str` 字段的值。

**Step 2: 批量执行准则 (One Call per Service per Environment Side)**
AI 必须严格遵守以下调用次数准则，严禁多余调用。针对 Phase 1 识别出的每一个“应用入口 (Service)”，**最多只需执行两次 `batch-preview`**：
1.  **SIT 侧**：针对该应用下所有库，调用一次 `batch-preview --env SIT`。
2.  **生产侧**：针对该应用下所有库，调用一次 `batch-preview --env PROD`。
    -   **注意**：`--env PROD` 会自动触发 BETA 与 PROD 的联动申请逻辑，禁止单独再为 `BETA` 运行脚本。

**Step 3: 严格校验与预览 (准入卡点)**
解析脚本返回的 `results` 数组. 你必须针对每一个库的结果执行严格校验。
1.  **查重跳过 (EXISTED)**：如果库状态为 `EXISTED`，直接展示其已有的 2.0 标识符，并从后续申请计划中剔除，告知用户：“库 [DB名] 已拥有 2.0 标识符，无需重复申请。”
2.  **缺失熔断 (绝对禁令)**：如果有任何一个库的返回状态为 `ERROR` 或 `MISSING`，**你严禁展示任何预览，严禁询问是否提交**。你必须告知用户：“由于数据库 [DB名] 缺失 [字段名] 信息（如果是库详情缺失，大概率是由于当前用户没有该库的 DMS 权限），自动化流程已安全中止。请在 DMS 确认权限或补充配置后再试。”
3.  **结果预览 (仅在校验通过后)**：只有当该应用下**所有**库（排除已存在的）的参数都完整时，你才被允许向用户展示预览。
-   **展示分歧逻辑**：
    -   **若为“自动申请”模式**：**必须直接展示即将发送的完整 JSON 数组代码块**（包含所有生成的工单 Payload）。严禁使用表格，必须 100% 全量显示（含 `approvers`, `params` 等所有层级），严禁缩写或隐藏。询问：“请确认申请人 [用户名] 是否为您本人？以及以上所有工单参数是否准确？确认后我将为您执行批量提交。”
    -   **若为“手动申请”模式**：**必须通过表格展示参数**。表格包含：集群、数据库、ApolloId、服务名、服务模式 (online/offline)、完整的连接池参数 (包含 `urlParams`, `connectionTimeout`, `maxLifetime`, `maximumPoolSize`, `isAutoCommit`, `idleTimeOut`, `minimumIdle`)。展示后告知用户：“以上为您手动申请所需的详细参数，您可以根据此表在 DMS 平台手动填写。本次辅助流程已结束。”

**Step 4: 执行批量提交 (仅限自动申请模式)**
在获得整体“确认”后，AI 必须调用 `batch-apply` 命令将所有 Payload 一次性提交，并最终汇总展示所有 `flow_ids`。
```bash
python3 [SKILL_ROOT]/scripts/dms_client.py batch-apply --cookie "[COOKIE]" --env "[ENV]" --payloads '[CONFIRMED_JSON_ARRAY]'
```
---

## 🛠 技术组件
-   `scripts/analyze_mysql.py`: 项目审计。
-   `scripts/cookie_manager.py`: 凭证抓取。
-   `scripts/dms_client.py`: **(全能核心)** 集成了 `batch-preview` (轮询/查重/继承) 与 `batch-apply` (批量提交) 功能。

## 📋 Phase 2.5: 标识符回显与确认 (Post-Application)

**场景**：当工单提交后，用户需要等待审批。特别地，针对 **BETA/PROD** 环境的工单，在审批完成后，还需要进行一次“手动确认”步骤。
**💡 提议**：在等待工单审批期间，AI 可以提议先进入 Phase 3 进行代码改造，等代码改完后再看工单是否审批完成并回填标识符，以提高效率。

**⚠️ 生产确认机制 (Production Confirmation):**
1. **手动方式**：提示用户前往 [DMS 我申请的工单](https://dms.devops.xiaohongshu.com/r1/ticket/my-apply) 页面，找到对应工单并点击“确认”。
2. **自动方式**：AI 可调用 `batch-confirm` 脚本代为批量执行确认动作。
   ```bash
   python3 [SKILL_ROOT]/scripts/dms_client.py batch-confirm --cookie "[COOKIE]" --flow-ids "[FLOW_ID_LIST_JSON]"
   ```
3. **时延提醒**：在确认动作（无论手动或自动）完成后，系统通常需要 **10-20 秒** 的处理时延。
   - **AI 行为要求**：在确认后，AI **必须**提醒用户稍等片刻。如果第一次 `list-identifiers` 未查到结果，应明确告知用户：“可能是因为系统刚确认，标识符生成尚在处理中，我将在 15 秒后为您重试。”

**只有在工单状态变为“已完成”（含手动确认环节）且系统处理完成后，`list-identifiers` 才能查询到最终生成的 2.0 标识符。**

**执行查询指令**：
```bash
python3 [SKILL_ROOT]/scripts/dms_client.py list-identifiers --cookie "[COOKIE]" --env "[SIT|BETA|PROD]" --apollo-id "[APOLLO_ID]" --items '[{"db":"库1","cluster":"集群1"}, ...]'
```

**操作指南**：
1.  **环境对齐查询**：AI 必须明确指定环境。`BETA` 返回测试标识符，`PROD` 返回生产标识符。
2.  **映射展示**：展示一个表格，包含：库名、环境 (明确标出 SIT/BETA/PROD)、逻辑集群、以及最终的 `connectIdentifier`。
3.  **衔接改造**：告知用户：“已成功获取到 **N** 个该环境下的 2.0 标识符。接下来我们将进入 Phase 3 进行回填。”

---

## 💻 Phase 3: 代码自动化改造 (逐项演进与清理)

**⚠️ AI 行为规范 (AI Mandates):**
在进行任何代码修改前，AI **必须**首先执行 `basePackages` 的自动化提取。禁止在未获取到 Apollo 生产环境包路径的情况下开始编写 `@MapperScan` 配置。

### 1. basePackages 自动化提取 (Phase 3 强制首步)
1. **执行提取**：AI 必须调用 `dms_client.py get-base-packages` 批量抓取所有 1.0 标识符在 `PROD` 环境下的 `basePackages` 配置。
   ```bash
   python3 [SKILL_ROOT]/scripts/dms_client.py get-base-packages --cookie "[COOKIE]" --env "PROD" --apollo-id "[APOLLO_ID]" --old-ids '[...]'
   ```
2. **结果确认**：将抓取到的 `Identifier -> basePackages` 映射表以表格形式展示给用户。
3. **精准回填**：仅在确认获取成功后，将对应的包路径填入 Java 配置类的 `@MapperScan(basePackages = "...")` 中。

### 2. 依赖管理 (Dependency Cleanup & Injection)
- **移除旧依赖**：从 `pom.xml` 中剔除 `utils-mysql` 以及 `myhub-springboot-starter`。
- **引入新依赖(如果不存在)**：
  - **版本控制逻辑 (依据 Phase 1 脚本输出)**：
    1.  **检查 `infra-root-pom`**：AI 必须查阅 **Phase 1 运行 `analyze_mysql.py` 得到的标准输出**。
    2.  **场景 A：已有 `infra-root-pom`**：如果脚本输出包含 `INFRA_ROOT_POM_DETECTED: YES`，在引入 `redsql-spring-boot-starter` 时，**绝对禁止**携带 `<version>` 节点，必须由 root-pom 统一管理。
    3.  **场景 B：无 `infra-root-pom`**：如果脚本输出为 `INFRA_ROOT_POM_DETECTED: NO`：
        - AI 必须通过 `webfetch` 访问 [官方发布文档](https://docs.xiaohongshu.com/doc/59e602a759d70df25969e244d721e257) 抓取最新的 **RELEASE** 版本号。
        - **异常处理**：若无法从文档中获取版本号，AI 严禁随意填写，必须向用户如实说明情况：“我无法从官方文档中自动提取最新的 RELEASE 版本，请您手动提供最新的 redsql-spring-boot-starter 版本号以继续改造。”
  ```xml
  <dependency>
      <groupId>com.xiaohongshu.redsql</groupId>
      <artifactId>redsql-spring-boot-starter</artifactId>
      <!-- 仅在无 infra-root-pom 时才添加 version -->
      <version>[最新 RELEASE 版本]</version>
  </dependency>
  ```

### 4. Java 配置与手动注入 (Manual Injection)
- **定义数据源 Bean**：
  - 类型：`GroupDataSource`。
  - **生命周期强制要求**：必须指定 `initMethod="init"`。
  - 配置绑定：使用 `@ConfigurationProperties(prefix = "...")`。
- **SqlSessionFactory 声明**：
  - 必须显式声明并注入上述数据源。
  - **MyBatis-Plus 适配**：若检测到项目使用 MyBatis-Plus，必须使用 `MybatisSqlSessionFactoryBean` 代替标准的 `SqlSessionFactoryBean`。
- **Mapper 扫描**：使用 `@MapperScan` 并通过 `sqlSessionFactoryRef` 关联对应的 Factory。

### 5. YAML 环境绑定 (Environment Precision)
- **精准映射**：`application-sit/beta/prod.yml` 必须分别对应其专属的 2.0 标识符。
- **标识符格式检查**：
  - 必须是list-identifiers返回值。

### 6. 改造核查清单 (Transformation Checklist)
| 检查项 | 改造动作 | 预期结果 (验收标准) |
| :--- | :--- | :--- |
| **依赖规范** | 剔除 `utils-mysql`/`myhub` | 引入 `redsql-spring-boot-starter` 且版本符合要求 |
| **basePackages** | **调用 `get-base-packages` 获取** | **与 Apollo PROD 配置 100% 一致**，严禁猜测 |
| **Bean 声明** | 手动注入 `GroupDataSource` | 必须包含 `initMethod="init"` |
| **MP 兼容性** | 检查项目框架 | MP 项目必须使用 `MybatisSqlSessionFactoryBean` |

### 7. 改造结束后的重要提醒 (Final Manual Check)

**⚠️ 必须手动核查项**：
由于本工具**无法自动读取**您的 Apollo 配置中心是否存在 MyBatis 的全局配置（如 `mapUnderscoreToCamelCase` 下划线转驼峰、`typeHandler` 类型处理器、`typeAliases` 类型别名等），请您务必**手动检查**原 Apollo 配置。
- **操作建议**：如果原 Apollo 中存在这些配置，请务必将其迁移至本地代码（如 `application.yml` 或 MyBatis 配置文件）中。
- **后果说明**：若未完成迁移，可能会导致数据库字段映射失效（如返回 Null）或类型转换异常。

---

## 🛠 自动化脚本使用详指南 (`scripts/dms_client.py`)

本脚本是自动化的核心，集成了参数聚合与工单提交功能。

### 1. 批量预览与参数聚合 (`batch-preview`)
**目的**：一次性识别应用下所有库的负责人、物理集群，并从 Apollo 继承连接池参数。

```bash
python3 [SKILL_ROOT]/scripts/dms_client.py batch-preview \
  --cookie "[COOKIE]" \
  --env "[ENV]" \
  --app-name "[APP_NAME]" \
  --apollo-id "[APOLLO_ID]" \
  --creator "[USERNAME]" \
  --items '[{"db": "db1", "cluster": "cls1", "old_id": "id1"}, ...]'
```

**参数定义**：
-   `--cookie`: 必填。从 `cookie_manager.py` 获取的登录凭证。
-   `--env`: 必填。操作环境 (`SIT`/`BETA`/`PROD`)。若传 `BETA` 或 `PROD`，脚本将自动在 `env_clusters` 中合并申请这两个环境。
-   `--app-name`: 必填。应用名（如 `categorycenter`），用于在 DMS 服务树中定位节点。
-   `--apollo-id`: 必填。应用的 Apollo AppId，用于获取负责人和环境列表。
-   `--creator`: 必填。当前用户的薯名（如 `zhangsan`）。
-   `--items`: 必填。JSON 列表。`db` 为库名，`cluster` 为现状表中的代理集群名，`old_id` 为 1.0 标识符。

### 2. 执行批量工单提交 (`batch-apply`)
**目的**：将用户在对话框中确认无误的完整 JSON Payload 数组发送给 DMS 接口。

```bash
python3 [SKILL_ROOT]/scripts/dms_client.py batch-apply \
  --cookie "[COOKIE]" \
  --env "[ENV]" \
  --payloads '[CONFIRMED_JSON_ARRAY]'
```

**参数定义**：
-   `--payloads`: 必填。**必须**是 Step 3 中展示给用户、且用户明确确认后的完整 JSON 数组字符串。

### 3. 获取已存在的 2.0 标识符 (`list-identifiers`)
**目的**：精准回显已通过工单生成的 2.0 标识符。

```bash
python3 [SKILL_ROOT]/scripts/dms_client.py list-identifiers \
  --cookie "[COOKIE]" \
  --env "[SIT|BETA|PROD]" \
  --apollo-id "[APOLLO_ID]" \
  --items '[{"db":"db1","cluster":"cls1"}, ...]'
```

**参数定义**：
-   `--env`: 必填。支持 `SIT`, `BETA`, `PROD`。必须与目标配置环境严格对齐。

### 4. 获取 basePackages 配置 (`get-base-packages`)
**目的**：从 Apollo 命名空间中批量抓取多个 1.0 标识符关联的 `basePackages` 路径。

```bash
python3 [SKILL_ROOT]/scripts/dms_client.py get-base-packages \
  --cookie "[COOKIE]" \
  --env "PROD" \
  --apollo-id "[APOLLO_ID]" \
  --old-ids '["id1", "id2", ...]'
```

### 5. 批量自动确认工单 (`batch-confirm`)
**目的**：自动执行生产环境工单的“确认”动作。

```bash
python3 [SKILL_ROOT]/scripts/dms_client.py batch-confirm \
  --cookie "[COOKIE]" \
  --flow-ids "[123, 456]"
```

---

## ⚠️ 实践建议 (Guidelines)
-   **路径说明**：脚本通常位于 `[SKILL_ROOT]`。
-   **用户确认**：在执行实质性的网络请求（如提交工单）前，确保用户已预览并确认关键参数（尤其是申请人身份）。

## 参考文献
-   详细细节见：`references/redsql_docs.md` 及 `references/api_specs.md`
-   **代码改造参考**：`references/code_transformation_guide.md` (必读)
-   **脚本调用参考**：`references/dms_client_guide.md` (必读)
