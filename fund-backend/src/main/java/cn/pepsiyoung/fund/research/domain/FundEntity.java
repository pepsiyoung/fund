package cn.pepsiyoung.fund.research.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.math.BigDecimal;

@Entity
@Table(name = "fund_entity")
public class FundEntity {

  @Id
  @GeneratedValue(strategy = GenerationType.IDENTITY)
  private Long id;

  @Column(name = "fund_code", nullable = false, unique = true, length = 16)
  private String fundCode;

  @Column(nullable = false, length = 160)
  private String name;

  @Enumerated(EnumType.STRING)
  @Column(nullable = false, length = 40)
  private FundCategory category;

  @Column(name = "primary_share_code", nullable = false, length = 16)
  private String primaryShareCode;

  @Column(name = "inception_date")
  private LocalDate inceptionDate;

  @Column(name = "fund_manager", length = 120)
  private String fundManager;

  @Enumerated(EnumType.STRING)
  @Column(name = "lifecycle_status", nullable = false, length = 24)
  private FundLifecycleStatus lifecycleStatus;

  @Column(name = "fund_company", length = 160)
  private String fundCompany;

  @Column(name = "latest_scale_cny", precision = 20, scale = 2)
  private BigDecimal latestScaleCny;

  @Column(name = "current_subscription_status", length = 40)
  private String currentSubscriptionStatus;

  @Column(name = "current_redemption_status", length = 40)
  private String currentRedemptionStatus;

  @Column(name = "current_eligible", nullable = false)
  private boolean currentEligible;

  @Column(name = "eligibility_status", nullable = false, length = 24)
  private String eligibilityStatus;

  @Column(name = "eligibility_reason", length = 1000)
  private String eligibilityReason;

  @Column(name = "created_at", nullable = false, insertable = false, updatable = false)
  private OffsetDateTime createdAt;

  @Column(name = "updated_at", nullable = false, insertable = false, updatable = false)
  private OffsetDateTime updatedAt;

  protected FundEntity() {
  }

  public Long getId() {
    return id;
  }

  public String getFundCode() {
    return fundCode;
  }

  public String getName() {
    return name;
  }

  public FundCategory getCategory() {
    return category;
  }

  public String getPrimaryShareCode() {
    return primaryShareCode;
  }

  public LocalDate getInceptionDate() {
    return inceptionDate;
  }

  public String getFundManager() {
    return fundManager;
  }

  public FundLifecycleStatus getLifecycleStatus() {
    return lifecycleStatus;
  }

  public String getFundCompany() {
    return fundCompany;
  }

  public BigDecimal getLatestScaleCny() {
    return latestScaleCny;
  }

  public String getCurrentSubscriptionStatus() {
    return currentSubscriptionStatus;
  }

  public String getCurrentRedemptionStatus() {
    return currentRedemptionStatus;
  }

  public boolean isCurrentEligible() {
    return currentEligible;
  }

  public String getEligibilityStatus() {
    return eligibilityStatus;
  }

  public String getEligibilityReason() {
    return eligibilityReason;
  }
}
