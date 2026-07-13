package cn.pepsiyoung.fund.research.api;

import cn.pepsiyoung.fund.research.domain.TrendState;
import cn.pepsiyoung.fund.research.service.ResearchQueryService;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.Pattern;
import java.util.List;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@Validated
@RestController
@RequestMapping("/api/v1/research")
public class ResearchController {

  private final ResearchQueryService researchQueryService;

  public ResearchController(ResearchQueryService researchQueryService) {
    this.researchQueryService = researchQueryService;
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
}
