package cn.pepsiyoung.fund.research.api;

import java.time.OffsetDateTime;
import java.util.Map;

public record ModelTrainingRunResponse(
    long id,
    String status,
    String phase,
    double progressPercent,
    String currentStep,
    int minimumPositiveSamples,
    Integer sampleCount,
    Integer positiveSampleCount,
    String modelVersion,
    Map<String, Object> metrics,
    String errorMessage,
    OffsetDateTime requestedAt,
    OffsetDateTime startedAt,
    OffsetDateTime updatedAt,
    OffsetDateTime finishedAt
) {
}
