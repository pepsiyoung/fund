from __future__ import annotations

import time
from collections.abc import Sequence

import akshare as ak
import pandas as pd


CATEGORY_MAP = {
    "股票型": "EQUITY",
    "混合型": "EQUITY_HYBRID",
    "指数型": "INDEX_EQUITY",
}


class AkShareFundProvider:
    name = "akshare-eastmoney"

    def __init__(self, request_interval: float = 0.35) -> None:
        self.request_interval = max(request_interval, 0.0)
        self._current_funds_cache: pd.DataFrame | None = None

    def list_funds(self, categories: Sequence[str]) -> pd.DataFrame:
        frames: list[pd.DataFrame] = []
        for category in categories:
            raw = self._retry(lambda: ak.fund_open_fund_rank_em(symbol=category))
            required = {"基金代码", "基金简称"}
            missing = required.difference(raw.columns)
            if missing:
                raise ValueError(f"{category} 基金列表缺少字段：{sorted(missing)}")
            frame = raw.rename(
                columns={
                    "基金代码": "share_code",
                    "基金简称": "share_name",
                    "日期": "nav_date",
                    "单位净值": "unit_nav",
                    "累计净值": "accumulated_nav",
                }
            ).copy()
            frame["category"] = CATEGORY_MAP[category]
            frames.append(
                frame[
                    [
                        "share_code",
                        "share_name",
                        "category",
                        "nav_date",
                        "unit_nav",
                        "accumulated_nav",
                    ]
                ]
            )
            time.sleep(self.request_interval)

        result = pd.concat(frames, ignore_index=True)
        result["share_code"] = result["share_code"].astype(str).str.zfill(6)
        result["share_name"] = result["share_name"].astype(str).str.strip()
        result["nav_date"] = pd.to_datetime(result["nav_date"], errors="coerce").dt.date
        for column in ["unit_nav", "accumulated_nav"]:
            result[column] = pd.to_numeric(result[column], errors="coerce")
        return result.drop_duplicates(subset=["share_code"], keep="first").reset_index(drop=True)

    def fetch_nav(self, share_code: str) -> pd.DataFrame:
        unit = self._retry(
            lambda: ak.fund_open_fund_info_em(
                symbol=share_code,
                indicator="单位净值走势",
                period="成立来",
            )
        )
        time.sleep(self.request_interval)
        accumulated = self._retry(
            lambda: ak.fund_open_fund_info_em(
                symbol=share_code,
                indicator="累计净值走势",
                period="成立来",
            )
        )

        unit = unit.rename(
            columns={
                "净值日期": "nav_date",
                "单位净值": "unit_nav",
                "日增长率": "daily_return_percent",
                "申购状态": "subscription_status",
                "赎回状态": "redemption_status",
            }
        ).copy()
        accumulated = accumulated.rename(
            columns={
                "净值日期": "nav_date",
                "累计净值": "accumulated_nav",
            }
        ).copy()

        required = {"nav_date", "unit_nav"}
        missing = required.difference(unit.columns)
        if missing:
            raise ValueError(f"基金 {share_code} 日净值缺少字段：{sorted(missing)}")

        unit["nav_date"] = pd.to_datetime(unit["nav_date"], errors="coerce")
        unit["unit_nav"] = pd.to_numeric(unit["unit_nav"], errors="coerce")
        if "daily_return_percent" in unit:
            unit["daily_return"] = (
                pd.to_numeric(unit["daily_return_percent"], errors="coerce") / 100.0
            )
        else:
            unit["daily_return"] = unit["unit_nav"].pct_change(fill_method=None)

        if not accumulated.empty and "nav_date" in accumulated and "accumulated_nav" in accumulated:
            accumulated["nav_date"] = pd.to_datetime(
                accumulated["nav_date"], errors="coerce"
            )
            accumulated["accumulated_nav"] = pd.to_numeric(
                accumulated["accumulated_nav"], errors="coerce"
            )
            unit = unit.merge(
                accumulated[["nav_date", "accumulated_nav"]],
                on="nav_date",
                how="left",
            )
        else:
            unit["accumulated_nav"] = pd.NA

        unit = unit.dropna(subset=["nav_date", "unit_nav"]).sort_values("nav_date")
        returns = unit["daily_return"].fillna(unit["unit_nav"].pct_change(fill_method=None))
        returns = returns.fillna(0.0).clip(lower=-0.95)
        unit["adjusted_nav"] = (1.0 + returns).cumprod()
        unit["share_code"] = share_code
        for column in ["subscription_status", "redemption_status"]:
            if column not in unit:
                unit[column] = None

        return unit[
            [
                "share_code",
                "nav_date",
                "unit_nav",
                "accumulated_nav",
                "adjusted_nav",
                "daily_return",
                "subscription_status",
                "redemption_status",
            ]
        ].reset_index(drop=True)

    def fetch_metadata(self, share_code: str) -> dict:
        raw = self._retry(lambda: ak.fund_individual_basic_info_xq(symbol=share_code))
        required = {"item", "value"}
        missing = required.difference(raw.columns)
        if missing:
            raise ValueError(f"基金 {share_code} 基础信息缺少字段：{sorted(missing)}")
        values = {
            str(row["item"]).strip(): row["value"]
            for row in raw.to_dict("records")
        }
        current = self._current_fund_status(share_code)
        return {
            "fund_code": share_code,
            "inception_date": pd.to_datetime(values.get("成立时间"), errors="coerce"),
            "latest_scale_cny": _parse_chinese_amount(values.get("最新规模")),
            "fund_company": _text_or_none(values.get("基金公司")),
            "fund_manager": _text_or_none(values.get("基金经理")),
            "benchmark": _text_or_none(values.get("业绩比较基准")),
            "source_fund_type": _text_or_none(values.get("基金类型")),
            "subscription_status": current.get("subscription_status"),
            "redemption_status": current.get("redemption_status"),
        }

    def _current_fund_status(self, share_code: str) -> dict:
        if self._current_funds_cache is None:
            raw = self._retry(ak.fund_open_fund_daily_em)
            code_column = "基金代码"
            if code_column not in raw:
                raise ValueError("开放式基金每日列表缺少基金代码")
            current = raw.rename(
                columns={
                    "基金代码": "share_code",
                    "申购状态": "subscription_status",
                    "赎回状态": "redemption_status",
                }
            ).copy()
            current["share_code"] = current["share_code"].astype(str).str.zfill(6)
            self._current_funds_cache = current
        matched = self._current_funds_cache[
            self._current_funds_cache["share_code"] == share_code
        ]
        if matched.empty:
            return {"subscription_status": None, "redemption_status": None}
        row = matched.iloc[0]
        return {
            "subscription_status": _text_or_none(row.get("subscription_status")),
            "redemption_status": _text_or_none(row.get("redemption_status")),
        }

    @staticmethod
    def _retry(operation, attempts: int = 3):
        last_error: Exception | None = None
        for attempt in range(attempts):
            try:
                return operation()
            except Exception as error:  # noqa: BLE001 - provider errors need bounded retries
                last_error = error
                if attempt + 1 < attempts:
                    time.sleep(1.5 * (attempt + 1))
        assert last_error is not None
        raise last_error


def _parse_chinese_amount(value) -> float | None:
    text = _text_or_none(value)
    if not text:
        return None
    multipliers = {"万": 10_000.0, "亿": 100_000_000.0}
    for unit, multiplier in multipliers.items():
        if unit in text:
            number = pd.to_numeric(text.replace("元", "").split(unit)[0], errors="coerce")
            return None if pd.isna(number) else round(float(number) * multiplier, 2)
    number = pd.to_numeric(text.replace("元", ""), errors="coerce")
    return None if pd.isna(number) else float(number)


def _text_or_none(value) -> str | None:
    if value is None or pd.isna(value):
        return None
    text = str(value).strip()
    return text if text and text not in {"<NA>", "暂无"} else None
