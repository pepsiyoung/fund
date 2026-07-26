package cn.pepsiyoung.fund.research.api;

import java.time.LocalDate;
import java.time.OffsetDateTime;

public record DataAcquisitionRunResponse(
    long id,
    String status,
    String phase,
    String requestSource,
    int totalFunds,
    int processedFunds,
    int successFunds,
    int failedFunds,
    long rowsReceived,
    long rowsInserted,
    long rowsUpdated,
    long rowsUnchanged,
    String currentFundCode,
    String currentFundName,
    LocalDate earliestNavDate,
    LocalDate latestNavDate,
    String errorMessage,
    OffsetDateTime requestedAt,
    OffsetDateTime startedAt,
    OffsetDateTime updatedAt,
    OffsetDateTime finishedAt
) { }
