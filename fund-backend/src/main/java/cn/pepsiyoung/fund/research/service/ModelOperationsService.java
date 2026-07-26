package cn.pepsiyoung.fund.research.service;

import cn.pepsiyoung.fund.research.api.ModelSummaryResponse;
import cn.pepsiyoung.fund.research.api.ModelTrainingRunResponse;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.util.List;
import java.util.Map;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.core.type.TypeReference;
import tools.jackson.databind.ObjectMapper;

@Service
public class ModelOperationsService {

  private static final TypeReference<Map<String, Object>> JSON_MAP = new TypeReference<>() { };

  private final JdbcClient jdbc;
  private final ObjectMapper objectMapper;

  public ModelOperationsService(JdbcClient jdbc, ObjectMapper objectMapper) {
    this.jdbc = jdbc;
    this.objectMapper = objectMapper;
  }

  @Transactional(readOnly = true)
  public ModelSummaryResponse getSummary() {
    long featureSamples = count(
        """
        SELECT COUNT(*) FROM fund_model_feature_snapshot
        WHERE feature_version = (
          SELECT feature_version FROM fund_model_feature_snapshot ORDER BY generated_at DESC LIMIT 1
        )
        """
    );
    long auditedSamples = count(
        """
        SELECT COUNT(*) FROM fund_model_feature_snapshot
        WHERE audit_passed = TRUE AND feature_version = (
          SELECT feature_version FROM fund_model_feature_snapshot ORDER BY generated_at DESC LIMIT 1
        )
        """
    );
    long matureSamples = count(
        """
        SELECT COUNT(*) FROM fund_wave_label l
        JOIN fund_model_feature_snapshot f
          ON f.fund_id = l.fund_id AND f.week_date = l.week_date
        WHERE l.safe_m1_mature = TRUE AND f.audit_passed = TRUE
          AND l.label_version = (
            SELECT label_version FROM fund_wave_label ORDER BY generated_at DESC LIMIT 1
          )
          AND f.feature_version = (
            SELECT feature_version FROM fund_model_feature_snapshot ORDER BY generated_at DESC LIMIT 1
          )
        """
    );
    long positives = count(
        """
        SELECT COUNT(*) FROM fund_wave_label l
        JOIN fund_model_feature_snapshot f
          ON f.fund_id = l.fund_id AND f.week_date = l.week_date
        WHERE l.safe_m1_mature = TRUE AND l.safe_m1 = TRUE AND f.audit_passed = TRUE
          AND l.label_version = (
            SELECT label_version FROM fund_wave_label ORDER BY generated_at DESC LIMIT 1
          )
          AND f.feature_version = (
            SELECT feature_version FROM fund_model_feature_snapshot ORDER BY generated_at DESC LIMIT 1
          )
        """
    );
    long totalRuns = count("SELECT COUNT(*) FROM model_training_run");
    long successfulRuns = count("SELECT COUNT(*) FROM model_training_run WHERE status = 'SUCCESS'");
    long activeRuns = count(
        "SELECT COUNT(*) FROM model_training_run WHERE status IN ('QUEUED', 'RUNNING')"
    );
    ModelSummaryResponse.LatestModel latest = jdbc.sql(
            """
            SELECT model_version, status, trained_through, promotion_eligible,
                   metrics::text AS metrics_json, created_at
            FROM research_model_registry
            ORDER BY created_at DESC
            LIMIT 1
            """
        )
        .query((result, row) -> new ModelSummaryResponse.LatestModel(
            result.getString("model_version"),
            result.getString("status"),
            result.getObject("trained_through", LocalDate.class),
            result.getBoolean("promotion_eligible"),
            parseJson(result.getString("metrics_json")),
            result.getObject("created_at", OffsetDateTime.class)
        ))
        .optional()
        .orElse(null);
    return new ModelSummaryResponse(
        featureSamples,
        auditedSamples,
        matureSamples,
        positives,
        totalRuns,
        successfulRuns,
        activeRuns,
        latest
    );
  }

