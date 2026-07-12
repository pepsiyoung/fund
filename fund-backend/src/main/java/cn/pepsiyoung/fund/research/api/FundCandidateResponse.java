package cn.pepsiyoung.fund.research.api;

import cn.pepsiyoung.fund.research.domain.FundCategory;
import cn.pepsiyoung.fund.research.domain.TrendState;
import java.math.BigDecimal;
import java.time.LocalDate;

public record FundCandidateResponse(
    String fundCode,
    String name,
    FundCategory category,
    String fundManager,
    LocalDate weekDate,
    TrendState state,
    String stateReason,
    BigDecimal adjustedNav,
    BigDecimal return4w,
    BigDecimal return13w,
    BigDecimal return26w,
    BigDecimal return52w,
    BigDecimal currentDrawdown,
    BigDecimal distance52wHigh,
    BigDecimal researchScore,
    String ruleVersion
) {
}
