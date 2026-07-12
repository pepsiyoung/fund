package cn.pepsiyoung.fund.research.api;

import cn.pepsiyoung.fund.research.domain.FundCategory;
import cn.pepsiyoung.fund.research.domain.FundLifecycleStatus;
import java.time.LocalDate;
import java.util.List;

public record FundDetailResponse(
    String fundCode,
    String name,
    FundCategory category,
    String primaryShareCode,
    LocalDate inceptionDate,
    String fundManager,
    FundLifecycleStatus lifecycleStatus,
    List<FundSnapshotResponse> snapshots
) {
}
