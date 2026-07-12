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
}
