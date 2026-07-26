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

## 日常与周频任务

每日 03:00 的可追踪采集任务负责同步基金名录、净值和元数据；06:30 的每日任务只消费
数据库中的完整数据，保存当日准入结论并生成日频风险快照：

```bash
fund-pipeline run-daily
```

周六 07:00 的正式周频任务不再重复请求外部数据，只使用已经结束的自然周生成状态、
候选池、状态变化、模型样本和影子预测：

```bash
fund-pipeline run-weekly
```

`docker compose up -d --build` 会同时启动 `fund-scheduler`。默认使用
`Asia/Shanghai` 时区，每天 06:30 运行日任务，每周六 07:00 运行正式周任务。可通过以下环境变量调整：

- `PIPELINE_DAILY_AT`
- `PIPELINE_WEEKLY_DAY`：周一为 `0`，周六为 `5`
- `PIPELINE_WEEKLY_AT`
- `PIPELINE_FUND_LIMIT`：`0` 表示全部基金
- `PIPELINE_REQUEST_INTERVAL`
- `SAMPLE_SYNC_DAILY_AT`：默认每天 `03:00` 创建一次可追踪的增量采集任务。

`fund-data-worker` 独立领取历史样本采集任务，因此长时间全量回填不会阻塞每日和周频调度。
采集按基金保存断点，支持从模型中心暂停和继续；同一基金同一净值日期依赖数据库唯一键去重，
相同记录计入“重复跳过”，净值发生变化才更新并写入修订审计。

调度任务是幂等的；同一天重复执行会更新当天快照，不会制造重复记录。
如果 03:00 的采集任务仍在运行、等待暂停或已经暂停，06:30/07:00 下游任务不会读取
部分更新的数据，而会每 30 秒检查一次，并在采集结束后自动补跑。

无需在宿主机安装 Python，也可以通过 Compose 手动执行一次任务：

```bash
# 每日同步、准入评估与风险快照
docker compose run --rm fund-daily

# 完整周任务与正式周频状态发布
docker compose run --rm fund-weekly
```

`fund-daily` 和 `fund-weekly` 使用 `jobs` profile，不会被普通的
`docker compose up` 自动执行；它们与 `fund-scheduler` 共用同一个 Python 镜像和数据库配置。

## 点时历史与审计

- 日净值保留首次采集时间、最后检查时间和修订时间；源数据发生修订时写入 `fund_nav_revision`。
- 规模、基金经理、业绩基准和申赎状态按观察日写入 `fund_metadata_snapshot`。
- 日频风险写入 `fund_daily_risk_snapshot`，正式候选写入 `research_candidate_snapshot`。
- 周频状态变化写入 `fund_state_transition`，用于首页变化时间线和后续回测。
- 周中运行 `build-weekly` 不会把尚未结束的本周发布为正式状态。
- 点时模型特征与成熟标签写入 `fund_model_feature_snapshot` 和 `fund_wave_label`。
- 概率模型必须通过 `train-model` 人工训练并注册为 `SHADOW`；周任务只生成影子预测，绝不自动晋级。
- 前端“模型中心”展示点时样本、训练历史和留出集指标；点击“开始训练”会写入
  `model_training_run` 异步队列，由 `fund-scheduler` 领取，不会阻塞浏览器请求。

```bash
# 构建无未来数据泄漏的特征与 M1/M2/M3 标签
fund-pipeline build-model-dataset

# 至少有 200 个成熟 safe_m1 正样本后训练影子模型
fund-pipeline train-model --artifact-dir ./model-artifacts

# 生成影子预测；未批准模型的 decisionSource 始终为 RULE
fund-pipeline build-model-predictions

# 只有 promotion_eligible=true 的模型才允许人工晋级
fund-pipeline approve-model probabilistic-trend-v1.0-YYYYMMDDTHHMMSSZ
```

Docker 镜像已安装 LightGBM 所需的 OpenMP 运行库；macOS 本地训练需先确保 `libomp`
可用，例如通过 Homebrew 安装。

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
