package cn.pepsiyoung.fund.research.api;

import java.time.LocalDate;
import java.time.OffsetDateTime;

public record DatasetStatusResponse(
    String status,
    LocalDate dataThrough,
    String dataVersion,
    String message,
    OffsetDateTime updatedAt
) {
}
