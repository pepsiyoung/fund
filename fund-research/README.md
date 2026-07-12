# fund-research

基金主数据、历史净值和周频趋势状态的 Python 研究管道。

## 数据源边界

当前 Provider 使用 AkShare 封装的东方财富公开接口，仅用于内部研究验证。Provider 与数据库写入已经隔离，后续可替换为获得正式授权的数据源。

总回报指数优先根据接口返回的日增长率连续复原；累计净值同时保存用于交叉审计，不直接假设累计净值等于分红再投资收益。

## 安装

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
```

## 数据库配置

```bash
export DB_HOST=localhost
export DB_PORT=5432
export DB_NAME=fund
export DB_USERNAME=your_database_user
export DB_PASSWORD=your_database_password
```

## 小批量运行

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
