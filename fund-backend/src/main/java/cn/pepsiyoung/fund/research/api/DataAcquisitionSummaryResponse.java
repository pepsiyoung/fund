package cn.pepsiyoung.fund.research.api;

import java.time.LocalDate;
import java.time.OffsetDateTime;

public record DataAcquisitionSummaryResponse(
    long fundCount,
    long navRowCount,
    long metadataSnapshotCount,
    long revisionCount,
    LocalDate earliestNavDate,
    LocalDate latestNavDate,
    OffsetDateTime lastCheckedAt,
    String schedule,
    DataAcquisitionRunResponse activeRun,
    DataAcquisitionRunResponse latestRun
) { }
