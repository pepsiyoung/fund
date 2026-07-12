package cn.pepsiyoung.fund.research.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.OffsetDateTime;

@Entity
@Table(name = "fund_weekly_snapshot")
public class FundWeeklySnapshot {

  @Id
  @GeneratedValue(strategy = GenerationType.IDENTITY)
  private Long id;

  @ManyToOne(fetch = FetchType.LAZY, optional = false)
  @JoinColumn(name = "fund_id", nullable = false)
  private FundEntity fund;

  @Column(name = "week_date", nullable = false)
  private LocalDate weekDate;

  @Column(name = "adjusted_nav", nullable = false, precision = 18, scale = 8)
  private BigDecimal adjustedNav;

  @Column(name = "return_4w", precision = 18, scale = 8)
  private BigDecimal return4w;

  @Column(name = "return_13w", precision = 18, scale = 8)
  private BigDecimal return13w;

  @Column(name = "return_26w", precision = 18, scale = 8)
  private BigDecimal return26w;

  @Column(name = "return_52w", precision = 18, scale = 8)
  private BigDecimal return52w;

  @Column(name = "distance_52w_high", precision = 18, scale = 8)
  private BigDecimal distance52wHigh;

  @Column(name = "current_drawdown", precision = 18, scale = 8)
  private BigDecimal currentDrawdown;

  @Column(name = "ma_13w", precision = 18, scale = 8)
  private BigDecimal ma13w;

  @Column(name = "ma_26w", precision = 18, scale = 8)
  private BigDecimal ma26w;

  @Column(name = "ma_52w", precision = 18, scale = 8)
  private BigDecimal ma52w;

  @Enumerated(EnumType.STRING)
  @Column(name = "trend_state", nullable = false, length = 24)
  private TrendState trendState;

  @Column(name = "state_reason", nullable = false, length = 500)
  private String stateReason;

  @Column(name = "research_score", precision = 8, scale = 4)
  private BigDecimal researchScore;

  @Column(name = "is_latest", nullable = false)
  private boolean latest;

  @Column(name = "data_version", nullable = false, length = 80)
  private String dataVersion;

  @Column(name = "rule_version", nullable = false, length = 40)
  private String ruleVersion;

  @Column(name = "generated_at", nullable = false, insertable = false, updatable = false)
  private OffsetDateTime generatedAt;

  protected FundWeeklySnapshot() {
  }

  public FundEntity getFund() {
    return fund;
  }

  public LocalDate getWeekDate() {
    return weekDate;
  }

  public BigDecimal getAdjustedNav() {
    return adjustedNav;
  }

  public BigDecimal getReturn4w() {
    return return4w;
  }

  public BigDecimal getReturn13w() {
    return return13w;
  }

  public BigDecimal getReturn26w() {
    return return26w;
  }

  public BigDecimal getReturn52w() {
    return return52w;
  }

  public BigDecimal getDistance52wHigh() {
    return distance52wHigh;
  }

  public BigDecimal getCurrentDrawdown() {
    return currentDrawdown;
  }

  public BigDecimal getMa13w() {
    return ma13w;
  }

  public BigDecimal getMa26w() {
    return ma26w;
  }

  public BigDecimal getMa52w() {
    return ma52w;
  }

  public TrendState getTrendState() {
    return trendState;
  }

  public String getStateReason() {
    return stateReason;
  }

  public BigDecimal getResearchScore() {
    return researchScore;
  }

  public boolean isLatest() {
    return latest;
  }

  public String getDataVersion() {
    return dataVersion;
  }

  public String getRuleVersion() {
    return ruleVersion;
  }
}
