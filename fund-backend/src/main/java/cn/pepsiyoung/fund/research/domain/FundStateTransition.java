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
import java.time.LocalDate;

@Entity
@Table(name = "fund_state_transition")
public class FundStateTransition {

  @Id
  @GeneratedValue(strategy = GenerationType.IDENTITY)
  private Long id;

  @ManyToOne(fetch = FetchType.LAZY, optional = false)
  @JoinColumn(name = "fund_id", nullable = false)
  private FundEntity fund;

  @Column(name = "change_date", nullable = false)
  private LocalDate changeDate;

  @Enumerated(EnumType.STRING)
  @Column(name = "from_state", nullable = false, length = 24)
  private TrendState fromState;

  @Enumerated(EnumType.STRING)
  @Column(name = "to_state", nullable = false, length = 24)
  private TrendState toState;

  @Column(name = "change_reason", nullable = false, length = 500)
  private String changeReason;

  @Column(name = "rule_version", nullable = false, length = 40)
  private String ruleVersion;

  protected FundStateTransition() {
  }

  public FundEntity getFund() { return fund; }
  public LocalDate getChangeDate() { return changeDate; }
  public TrendState getFromState() { return fromState; }
  public TrendState getToState() { return toState; }
  public String getChangeReason() { return changeReason; }
  public String getRuleVersion() { return ruleVersion; }
}
