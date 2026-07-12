# fund-backend

场外公募基金主升趋势研究系统后端，基于 Java 21、Spring Boot 4.1、Spring Data JPA、Flyway 和 PostgreSQL。

## 本地启动

数据库连接通过环境变量配置，密码不提交到代码仓库：

```bash
export DB_URL='jdbc:postgresql://localhost:5432/fund'
export DB_USERNAME='your_database_user'
export DB_PASSWORD='your_database_password'
./mvnw spring-boot:run
```

首次成功连接数据库时，Flyway 会执行 `src/main/resources/db/migration` 下的迁移。

## API

- `GET /api/v1/research/dashboard`：研究首页汇总
- `GET /api/v1/research/candidates?limit=20`：当前趋势候选
- `GET /api/v1/research/candidates?state=CONFIRMED&state=HOLDING`：按状态查询候选
- `GET /api/v1/research/funds/{fundCode}`：基金详情和最近 104 周快照

## 验证

```bash
./mvnw test
```

测试使用内存 H2，不依赖本地 PostgreSQL。
