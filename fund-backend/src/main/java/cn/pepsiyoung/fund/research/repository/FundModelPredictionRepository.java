package cn.pepsiyoung.fund.research.repository;

import cn.pepsiyoung.fund.research.domain.FundModelPrediction;
import java.time.LocalDate;
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;

public interface FundModelPredictionRepository extends JpaRepository<FundModelPrediction, Long> {
  Optional<FundModelPrediction> findFirstByFundIdAndPredictionDateOrderByGeneratedAtDesc(
      Long fundId,
      LocalDate predictionDate
  );
}
