from __future__ import annotations

import re

import pandas as pd


SHARE_SUFFIX = re.compile(r"(?:基金)?([A-H])$")


def enrich_share_groups(funds: pd.DataFrame) -> pd.DataFrame:
    """用保守名称规则生成基金主体分组，原始份额代码始终保留。"""
    result = funds.copy()
    result["share_type"] = result["share_name"].str.extract(SHARE_SUFFIX, expand=False)
    result["base_name_candidate"] = result["share_name"].str.replace(
        SHARE_SUFFIX, "", regex=True
    )

    candidate_counts = result.groupby("base_name_candidate")["share_code"].transform("count")
    result["entity_name"] = result["share_name"]
    grouped = candidate_counts > 1
    result.loc[grouped, "entity_name"] = result.loc[grouped, "base_name_candidate"]

    result["entity_key"] = (
        result["category"].astype(str) + ":" + result["entity_name"].astype(str)
    )
    result["primary_priority"] = result["share_type"].map(
        {"A": 0, "B": 1, "C": 2, "E": 3}
    ).fillna(4)
    return result.drop(columns=["base_name_candidate"])


def choose_primary_shares(funds: pd.DataFrame) -> pd.DataFrame:
    return (
        funds.sort_values(["entity_key", "primary_priority", "share_code"])
        .drop_duplicates("entity_key", keep="first")
        .reset_index(drop=True)
    )
