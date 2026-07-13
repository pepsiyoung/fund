package cn.pepsiyoung.fund.research.api;

import cn.pepsiyoung.fund.research.domain.TrendState;
import java.time.LocalDate;

public record FundStateChangeResponse(
    String fundCode,
    String name,
    LocalDate changeDate,
    TrendState fromState,
    TrendState toState,
    String changeReason,
    String ruleVersion
) {
}
