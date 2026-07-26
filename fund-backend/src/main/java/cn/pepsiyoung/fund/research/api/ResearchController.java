package cn.pepsiyoung.fund.research.api;

import cn.pepsiyoung.fund.research.domain.TrendState;
import cn.pepsiyoung.fund.research.service.ResearchQueryService;
import cn.pepsiyoung.fund.research.service.ModelOperationsService;
import cn.pepsiyoung.fund.research.service.DataAcquisitionOperationsService;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.Pattern;
import java.util.List;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.http.ResponseEntity;

@Validated
@RestController
@RequestMapping("/api/v1/research")
public class ResearchController {

  private final ResearchQueryService researchQueryService;
  private final ModelOperationsService modelOperationsService;
  private final DataAcquisitionOperationsService dataAcquisitionOperationsService;

  public ResearchController(
      ResearchQueryService researchQueryService,
      ModelOperationsService modelOperationsService,
      DataAcquisitionOperationsService dataAcquisitionOperationsService
  ) {
    this.researchQueryService = researchQueryService;
    this.modelOperationsService = modelOperationsService;
    this.dataAcquisitionOperationsService = dataAcquisitionOperationsService;
  }

  @GetMapping("/dashboard")
  public DashboardSummaryResponse dashboard() {
    return researchQueryService.getDashboardSummary();
  }

  @GetMapping("/candidates")
  public List<FundCandidateResponse> candidates(
      @RequestParam(required = false) List<TrendState> state,
      @RequestParam(defaultValue = "20") @Min(1) @Max(100) int limit
  ) {
    return researchQueryService.getCandidates(state, limit);
  }

  @GetMapping("/universe")
  public List<FundUniverseResponse> universe() {
    return researchQueryService.getUniverse();
  }

  @GetMapping("/state-changes")
  public List<FundStateChangeResponse> stateChanges(
      @RequestParam(defaultValue = "20") @Min(1) @Max(100) int limit
  ) {
    return researchQueryService.getRecentStateChanges(limit);
  }

  @GetMapping("/risk-alerts")
  public List<FundRiskAlertResponse> riskAlerts(
      @RequestParam(defaultValue = "20") @Min(1) @Max(100) int limit
  ) {
    return researchQueryService.getRiskAlerts(limit);
  }

  @GetMapping("/funds/{fundCode}")
  public FundDetailResponse fundDetail(
      @PathVariable
      @Pattern(regexp = "[A-Za-z0-9_-]{3,16}", message = "基金代码格式不正确")
      String fundCode
  ) {
    return researchQueryService.getFundDetail(fundCode);
  }

  @GetMapping("/models/summary")
  public ModelSummaryResponse modelSummary() {
    return modelOperationsService.getSummary();
  }

  @GetMapping("/models/training-runs")
  public List<ModelTrainingRunResponse> modelTrainingRuns(
      @RequestParam(defaultValue = "20") @Min(1) @Max(100) int limit
  ) {
    return modelOperationsService.getRuns(limit);
  }

  @PostMapping("/models/training-runs")
  public ResponseEntity<ModelTrainingRunResponse> startModelTraining(
      @Valid @RequestBody ModelTrainingRequest request
  ) {
    return ResponseEntity.accepted().body(
        modelOperationsService.requestTraining(request.minimumPositiveSamples())
    );
  }

  @GetMapping("/models/data-acquisition/summary")
  public DataAcquisitionSummaryResponse dataAcquisitionSummary() {
    return dataAcquisitionOperationsService.getSummary();
  }

  @GetMapping("/models/data-acquisition/runs")
  public List<DataAcquisitionRunResponse> dataAcquisitionRuns(
      @RequestParam(defaultValue = "20") @Min(1) @Max(100) int limit
  ) {
    return dataAcquisitionOperationsService.getRuns(limit);
  }

  @PostMapping("/models/data-acquisition/runs")
  public ResponseEntity<DataAcquisitionRunResponse> startDataAcquisition() {
    return ResponseEntity.accepted().body(dataAcquisitionOperationsService.start());
  }

  @PostMapping("/models/data-acquisition/runs/{id}/pause")
  public ResponseEntity<DataAcquisitionRunResponse> pauseDataAcquisition(@PathVariable long id) {
    return ResponseEntity.accepted().body(dataAcquisitionOperationsService.pause(id));
  }

  @PostMapping("/models/data-acquisition/runs/{id}/resume")
  public ResponseEntity<DataAcquisitionRunResponse> resumeDataAcquisition(@PathVariable long id) {
    return ResponseEntity.accepted().body(dataAcquisitionOperationsService.resume(id));
  }
}
