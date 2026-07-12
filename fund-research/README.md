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
fund-pipeline sync-metadata --limit 20
fund-pipeline sync-nav --limit 5
fund-pipeline evaluate-universe
fund-pipeline build-weekly --limit 5
```

也可以一次执行：

```bash
fund-pipeline run --master-limit 20 --nav-limit 5
```

默认限制是为了避免初次运行直接对公开数据源发起全量请求。确认字段和限流策略稳定后，再逐步扩大批量。

## 当前数据来源

- `fund_open_fund_rank_em`：股票型、混合型、指数型基金代码、名称和最新净值概览。
- `fund_open_fund_info_em`：单位净值、累计净值和日增长率历史。
- `fund_open_fund_daily_em`：当前申购、赎回状态。
- `fund_individual_basic_info_xq`：成立日期、最新规模、基金公司、基金经理和业绩基准。

数据经 AkShare 获取。来源字段与采集时间均写入数据库；“最新规模”目前代表采集时可见值，
不会回填为历史时点规模。系统从首次采集后持续积累准入快照。

## 样本池准入 V1.0

- 仅纳入权益、偏股混合及场外权益指数研究分类。
- 正常存续且成立满 52 周。
- 最新净值滞后不超过 10 天，近 52 周至少 45 个周度观测。
- 最新规模不低于 2,000 万元。
- 基金经理信息可用。
- 当前开放申购、开放赎回；“限大额”在 V1.0 中保守视为未准入。

判定保存为 `ELIGIBLE`、`REJECTED` 或 `INSUFFICIENT_DATA`，每次结果包含逐条原因、
规则版本和数据版本。缺失信息不会默认按通过处理。
