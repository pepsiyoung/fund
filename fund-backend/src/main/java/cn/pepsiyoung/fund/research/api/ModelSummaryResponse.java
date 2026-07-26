package cn.pepsiyoung.fund.research.api;

import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.util.Map;

public record ModelSummaryResponse(
    long featureSampleCount,
    long auditedSampleCount,
    long matureSampleCount,
    long positiveSampleCount,
    long totalTrainingRuns,
    long successfulTrainingRuns,
    long activeTrainingRuns,
    LatestModel latestModel
) {
  public record LatestModel(
      String modelVersion,
      String status,
      LocalDate trainedThrough,
      boolean promotionEligible,
      Map<String, Object> metrics,
      OffsetDateTime createdAt
  ) {
  }
}
