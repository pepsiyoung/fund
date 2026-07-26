package cn.pepsiyoung.fund.research.api;

import cn.pepsiyoung.fund.research.domain.FundCategory;
import cn.pepsiyoung.fund.research.domain.TrendState;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;
import java.util.Map;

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
    String ruleVersion,
    BigDecimal safeM1Probability,
    BigDecimal drawdown12Probability,
    BigDecimal m2Probability,
    BigDecimal m3Probability,
    TrendState modelState,
    String modelStateReason,
    String decisionSource,
    String modelVersion,
    List<Map<String, Object>> topDrivers
) {
}
