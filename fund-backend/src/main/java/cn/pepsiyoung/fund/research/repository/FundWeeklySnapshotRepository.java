package cn.pepsiyoung.fund.research.repository;

import cn.pepsiyoung.fund.research.domain.FundWeeklySnapshot;
import cn.pepsiyoung.fund.research.domain.TrendState;
import java.util.Collection;
import java.util.List;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;

public interface FundWeeklySnapshotRepository extends JpaRepository<FundWeeklySnapshot, Long> {

  long countByLatestTrue();

  long countByLatestTrueAndFundCurrentEligibleTrueAndTrendState(TrendState trendState);

  List<FundWeeklySnapshot> findByLatestTrueAndFundCurrentEligibleTrueAndTrendStateInOrderByResearchScoreDesc(
      Collection<TrendState> states,
      Pageable pageable
  );

  List<FundWeeklySnapshot> findTop104ByFundIdOrderByWeekDateDesc(Long fundId);
}
