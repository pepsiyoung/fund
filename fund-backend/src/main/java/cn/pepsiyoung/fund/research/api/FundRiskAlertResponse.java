package cn.pepsiyoung.fund.research.api;

import java.math.BigDecimal;
import java.time.LocalDate;

public record FundRiskAlertResponse(
    String fundCode,
    String name,
    LocalDate navDate,
    BigDecimal return1d,
    BigDecimal return5d,
    BigDecimal currentDrawdown,
    BigDecimal volatility20d,
    String alertLevel,
    String alertReason
) {
}
