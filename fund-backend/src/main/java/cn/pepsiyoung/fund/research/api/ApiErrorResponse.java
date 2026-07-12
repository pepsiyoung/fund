package cn.pepsiyoung.fund.research.api;

import java.time.OffsetDateTime;

public record ApiErrorResponse(
    String code,
    String message,
    OffsetDateTime timestamp
) {
}
