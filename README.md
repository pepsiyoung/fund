# fund

场外公募基金主升趋势研究系统。仓库包含三个子项目和一份设计文档，统一在同一个 Git 仓库中管理。

## 项目结构

| 目录 | 说明 | 技术栈 |
| --- | --- | --- |
| [`fund-backend`](./fund-backend) | 研究系统后端，提供研究首页汇总与基金查询 API | Java 21、Spring Boot 4.1、Spring Data JPA、Flyway、PostgreSQL |
| [`fund-frontend`](./fund-frontend) | 前端展示界面 | Vue 3、Vite、TypeScript、Vitest |
| [`fund-research`](./fund-research) | 基金主数据、历史净值和周频趋势状态的研究管道 | Python |
| [`docs`](./docs) | 设计文档 | — |

顶层 `docker-compose.yml` 用于启动本地依赖（如 PostgreSQL）。

研究管道已内置定时服务：默认每天 06:30 同步净值、元数据和日频风险，每周六 07:00
发布正式周频状态、候选池和状态变化。运行 `docker compose up -d --build` 即会一并启动。

Python 管道也可以完全通过 Compose 手动运行，无需在宿主机创建虚拟环境：

```bash
docker compose run --rm fund-daily   # 执行一次日任务
docker compose run --rm fund-weekly  # 执行一次周任务
```

---

## fund-backend

场外公募基金主升趋势研究系统后端。

### 本地启动

数据库连接通过环境变量配置，密码不提交到代码仓库：

```bash
export DB_URL='jdbc:postgresql://localhost:5432/fund'
export DB_USERNAME='your_database_user'
export DB_PASSWORD='your_database_password'
./mvnw spring-boot:run
```

首次成功连接数据库时，Flyway 会执行 `fund-backend/src/main/resources/db/migration` 下的迁移。

### API

- `GET /api/v1/research/dashboard`：研究首页汇总
- `GET /api/v1/research/candidates?limit=20`：当前趋势候选
- `GET /api/v1/research/candidates?state=CONFIRMED&state=HOLDING`：按状态查询候选
- `GET /api/v1/research/funds/{fundCode}`：基金详情和最近 104 周快照

### 验证

```bash
./mvnw test
```

测试使用内存 H2，不依赖本地 PostgreSQL。

---

## fund-frontend

基于 Vue 3 + Vite 的前端界面。

### 推荐 IDE

[VS Code](https://code.visualstudio.com/) + [Vue (Official)](https://marketplace.visualstudio.com/items?itemName=Vue.volar)（并禁用 Vetur）。

### 项目命令

```sh
npm install          # 安装依赖
npm run dev          # 开发模式，热更新
npm run build        # 生产构建（类型检查 + 编译 + 压缩）
npm run test:unit    # 使用 Vitest 运行单元测试
```

`.vue` 导入的类型支持通过 `vue-tsc` 完成类型检查，编辑器需安装 Volar 以识别 `.vue` 类型。配置参考 [Vite Configuration Reference](https://vite.dev/config/)。

---

## fund-research

基金主数据、历史净值和周频趋势状态的 Python 研究管道。

### 数据源边界

当前 Provider 使用 AkShare 封装的东方财富公开接口，仅用于内部研究验证。Provider 与数据库写入已经隔离，后续可替换为获得正式授权的数据源。

总回报指数优先根据接口返回的日增长率连续复原；累计净值同时保存用于交叉审计，不直接假设累计净值等于分红再投资收益。

### 安装

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
```

### 数据库配置

```bash
export DB_HOST=localhost
export DB_PORT=5432
export DB_NAME=fund
export DB_USERNAME=your_database_user
export DB_PASSWORD=your_database_password
```

### 小批量运行

```bash
fund-pipeline sync-master --limit 20
fund-pipeline sync-nav --limit 5
fund-pipeline build-weekly --limit 5
```

也可以一次执行：

```bash
fund-pipeline run --master-limit 20 --nav-limit 5
```

默认限制是为了避免初次运行直接对公开数据源发起全量请求。确认字段和限流策略稳定后，再逐步扩大批量。
