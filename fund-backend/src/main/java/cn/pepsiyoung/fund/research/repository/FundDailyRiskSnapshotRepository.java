package cn.pepsiyoung.fund.research.repository;

import cn.pepsiyoung.fund.research.domain.FundDailyRiskSnapshot;
import java.util.List;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;

public interface FundDailyRiskSnapshotRepository extends JpaRepository<FundDailyRiskSnapshot, Long> {
  List<FundDailyRiskSnapshot> findByLatestTrueAndAlertLevelNotOrderByCurrentDrawdownAsc(
      String alertLevel,
      Pageable pageable
  );
}
