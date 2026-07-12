package cn.pepsiyoung.fund.research.api;

import cn.pepsiyoung.fund.research.domain.TrendState;
import java.math.BigDecimal;
import java.time.LocalDate;

public record FundSnapshotResponse(
    LocalDate weekDate,
    BigDecimal adjustedNav,
    BigDecimal return4w,
    BigDecimal return13w,
    BigDecimal return26w,
    BigDecimal return52w,
    BigDecimal currentDrawdown,
    BigDecimal distance52wHigh,
    BigDecimal ma13w,
    BigDecimal ma26w,
    BigDecimal ma52w,
    TrendState state,
    String stateReason
) {
}
