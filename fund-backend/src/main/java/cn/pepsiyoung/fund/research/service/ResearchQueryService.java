package cn.pepsiyoung.fund.research.service;

import cn.pepsiyoung.fund.research.api.DashboardSummaryResponse;
import cn.pepsiyoung.fund.research.api.DatasetStatusResponse;
import cn.pepsiyoung.fund.research.api.FundCandidateResponse;
import cn.pepsiyoung.fund.research.api.FundDetailResponse;
import cn.pepsiyoung.fund.research.api.FundSnapshotResponse;
import cn.pepsiyoung.fund.research.api.FundStateChangeResponse;
import cn.pepsiyoung.fund.research.api.FundRiskAlertResponse;
import cn.pepsiyoung.fund.research.api.FundUniverseResponse;
import cn.pepsiyoung.fund.research.domain.FundEntity;
import cn.pepsiyoung.fund.research.domain.FundModelPrediction;
import cn.pepsiyoung.fund.research.domain.FundWeeklySnapshot;
import cn.pepsiyoung.fund.research.domain.ResearchDatasetStatus;
import cn.pepsiyoung.fund.research.domain.TrendState;
import cn.pepsiyoung.fund.research.repository.FundEntityRepository;
import cn.pepsiyoung.fund.research.repository.FundModelPredictionRepository;
import cn.pepsiyoung.fund.research.repository.FundDailyRiskSnapshotRepository;
import cn.pepsiyoung.fund.research.repository.FundStateTransitionRepository;
import cn.pepsiyoung.fund.research.repository.FundWeeklySnapshotRepository;
import cn.pepsiyoung.fund.research.repository.ResearchDatasetStatusRepository;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import org.springframework.data.domain.PageRequest;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
@Transactional(readOnly = true)
public class ResearchQueryService {

  private static final short DATASET_STATUS_ID = 1;
  private static final List<TrendState> DEFAULT_CANDIDATE_STATES = List.of(
      TrendState.CONFIRMED,
      TrendState.HOLDING,
      TrendState.PREPARING,
      TrendState.COOLING
  );

  private final FundEntityRepository fundEntityRepository;
  private final FundWeeklySnapshotRepository snapshotRepository;
  private final ResearchDatasetStatusRepository datasetStatusRepository;
  private final FundStateTransitionRepository stateTransitionRepository;
  private final FundDailyRiskSnapshotRepository dailyRiskSnapshotRepository;
  private final FundModelPredictionRepository modelPredictionRepository;

  public ResearchQueryService(
      FundEntityRepository fundEntityRepository,
      FundWeeklySnapshotRepository snapshotRepository,
      ResearchDatasetStatusRepository datasetStatusRepository,
      FundStateTransitionRepository stateTransitionRepository,
      FundDailyRiskSnapshotRepository dailyRiskSnapshotRepository,
      FundModelPredictionRepository modelPredictionRepository
  ) {
    this.fundEntityRepository = fundEntityRepository;
    this.snapshotRepository = snapshotRepository;
    this.datasetStatusRepository = datasetStatusRepository;
    this.stateTransitionRepository = stateTransitionRepository;
    this.dailyRiskSnapshotRepository = dailyRiskSnapshotRepository;
    this.modelPredictionRepository = modelPredictionRepository;
  }

  public DashboardSummaryResponse getDashboardSummary() {
    ResearchDatasetStatus status = getDatasetStatus();
    Map<String, Long> stateCounts = new java.util.LinkedHashMap<>();
    for (TrendState state : TrendState.values()) {
      stateCounts.put(
          state.name(),
          snapshotRepository.countByLatestTrueAndFundCurrentEligibleTrueAndTrendState(state)
      );
    }

    long activeCandidateCount = DEFAULT_CANDIDATE_STATES.stream()
        .mapToLong(state -> stateCounts.getOrDefault(state.name(), 0L))
        .sum();

    return new DashboardSummaryResponse(
        status.getDataThrough(),
        status.getFundCount(),
        status.getEligibleCount(),
        activeCandidateCount,
        stateCounts,
        toDatasetResponse(status)
    );
  }

  public List<FundCandidateResponse> getCandidates(List<TrendState> requestedStates, int limit) {
    List<TrendState> states = requestedStates == null || requestedStates.isEmpty()
        ? DEFAULT_CANDIDATE_STATES
        : new ArrayList<>(requestedStates);

    return snapshotRepository
        .findByLatestTrueAndFundCurrentEligibleTrueAndTrendStateInOrderByResearchScoreDesc(
            states,
            PageRequest.of(0, Math.min(Math.max(limit, 1), 100))
        )
        .stream()
        .map(this::toCandidateResponse)
        .toList();
  }

  public List<FundUniverseResponse> getUniverse() {
    return fundEntityRepository.findAllByOrderByFundCodeAsc().stream()
        .map(fund -> new FundUniverseResponse(
            fund.getFundCode(),
            fund.getName(),
            fund.getCategory().name(),
            fund.getInceptionDate(),
            fund.getFundManager(),
            fund.getFundCompany(),
            fund.getLatestScaleCny(),
            fund.getCurrentSubscriptionStatus(),
            fund.getCurrentRedemptionStatus(),
            fund.isCurrentEligible(),
            fund.getEligibilityStatus(),
            fund.getEligibilityReason()
        ))
        .toList();
  }

