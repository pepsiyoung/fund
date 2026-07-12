package cn.pepsiyoung.fund.research.repository;

import cn.pepsiyoung.fund.research.domain.FundEntity;
import java.util.Optional;
import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;

public interface FundEntityRepository extends JpaRepository<FundEntity, Long> {

  Optional<FundEntity> findByFundCode(String fundCode);

  List<FundEntity> findAllByOrderByFundCodeAsc();
}
