package cn.pepsiyoung.fund.research.repository;

import cn.pepsiyoung.fund.research.domain.FundStateTransition;
import java.util.List;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;

public interface FundStateTransitionRepository extends JpaRepository<FundStateTransition, Long> {
  List<FundStateTransition> findAllByOrderByChangeDateDescIdDesc(Pageable pageable);
}