  @Transactional(readOnly = true)
  public List<ModelTrainingRunResponse> getRuns(int limit) {
    return jdbc.sql(
            """
            SELECT id, status, phase, progress_percent, current_step,
                   minimum_positive_samples, sample_count,
                   positive_sample_count, model_version, metrics::text AS metrics_json,
                   error_message, requested_at, started_at, updated_at, finished_at
            FROM model_training_run
            ORDER BY requested_at DESC
            LIMIT :limit
            """
        )
        .param("limit", limit)
        .query(this::mapRun)
        .list();
  }

  @Transactional
  public ModelTrainingRunResponse requestTraining(int minimumPositiveSamples) {
    ModelTrainingRunResponse active = jdbc.sql(
            """
            SELECT id, status, phase, progress_percent, current_step,
                   minimum_positive_samples, sample_count,
                   positive_sample_count, model_version, metrics::text AS metrics_json,
                   error_message, requested_at, started_at, updated_at, finished_at
            FROM model_training_run
            WHERE status IN ('QUEUED', 'RUNNING')
            ORDER BY requested_at
            LIMIT 1
            """
        )
        .query(this::mapRun)
        .optional()
        .orElse(null);
    if (active != null) {
      return active;
    }
    Long id = jdbc.sql(
            """
            INSERT INTO model_training_run(status, minimum_positive_samples)
            VALUES ('QUEUED', :minimumPositiveSamples)
            ON CONFLICT DO NOTHING
            RETURNING id
            """
        )
        .param("minimumPositiveSamples", minimumPositiveSamples)
        .query(Long.class)
        .optional()
        .orElse(null);
    if (id == null) {
      return jdbc.sql(
              """
              SELECT id, status, phase, progress_percent, current_step,
                     minimum_positive_samples, sample_count,
                     positive_sample_count, model_version, metrics::text AS metrics_json,
                     error_message, requested_at, started_at, updated_at, finished_at
              FROM model_training_run
              WHERE status IN ('QUEUED', 'RUNNING')
              ORDER BY requested_at
              LIMIT 1
              """
          )
          .query(this::mapRun)
          .single();
    }
    return getRun(id);
  }

  private ModelTrainingRunResponse getRun(long id) {
    return jdbc.sql(
            """
            SELECT id, status, phase, progress_percent, current_step,
                   minimum_positive_samples, sample_count,
                   positive_sample_count, model_version, metrics::text AS metrics_json,
                   error_message, requested_at, started_at, updated_at, finished_at
            FROM model_training_run WHERE id = :id
            """
        )
        .param("id", id)
        .query(this::mapRun)
        .single();
  }

  private long count(String sql) {
    return jdbc.sql(sql).query(Long.class).single();
  }

  private ModelTrainingRunResponse mapRun(ResultSet result, int row) throws SQLException {
    return new ModelTrainingRunResponse(
        result.getLong("id"),
        result.getString("status"),
        result.getString("phase"),
        result.getDouble("progress_percent"),
        result.getString("current_step"),
        result.getInt("minimum_positive_samples"),
        (Integer) result.getObject("sample_count"),
        (Integer) result.getObject("positive_sample_count"),
        result.getString("model_version"),
        parseJson(result.getString("metrics_json")),
        result.getString("error_message"),
        result.getObject("requested_at", OffsetDateTime.class),
        result.getObject("started_at", OffsetDateTime.class),
        result.getObject("updated_at", OffsetDateTime.class),
        result.getObject("finished_at", OffsetDateTime.class)
    );
  }

  private Map<String, Object> parseJson(String value) {
    if (value == null || value.isBlank()) {
      return Map.of();
    }
    try {
      return objectMapper.readValue(value, JSON_MAP);
    } catch (Exception error) {
      throw new IllegalStateException("无法读取模型评估结果", error);
    }
  }
}
