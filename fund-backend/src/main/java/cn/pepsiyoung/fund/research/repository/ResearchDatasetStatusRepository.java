package cn.pepsiyoung.fund.research.repository;

import cn.pepsiyoung.fund.research.domain.ResearchDatasetStatus;
import org.springframework.data.jpa.repository.JpaRepository;

public interface ResearchDatasetStatusRepository extends JpaRepository<ResearchDatasetStatus, Short> {
}
