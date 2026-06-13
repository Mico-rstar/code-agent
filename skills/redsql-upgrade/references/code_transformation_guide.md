# RedSQL 2.0 代码改造参考

本参考提取自 [RedSQL-Client 2.0 接入文档](https://docs.xiaohongshu.com/doc/920c445ca92ebe2a964655e0ef3ec6ac)，如果本参考问题无法的问题，可查看官方原文档。


## 1. 按照mybatis方式接入连接池

```java
//DsConfig.java
@MapperScan(basePackages = "your mapper location",
        sqlSessionFactoryRef = "testSqlSessionFactory")
@Configuration
public class DsConfig {
 
    @Bean(name = "testDatasource", initMethod = "init")
    @ConfigurationProperties(prefix = "spring.datasource.testdb")
    public GroupDataSource testDatasource() {
        return DataSourceBuilder.create().type(GroupDataSource.class).build();
    }
 
    @Bean(name = "testSqlSessionFactory")
    public SqlSessionFactory testSqlSessionFactory(@Qualifier("testDatasource") DataSource datasource)
            throws Exception {
        SqlSessionFactoryBean sqlSessionFactoryBean = new SqlSessionFactoryBean(); //如果是mybatis-plus需要使用MybatisSqlSessionFactoryBean
        sqlSessionFactoryBean.setDataSource(datasource);
        sqlSessionFactoryBean.setPlugins(xxxxx); //如果有插件则在这里set进去
        sqlSessionFactoryBean.setMapperLocations(new PathMatchingResourcePatternResolver().getResources("classpath:mappers/your mapper/*.xml")); //如果是直接使用注解没有xml则忽略
        return sqlSessionFactoryBean.getObject();
    }

    // 如果项目中需要jdbcTemplate
    @Bean(name="testJdbcTemplate")
    public JdbcTemplate jdbcTemplate(@Qualifier("testDatasource") DataSource dataSource) {
        return new JdbcTemplate(dataSource);
    }
}
 
//注意不同env的配置在不同yml中
//application-sit.yml
spring：
    datasource:
        testdb:
          url: mysql@myhubchaos@dbchaos_more@xkhaacys@online@v2

//application-prod.yml
spring：
    datasource:
        testdb:
          url: mysql@myhubchaos@dbchaos_more@xyyyyxxx@online@v2
 
```

## 2. 其他非mybatis方式按照标准连接池使用方式接入
```java
@Test
public void testDts() throws Exception {
    String identifier = "mysql@myhubchaos@dbchaos_more@cqyryull@online@v2";
    GroupDataSource stdDs = new GroupDataSource(identifier);
    stdDs.init();
    try (Connection conn = stdDs.getConnection();
         Statement stmt = conn.createStatement();) {
        ResultSet res = stmt.executeQuery("select count(*) from tab1");
        while (res.next()) {
            System.out.println(res.getInt(1));
        }
        stdDs.close();
    }
    System.out.println("Demo done for " + identifier);
}
```