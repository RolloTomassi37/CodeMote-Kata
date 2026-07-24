package mysqlstore

import (
	"context"
	"database/sql"
	"encoding/json"
	"errors"

	"ruankao-question-bank/backend/internal/domain"
)

func (s *Store) HasReadyQuestionEnrichment(
	ctx context.Context,
	questionID, sourceHash string,
) (bool, error) {
	var count int
	err := s.db.QueryRowContext(ctx, `SELECT COUNT(*)
FROM rq_question_enrichments
WHERE question_id=? AND source_hash=? AND status=?`,
		questionID, sourceHash, domain.EnrichmentStatusReady,
	).Scan(&count)
	return count > 0, err
}

func (s *Store) SaveQuestionEnrichment(
	ctx context.Context,
	enrichment domain.QuestionEnrichment,
) error {
	content, err := json.Marshal(enrichment.Content)
	if err != nil {
		return err
	}
	_, err = s.db.ExecContext(ctx, `INSERT INTO rq_question_enrichments
(question_id, provider, model, prompt_version, schema_version, source_hash,
 content, status, error_message, attempt_count, generated_at)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL, 1, ?)
ON DUPLICATE KEY UPDATE
schema_version=VALUES(schema_version), source_hash=VALUES(source_hash),
content=VALUES(content), status=VALUES(status), error_message=NULL,
attempt_count=attempt_count+1, generated_at=VALUES(generated_at),
updated_at=CURRENT_TIMESTAMP`,
		enrichment.QuestionID, enrichment.Provider, enrichment.Model,
		enrichment.PromptVersion, enrichment.SchemaVersion, enrichment.SourceHash,
		content, domain.EnrichmentStatusReady, enrichment.GeneratedAt,
	)
	return err
}

func (s *Store) SaveQuestionEnrichmentFailure(
	ctx context.Context,
	enrichment domain.QuestionEnrichment,
) error {
	_, err := s.db.ExecContext(ctx, `INSERT INTO rq_question_enrichments
(question_id, provider, model, prompt_version, schema_version, source_hash,
 content, status, error_message, attempt_count, generated_at)
VALUES (?, ?, ?, ?, ?, ?, NULL, ?, ?, 1, NULL)
ON DUPLICATE KEY UPDATE
content=IF(status='ready' AND source_hash=VALUES(source_hash), content, NULL),
error_message=IF(
  status='ready' AND source_hash=VALUES(source_hash),
  error_message,
  VALUES(error_message)
),
generated_at=IF(
  status='ready' AND source_hash=VALUES(source_hash),
  generated_at,
  NULL
),
status=IF(status='ready' AND source_hash=VALUES(source_hash), 'ready', VALUES(status)),
schema_version=VALUES(schema_version), source_hash=VALUES(source_hash),
attempt_count=attempt_count+1, updated_at=CURRENT_TIMESTAMP`,
		enrichment.QuestionID, enrichment.Provider, enrichment.Model,
		enrichment.PromptVersion, enrichment.SchemaVersion, enrichment.SourceHash,
		domain.EnrichmentStatusFailed, enrichment.ErrorMessage,
	)
	return err
}

func (s *Store) LatestReadyQuestionEnrichment(
	ctx context.Context,
	questionID, sourceHash string,
) (domain.QuestionEnrichment, error) {
	var enrichment domain.QuestionEnrichment
	var content []byte
	var generatedAt sql.NullTime
	err := s.db.QueryRowContext(ctx, `SELECT question_id, provider, model,
prompt_version, schema_version, source_hash, content, status, attempt_count,
generated_at
FROM rq_question_enrichments
WHERE question_id=? AND source_hash=? AND status=?
ORDER BY generated_at DESC, updated_at DESC
LIMIT 1`,
		questionID, sourceHash, domain.EnrichmentStatusReady,
	).Scan(
		&enrichment.QuestionID, &enrichment.Provider, &enrichment.Model,
		&enrichment.PromptVersion, &enrichment.SchemaVersion,
		&enrichment.SourceHash, &content, &enrichment.Status,
		&enrichment.AttemptCount, &generatedAt,
	)
	if errors.Is(err, sql.ErrNoRows) {
		return domain.QuestionEnrichment{}, domain.ErrNotFound
	}
	if err != nil {
		return domain.QuestionEnrichment{}, err
	}
	if err := json.Unmarshal(content, &enrichment.Content); err != nil {
		return domain.QuestionEnrichment{}, err
	}
	if generatedAt.Valid {
		enrichment.GeneratedAt = generatedAt.Time
	}
	return enrichment, nil
}

func (s *Store) QuestionEnrichmentCounts(
	ctx context.Context,
) (map[string]int, error) {
	rows, err := s.db.QueryContext(ctx, `SELECT status, COUNT(*)
FROM rq_question_enrichments GROUP BY status`)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	counts := map[string]int{}
	for rows.Next() {
		var status string
		var count int
		if err := rows.Scan(&status, &count); err != nil {
			return nil, err
		}
		counts[status] = count
	}
	return counts, rows.Err()
}

func (s *Store) ListReadyQuestionEnrichments(
	ctx context.Context,
) ([]domain.QuestionEnrichment, error) {
	rows, err := s.db.QueryContext(ctx, `SELECT question_id, provider, model,
prompt_version, schema_version, source_hash, content, status, attempt_count,
generated_at
FROM rq_question_enrichments
WHERE status=?
ORDER BY question_id, generated_at DESC, updated_at DESC`,
		domain.EnrichmentStatusReady,
	)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	enrichments := make([]domain.QuestionEnrichment, 0)
	for rows.Next() {
		var enrichment domain.QuestionEnrichment
		var content []byte
		var generatedAt sql.NullTime
		if err := rows.Scan(
			&enrichment.QuestionID, &enrichment.Provider, &enrichment.Model,
			&enrichment.PromptVersion, &enrichment.SchemaVersion,
			&enrichment.SourceHash, &content, &enrichment.Status,
			&enrichment.AttemptCount, &generatedAt,
		); err != nil {
			return nil, err
		}
		if err := json.Unmarshal(content, &enrichment.Content); err != nil {
			return nil, err
		}
		if generatedAt.Valid {
			enrichment.GeneratedAt = generatedAt.Time
		}
		enrichments = append(enrichments, enrichment)
	}
	return enrichments, rows.Err()
}
