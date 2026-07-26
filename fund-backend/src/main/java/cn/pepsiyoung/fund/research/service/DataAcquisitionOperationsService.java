package cn.pepsiyoung.fund.research.service;

import cn.pepsiyoung.fund.research.api.DataAcquisitionRunResponse;
import cn.pepsiyoung.fund.research.api.DataAcquisitionSummaryResponse;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.util.List;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class DataAcquisitionOperationsService {

  private static final String RUN_COLUMNS = """
      id, status, phase, request_source, total_funds, processed_funds,
      success_funds, failed_funds, rows_received, rows_inserted, rows_updated,
      rows_unchanged, current_fund_code, current_fund_name, earliest_nav_date,
      latest_nav_date, error_message, requested_at, started_at, updated_at, finished_at
      """;

  private final JdbcClient jdbc;
  private final String schedule;

  public DataAcquisitionOperationsService(
      JdbcClient jdbc,
      @Value("${app.sample-sync-schedule:每日 03:00}") String schedule
  ) {
    this.jdbc = jdbc;
    this.schedule = schedule;
  }

  @Transactional(readOnly = true)
  public DataAcquisitionSummaryResponse getSummary() {
    Coverage coverage = jdbc.sql(
            """
            SELECT fund_count, nav_row_count AS nav_count, metadata_snapshot_count,
                   revision_count, earliest_nav_date, latest_nav_date, last_checked_at
            FROM data_acquisition_statistics WHERE id = 1
            """
        )
        .query((result, row) -> new Coverage(
            result.getLong("fund_count"),
            result.getLong("nav_count"),
            result.getLong("metadata_snapshot_count"),
            result.getLong("revision_count"),
            result.getObject("earliest_nav_date", LocalDate.class),
            result.getObject("latest_nav_date", LocalDate.class),
            result.getObject("last_checked_at", OffsetDateTime.class)
        ))
        .single();
    DataAcquisitionRunResponse active = findRun(
        "WHERE status IN ('QUEUED', 'RUNNING', 'PAUSE_REQUESTED', 'PAUSED') ORDER BY requested_at LIMIT 1"
    );
    DataAcquisitionRunResponse latest = findRun("ORDER BY requested_at DESC LIMIT 1");
    return new DataAcquisitionSummaryResponse(
        coverage.fundCount(), coverage.navCount(), coverage.metadataCount(), coverage.revisionCount(),
        coverage.earliest(), coverage.latest(), coverage.lastCheckedAt(), schedule, active, latest
    );
  }

  @Transactional(readOnly = true)
  public List<DataAcquisitionRunResponse> getRuns(int limit) {
    return jdbc.sql("SELECT " + RUN_COLUMNS + " FROM data_acquisition_run ORDER BY requested_at DESC LIMIT :limit")
        .param("limit", limit)
        .query(this::mapRun)
        .list();
  }

  @Transactional
  public DataAcquisitionRunResponse start() {
    DataAcquisitionRunResponse active = findRun(
        "WHERE status IN ('QUEUED', 'RUNNING', 'PAUSE_REQUESTED', 'PAUSED') ORDER BY requested_at LIMIT 1"
    );
    if (active != null) {
      return active;
    }
    Long id = jdbc.sql(
            """
            INSERT INTO data_acquisition_run(status, phase, request_source)
            VALUES ('QUEUED', 'QUEUED', 'MANUAL')
            ON CONFLICT DO NOTHING RETURNING id
            """
        )
        .query(Long.class)
        .optional()
        .orElseThrow(() -> new IllegalStateException("已有数据采集任务"));
    return getRun(id);
  }

  @Transactional
  public DataAcquisitionRunResponse pause(long id) {
    int changed = jdbc.sql(
            """
            UPDATE data_acquisition_run
            SET status = CASE WHEN status = 'QUEUED' THEN 'PAUSED' ELSE 'PAUSE_REQUESTED' END,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = :id AND status IN ('QUEUED', 'RUNNING')
            """
        )
        .param("id", id)
        .update();
    if (changed == 0) {
      throw new IllegalStateException("任务当前不可暂停");
    }
    return getRun(id);
  }

  @Transactional
  public DataAcquisitionRunResponse resume(long id) {
    int changed = jdbc.sql(
            """
            UPDATE data_acquisition_run
            SET status = 'QUEUED', phase = CASE WHEN total_funds = 0 THEN 'QUEUED' ELSE 'FETCHING' END,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = :id AND status = 'PAUSED'
            """
        )
        .param("id", id)
        .update();
    if (changed == 0) {
      throw new IllegalStateException("任务当前不可继续");
    }
    return getRun(id);
  }

  private DataAcquisitionRunResponse findRun(String clause) {
    return jdbc.sql("SELECT " + RUN_COLUMNS + " FROM data_acquisition_run " + clause)
        .query(this::mapRun)
        .optional()
        .orElse(null);
  }

  private DataAcquisitionRunResponse getRun(long id) {
    return jdbc.sql("SELECT " + RUN_COLUMNS + " FROM data_acquisition_run WHERE id = :id")
        .param("id", id)
        .query(this::mapRun)
        .single();
  }

  private DataAcquisitionRunResponse mapRun(ResultSet result, int row) throws SQLException {
    return new DataAcquisitionRunResponse(
        result.getLong("id"), result.getString("status"), result.getString("phase"),
        result.getString("request_source"), result.getInt("total_funds"),
        result.getInt("processed_funds"), result.getInt("success_funds"),
        result.getInt("failed_funds"), result.getLong("rows_received"),
        result.getLong("rows_inserted"), result.getLong("rows_updated"),
        result.getLong("rows_unchanged"), result.getString("current_fund_code"),
        result.getString("current_fund_name"), result.getObject("earliest_nav_date", LocalDate.class),
        result.getObject("latest_nav_date", LocalDate.class), result.getString("error_message"),
        result.getObject("requested_at", OffsetDateTime.class),
        result.getObject("started_at", OffsetDateTime.class),
        result.getObject("updated_at", OffsetDateTime.class),
        result.getObject("finished_at", OffsetDateTime.class)
    );
  }

  private record Coverage(
      long fundCount, long navCount, long metadataCount, long revisionCount,
      LocalDate earliest, LocalDate latest, OffsetDateTime lastCheckedAt
  ) { }
}
