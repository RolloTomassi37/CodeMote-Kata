package mysqlstore

import (
	"context"
	"database/sql"
	"errors"

	"ruankao-question-bank/backend/internal/domain"
)

func (s *Store) GetAIExplanation(
	ctx context.Context,
	questionID, provider, model string,
	promptVersion int,
) (domain.AIExplanation, error) {
	explanation := domain.AIExplanation{
		QuestionID: questionID, Provider: provider, Model: model, PromptVersion: promptVersion,
	}
	err := s.db.QueryRowContext(ctx, `SELECT content, generated_at
FROM rq_ai_explanations
WHERE question_id=? AND provider=? AND model=? AND prompt_version=?`,
		questionID, provider, model, promptVersion,
	).Scan(&explanation.Content, &explanation.GeneratedAt)
	if errors.Is(err, sql.ErrNoRows) {
		return domain.AIExplanation{}, domain.ErrNotFound
	}
	if err != nil {
		return domain.AIExplanation{}, err
	}
	explanation.Cached = true
	return explanation, nil
}

func (s *Store) SaveAIExplanation(ctx context.Context, explanation domain.AIExplanation) error {
	_, err := s.db.ExecContext(ctx, `INSERT INTO rq_ai_explanations
(question_id, provider, model, prompt_version, content, generated_at)
VALUES (?, ?, ?, ?, ?, ?)
ON DUPLICATE KEY UPDATE content=VALUES(content), generated_at=VALUES(generated_at), updated_at=CURRENT_TIMESTAMP`,
		explanation.QuestionID, explanation.Provider, explanation.Model,
		explanation.PromptVersion, explanation.Content, explanation.GeneratedAt,
	)
	return err
}
