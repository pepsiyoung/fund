from __future__ import annotations

from typing import Protocol, Sequence

import pandas as pd


class FundDataProvider(Protocol):
    name: str

    def list_funds(self, categories: Sequence[str]) -> pd.DataFrame:
        """返回规范化的基金份额主数据。"""

    def fetch_nav(self, share_code: str) -> pd.DataFrame:
        """返回规范化的单份额历史日净值。"""

    def fetch_metadata(self, share_code: str) -> dict:
        """返回基金当前公开基础信息；采集时间由入库层记录。"""
