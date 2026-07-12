package cn.pepsiyoung.fund.research.api;

import java.math.BigDecimal;
import java.time.LocalDate;

public record FundUniverseResponse(
    String fundCode,
    String name,
    String category,
    LocalDate inceptionDate,
    String fundManager,
    String fundCompany,
    BigDecimal latestScaleCny,
    String subscriptionStatus,
    String redemptionStatus,
    boolean eligible,
    String eligibilityStatus,
    String eligibilityReason
) {
}
