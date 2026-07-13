package cn.pepsiyoung.fund.research.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import java.math.BigDecimal;
import java.time.LocalDate;

@Entity
@Table(name = "fund_daily_risk_snapshot")
public class FundDailyRiskSnapshot {

  @Id
  @GeneratedValue(strategy = GenerationType.IDENTITY)
  private Long id;

  @ManyToOne(fetch = FetchType.LAZY, optional = false)
  @JoinColumn(name = "fund_id", nullable = false)
  private FundEntity fund;

  @Column(name = "nav_date", nullable = false)
  private LocalDate navDate;

  @Column(name = "return_1d", precision = 18, scale = 8)
  private BigDecimal return1d;

  @Column(name = "return_5d", precision = 18, scale = 8)
  private BigDecimal return5d;

  @Column(name = "current_drawdown", precision = 18, scale = 8)
  private BigDecimal currentDrawdown;

  @Column(name = "volatility_20d", precision = 18, scale = 8)
  private BigDecimal volatility20d;

  @Column(name = "alert_level", nullable = false, length = 16)
  private String alertLevel;

  @Column(name = "alert_reason", nullable = false, length = 500)
  private String alertReason;

  @Column(name = "is_latest", nullable = false)
  private boolean latest;

  protected FundDailyRiskSnapshot() {
  }

  public FundEntity getFund() { return fund; }
  public LocalDate getNavDate() { return navDate; }
  public BigDecimal getReturn1d() { return return1d; }
  public BigDecimal getReturn5d() { return return5d; }
  public BigDecimal getCurrentDrawdown() { return currentDrawdown; }
  public BigDecimal getVolatility20d() { return volatility20d; }
  public String getAlertLevel() { return alertLevel; }
  public String getAlertReason() { return alertReason; }
}
