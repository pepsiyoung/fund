package cn.pepsiyoung.fund.research.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.time.LocalDate;
import java.time.OffsetDateTime;

@Entity
@Table(name = "research_dataset_status")
public class ResearchDatasetStatus {

  @Id
  private Short id;

  @Column(nullable = false, length = 24)
  private String status;

  @Column(name = "data_through")
  private LocalDate dataThrough;

  @Column(name = "data_version", length = 80)
  private String dataVersion;

  @Column(name = "fund_count", nullable = false)
  private int fundCount;

  @Column(name = "eligible_count", nullable = false)
  private int eligibleCount;

  @Column(length = 500)
  private String message;

  @Column(name = "updated_at", nullable = false, insertable = false, updatable = false)
  private OffsetDateTime updatedAt;

  protected ResearchDatasetStatus() {
  }

  public String getStatus() {
    return status;
  }

  public LocalDate getDataThrough() {
    return dataThrough;
  }

  public String getDataVersion() {
    return dataVersion;
  }

  public int getFundCount() {
    return fundCount;
  }

  public int getEligibleCount() {
    return eligibleCount;
  }

  public String getMessage() {
    return message;
  }

  public OffsetDateTime getUpdatedAt() {
    return updatedAt;
  }
}
