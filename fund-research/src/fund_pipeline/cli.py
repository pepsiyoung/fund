from __future__ import annotations

import argparse
import json
from datetime import date
import os

from fund_pipeline.config import Settings
from fund_pipeline.providers import AkShareFundProvider
from fund_pipeline.repository import FundRepository
from fund_pipeline.service import FundPipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="基金主升趋势数据管道")
    parser.add_argument("--request-interval", type=float, default=0.35)
    subparsers = parser.add_subparsers(dest="command", required=True)

    master = subparsers.add_parser("sync-master", help="同步基金主数据和份额")
    master.add_argument(
        "--categories", nargs="+", default=["股票型", "混合型", "指数型"]
    )
    master.add_argument("--limit", type=int, default=20)

    nav = subparsers.add_parser("sync-nav", help="同步主份额历史净值")
    nav.add_argument("--limit", type=int, default=5)

    metadata = subparsers.add_parser("sync-metadata", help="同步成立日、规模和基金经理")
    metadata.add_argument("--limit", type=int, default=20)

    universe = subparsers.add_parser("evaluate-universe", help="执行研究样本池准入规则")
    universe.add_argument("--date", type=date.fromisoformat)

    weekly = subparsers.add_parser("build-weekly", help="生成周频特征和状态")
    weekly.add_argument("--limit", type=int)
    weekly.add_argument("--date", type=date.fromisoformat, help="发布日；只使用此前已完成周的数据")

    daily_risk = subparsers.add_parser("build-daily-risk", help="生成日频风险快照")
    daily_risk.add_argument("--limit", type=int)

    model_dataset = subparsers.add_parser(
        "build-model-dataset", help="生成点时模型特征与成熟标签"
    )
    model_dataset.add_argument("--limit", type=int)

    train_model = subparsers.add_parser(
        "train-model", help="训练并注册影子概率模型，不自动晋级"
    )
    train_model.add_argument(
        "--artifact-dir", default=os.getenv("MODEL_ARTIFACT_DIR", "model-artifacts")
    )
    train_model.add_argument("--minimum-positive-samples", type=int, default=200)

    model_predictions = subparsers.add_parser(
        "build-model-predictions", help="使用已注册模型生成影子预测"
    )
    model_predictions.add_argument("--limit", type=int)

    approve_model = subparsers.add_parser(
        "approve-model", help="人工晋级已通过全部留出集门槛的模型"
    )
    approve_model.add_argument("model_version")

    daily = subparsers.add_parser("run-daily", help="执行每日净值、元数据、准入与风险任务")
    daily.add_argument("--limit", type=int)

    weekly_run = subparsers.add_parser("run-weekly", help="刷新主数据并发布正式周频状态")
    weekly_run.add_argument("--limit", type=int)
    weekly_run.add_argument("--date", type=date.fromisoformat)

    run = subparsers.add_parser("run", help="依次执行主数据、净值和周频状态")
    run.add_argument("--master-limit", type=int, default=20)
    run.add_argument("--nav-limit", type=int, default=5)
    run.add_argument("--metadata-limit", type=int, default=20)
    return parser


def main() -> None:
    args = build_parser().parse_args()
    settings = Settings.from_env()
    provider = AkShareFundProvider(request_interval=args.request_interval)
    pipeline = FundPipeline(provider, FundRepository(settings))

    if args.command == "sync-master":
        result = pipeline.sync_master(args.categories, args.limit)
    elif args.command == "sync-nav":
        result = pipeline.sync_nav(args.limit)
    elif args.command == "sync-metadata":
        result = pipeline.sync_metadata(args.limit)
    elif args.command == "evaluate-universe":
        result = pipeline.evaluate_universe(args.date)
    elif args.command == "build-weekly":
        result = pipeline.build_weekly(args.limit, args.date)
    elif args.command == "build-daily-risk":
        result = pipeline.build_daily_risk(args.limit)
    elif args.command == "build-model-dataset":
        result = pipeline.build_model_dataset(args.limit)
    elif args.command == "train-model":
        result = pipeline.train_probability_model(
            args.artifact_dir, args.minimum_positive_samples
        )
    elif args.command == "build-model-predictions":
        result = pipeline.build_model_predictions(args.limit)
    elif args.command == "approve-model":
        result = pipeline.approve_probability_model(args.model_version)
    elif args.command == "run-daily":
        result = {
            "metadata": pipeline.sync_metadata(args.limit),
            "nav": pipeline.sync_nav(args.limit),
        }
        result["universe"] = pipeline.evaluate_universe()
        result["daily_risk"] = pipeline.build_daily_risk(args.limit)
    elif args.command == "run-weekly":
        result = {
            "master": pipeline.sync_master(
                ["股票型", "混合型", "指数型"], args.limit
            ),
            "metadata": pipeline.sync_metadata(args.limit),
            "nav": pipeline.sync_nav(args.limit),
        }
        result["universe"] = pipeline.evaluate_universe(args.date)
        result["daily_risk"] = pipeline.build_daily_risk(args.limit)
        result["weekly"] = pipeline.build_weekly(args.limit, args.date)
        result["model_dataset"] = pipeline.build_model_dataset(args.limit)
        result["model_predictions"] = pipeline.build_model_predictions(args.limit)
    else:
        result = {
            "master": pipeline.sync_master(
                ["股票型", "混合型", "指数型"], args.master_limit
            ),
            "metadata": pipeline.sync_metadata(args.metadata_limit),
            "nav": pipeline.sync_nav(args.nav_limit),
        }
        result["universe"] = pipeline.evaluate_universe()
        result["weekly"] = pipeline.build_weekly(args.nav_limit)
        result["model_dataset"] = pipeline.build_model_dataset(args.nav_limit)
        result["model_predictions"] = pipeline.build_model_predictions(args.nav_limit)

    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()
