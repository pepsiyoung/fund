package cn.pepsiyoung.fund.research.api;

import java.time.LocalDate;
import java.util.Map;

public record DashboardSummaryResponse(
    LocalDate asOf,
    long universeCount,
    long eligibleCount,
    long activeCandidateCount,
    Map<String, Long> stateCounts,
    DatasetStatusResponse dataset
) {
}
