import pandas as pd

from fund_pipeline.normalize import enrich_share_groups


def test_share_classes_are_grouped_only_when_multiple_candidates_exist() -> None:
    funds = pd.DataFrame(
        [
            {"share_code": "000001", "share_name": "示例成长A", "category": "EQUITY"},
            {"share_code": "000002", "share_name": "示例成长C", "category": "EQUITY"},
            {"share_code": "000003", "share_name": "独立基金A", "category": "EQUITY"},
        ]
    )

    result = enrich_share_groups(funds)

    grouped = result[result["share_code"].isin(["000001", "000002"])]
    standalone = result[result["share_code"] == "000003"].iloc[0]
    assert grouped["entity_key"].nunique() == 1
    assert standalone["entity_name"] == "独立基金A"
