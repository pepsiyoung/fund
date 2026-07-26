package cn.pepsiyoung.fund.research.api;

import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;

public record ModelTrainingRequest(
    @Min(20) @Max(10000) int minimumPositiveSamples
) {
}
