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
import java.util.List;
import java.util.Map;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;

@Entity
@Table(name = "fund_model_prediction")
public class FundModelPrediction {

  @Id
  @GeneratedValue(strategy = GenerationType.IDENTITY)
  private Long id;

  @ManyToOne(fetch = FetchType.LAZY, optional = false)
  @JoinColumn(name = "fund_id", nullable = false)
  private FundEntity fund;

  @Column(name = "prediction_date", nullable = false)
  private LocalDate predictionDate;

  @Column(name = "safe_m1_probability", nullable = false, precision = 10, scale = 8)
  private BigDecimal safeM1Probability;

  @Column(name = "drawdown_12_probability", nullable = false, precision = 10, scale = 8)
  private BigDecimal drawdown12Probability;

  @Column(name = "m2_probability", precision = 10, scale = 8)
  private BigDecimal m2Probability;

  @Column(name = "m3_probability", precision = 10, scale = 8)
  private BigDecimal m3Probability;

  @Enumerated(EnumType.STRING)
  @Column(name = "model_state", nullable = false, length = 24)
  private TrendState modelState;

  @Column(name = "model_state_reason", nullable = false, length = 500)
  private String modelStateReason;

  @Column(name = "decision_source", nullable = false, length = 16)
  private String decisionSource;

  @JdbcTypeCode(SqlTypes.JSON)
  @Column(name = "top_drivers", nullable = false, columnDefinition = "json")
  private List<Map<String, Object>> topDrivers;

  @Column(name = "model_version", nullable = false, length = 100)
  private String modelVersion;

  @Column(name = "is_latest", nullable = false)
  private boolean latest;

  @Column(name = "generated_at", nullable = false, insertable = false, updatable = false)
  private OffsetDateTime generatedAt;

  protected FundModelPrediction() {
  }

  public BigDecimal getSafeM1Probability() { return safeM1Probability; }
  public BigDecimal getDrawdown12Probability() { return drawdown12Probability; }
  public BigDecimal getM2Probability() { return m2Probability; }
  public BigDecimal getM3Probability() { return m3Probability; }
  public TrendState getModelState() { return modelState; }
  public String getModelStateReason() { return modelStateReason; }
  public String getDecisionSource() { return decisionSource; }
  public List<Map<String, Object>> getTopDrivers() { return topDrivers; }
  public String getModelVersion() { return modelVersion; }
}
