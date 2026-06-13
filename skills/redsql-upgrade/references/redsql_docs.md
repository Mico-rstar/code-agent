# RedSQL 2.0 官方参考文档汇总 (深度集成版)

## 1. 核心升级路径
- **utils-mysql 升级**: 必须将 Apollo 上的 MyBatis 配置（`mapUnderscoreToCamelCase`, `typeHandler`, `typeAliases`）迁移至本地 YAML。
- **myhub-starter 升级**: 必须取消“单数据源自动注入”，改为手动 Java `@Configuration` 注入。
- **标识符升级**: 2.0 标识符格式为 `mysql@...@{random}@online@v2`，环境间后缀随机且隔离。

## 2. 代码接入标准
- **依赖管理**: 
    - 推荐通过 `infra-root-pom` (BOM) 引入。
    - S0/S1 服务建议使用月更版 `3.3.0-MONTHLY-SNAPSHOT`。
    - 仅引入 `redsql-spring-boot-starter`，禁止带具体版本号。
- **Java 配置**: 
    - 必须定义 `GroupDataSource` Bean，且声明 `initMethod = "init"`。
    - 迁移 `basePackages`：原先在 Apollo 上的扫描路径需移至本地 `@MapperScan`。
    - MyBatis-Plus 适配：需使用 `MybatisSqlSessionFactoryBean`。
- **YAML 配置**: 
    - 2.0 标识符直接作为 `url` 的值，不再使用 `jdbc:mysql:identifier://` 前缀。

## 3. 风险与验证
- **MyBatis 风险**: 若未配置 `mapUnderscoreToCamelCase: true`，下划线字段将映射为 null。
- **观测验证**: 
    - 启动后检查日志中 `GroupDataSource` 的初始化输出。
    - 在 Xray 平台（链路追踪 -> Transaction/Event）观察是否有 SQL 打点。

## 4. 官方链接参考
- [RedSQL-Client 2.0 升级指南](https://docs.xiaohongshu.com/doc/3f443be3705b56d7a6b7187e0f842e7c)
- [RedSQL-Client 2.0 接入文档](https://docs.xiaohongshu.com/doc/920c445ca92ebe2a964655e0ef3ec6ac)
- [RedSQL-Client 2.0 版本发布记录](https://docs.xiaohongshu.com/doc/59e602a759d70df25969e244d721e257)