  public List<FundStateChangeResponse> getRecentStateChanges(int limit) {
    return stateTransitionRepository
        .findAllByOrderByChangeDateDescIdDesc(PageRequest.of(0, Math.min(Math.max(limit, 1), 100)))
        .stream()
        .map(change -> new FundStateChangeResponse(
            change.getFund().getFundCode(),
            change.getFund().getName(),
            change.getChangeDate(),
            change.getFromState(),
            change.getToState(),
            change.getChangeReason(),
            change.getRuleVersion()
        ))
        .toList();
  }

  public List<FundRiskAlertResponse> getRiskAlerts(int limit) {
    return dailyRiskSnapshotRepository
        .findByLatestTrueAndAlertLevelNotOrderByCurrentDrawdownAsc(
            "NORMAL",
            PageRequest.of(0, Math.min(Math.max(limit, 1), 100))
        )
        .stream()
        .map(alert -> new FundRiskAlertResponse(
            alert.getFund().getFundCode(),
            alert.getFund().getName(),
            alert.getNavDate(),
            alert.getReturn1d(),
            alert.getReturn5d(),
            alert.getCurrentDrawdown(),
            alert.getVolatility20d(),
            alert.getAlertLevel(),
            alert.getAlertReason()
        ))
        .toList();
  }

  public FundDetailResponse getFundDetail(String fundCode) {
    FundEntity fund = fundEntityRepository.findByFundCode(fundCode)
        .orElseThrow(() -> new FundNotFoundException(fundCode));

    List<FundSnapshotResponse> snapshots = snapshotRepository
        .findTop104ByFundIdOrderByWeekDateDesc(fund.getId())
        .reversed()
        .stream()
        .map(this::toSnapshotResponse)
        .toList();

    return new FundDetailResponse(
        fund.getFundCode(),
        fund.getName(),
        fund.getCategory(),
        fund.getPrimaryShareCode(),
        fund.getInceptionDate(),
        fund.getFundManager(),
        fund.getLifecycleStatus(),
        snapshots
    );
  }

  private ResearchDatasetStatus getDatasetStatus() {
    return datasetStatusRepository.findById(DATASET_STATUS_ID)
        .orElseThrow(() -> new IllegalStateException("研究数据状态尚未初始化"));
  }

  private DatasetStatusResponse toDatasetResponse(ResearchDatasetStatus status) {
    return new DatasetStatusResponse(
        status.getStatus(),
        status.getDataThrough(),
        status.getDataVersion(),
        status.getMessage(),
        status.getUpdatedAt()
    );
  }

  private FundCandidateResponse toCandidateResponse(FundWeeklySnapshot snapshot) {
    FundEntity fund = snapshot.getFund();
    FundModelPrediction prediction = modelPredictionRepository
        .findFirstByFundIdAndPredictionDateOrderByGeneratedAtDesc(
            fund.getId(), snapshot.getWeekDate()
        )
        .orElse(null);
    boolean modelDecision = prediction != null && "MODEL".equals(prediction.getDecisionSource());
    return new FundCandidateResponse(
        fund.getFundCode(),
        fund.getName(),
        fund.getCategory(),
        fund.getFundManager(),
        snapshot.getWeekDate(),
        modelDecision ? prediction.getModelState() : snapshot.getTrendState(),
        modelDecision ? prediction.getModelStateReason() : snapshot.getStateReason(),
        snapshot.getAdjustedNav(),
        snapshot.getReturn4w(),
        snapshot.getReturn13w(),
        snapshot.getReturn26w(),
        snapshot.getReturn52w(),
        snapshot.getCurrentDrawdown(),
        snapshot.getDistance52wHigh(),
        modelDecision
            ? prediction.getSafeM1Probability().movePointRight(2)
            : snapshot.getResearchScore(),
        snapshot.getRuleVersion(),
        prediction == null ? null : prediction.getSafeM1Probability(),
        prediction == null ? null : prediction.getDrawdown12Probability(),
        prediction == null ? null : prediction.getM2Probability(),
        prediction == null ? null : prediction.getM3Probability(),
        prediction == null ? null : prediction.getModelState(),
        prediction == null ? null : prediction.getModelStateReason(),
        prediction == null ? "RULE" : prediction.getDecisionSource(),
        prediction == null ? null : prediction.getModelVersion(),
        prediction == null ? List.of() : prediction.getTopDrivers()
    );
  }

  private FundSnapshotResponse toSnapshotResponse(FundWeeklySnapshot snapshot) {
    return new FundSnapshotResponse(
        snapshot.getWeekDate(),
        snapshot.getAdjustedNav(),
        snapshot.getReturn4w(),
        snapshot.getReturn13w(),
        snapshot.getReturn26w(),
        snapshot.getReturn52w(),
        snapshot.getCurrentDrawdown(),
        snapshot.getDistance52wHigh(),
        snapshot.getMa13w(),
        snapshot.getMa26w(),
        snapshot.getMa52w(),
        snapshot.getTrendState(),
        snapshot.getStateReason()
    );
  }
}
