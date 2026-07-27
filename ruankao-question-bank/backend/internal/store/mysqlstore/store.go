package mysqlstore

import (
	"context"
	"database/sql"
	"encoding/json"
	"errors"
	"fmt"
	"sort"
	"strings"
	"time"

	_ "github.com/go-sql-driver/mysql"
	"ruankao-question-bank/backend/internal/domain"
)

type Store struct{ db *sql.DB }

func Open(dsn string) (*Store, error) {
	db, err := sql.Open("mysql", dsn)
	if err != nil {
		return nil, err
	}
	db.SetMaxOpenConns(12)
	db.SetMaxIdleConns(4)
	db.SetConnMaxLifetime(5 * time.Minute)
	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()
	if err := db.PingContext(ctx); err != nil {
		db.Close()
		return nil, fmt.Errorf("ping mysql: %w", err)
	}
	return &Store{db: db}, nil
}

func (s *Store) Close() error { return s.db.Close() }

func (s *Store) ListQuestions(ctx context.Context, filter domain.QuestionFilter) ([]domain.Question, error) {
	query := `SELECT q.id, q.exam_year, q.season, q.subject, q.question_number, q.topic,
q.is_recall, q.verified, q.status, q.stem, q.answer, q.analysis, q.knowledge_zh, q.knowledge_en, q.source,
q.source_id, q.source_page, q.raw_block, EXISTS(
    SELECT 1 FROM rq_favorites f WHERE f.user_id=? AND f.question_id=q.id
)
FROM rq_questions q WHERE 1=1`
	args := make([]any, 0, 7)
	args = append(args, filter.UserID)
	if filter.Year > 0 {
		query += " AND q.exam_year=?"
		args = append(args, filter.Year)
	}
	if filter.Subject != "" {
		query += " AND q.subject=?"
		args = append(args, filter.Subject)
	}
	if filter.RecallOnly {
		query += " AND q.is_recall=1"
	}
	if filter.FavoriteOnly {
		query += " AND EXISTS(SELECT 1 FROM rq_favorites f WHERE f.user_id=? AND f.question_id=q.id)"
		args = append(args, filter.UserID)
	}
	if filter.Search != "" {
		like := "%" + filter.Search + "%"
		query += " AND (q.stem LIKE ? OR q.topic LIKE ? OR q.analysis LIKE ? OR q.knowledge_zh LIKE ? OR q.knowledge_en LIKE ?)"
		args = append(args, like, like, like, like, like)
	}
	query += " ORDER BY q.exam_year DESC, q.season DESC, q.id"

	rows, err := s.db.QueryContext(ctx, query, args...)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	questions := make([]domain.Question, 0)
	for rows.Next() {
		question, err := scanQuestion(rows)
		if err != nil {
			return nil, err
		}
		questions = append(questions, question)
	}
	if err := rows.Err(); err != nil {
		return nil, err
	}
	if err := s.loadOptions(ctx, questions); err != nil {
		return nil, err
	}
	return questions, nil
}

func (s *Store) GetQuestion(ctx context.Context, id string) (domain.Question, error) {
	row := s.db.QueryRowContext(ctx, `SELECT q.id, q.exam_year, q.season, q.subject, q.question_number, q.topic,
q.is_recall, q.verified, q.status, q.stem, q.answer, q.analysis, q.knowledge_zh, q.knowledge_en, q.source,
q.source_id, q.source_page, q.raw_block, FALSE
FROM rq_questions q WHERE q.id=?`, id)
	question, err := scanQuestion(row)
	if errors.Is(err, sql.ErrNoRows) {
		return domain.Question{}, domain.ErrNotFound
	}
	if err != nil {
		return domain.Question{}, err
	}
	questions := []domain.Question{question}
	if err := s.loadOptions(ctx, questions); err != nil {
		return domain.Question{}, err
	}
	return questions[0], nil
}

func (s *Store) loadOptions(ctx context.Context, questions []domain.Question) error {
	if len(questions) == 0 {
		return nil
	}
	placeholders := make([]string, len(questions))
	args := make([]any, len(questions))
	index := make(map[string]int, len(questions))
	for i := range questions {
		placeholders[i] = "?"
		args[i] = questions[i].ID
		index[questions[i].ID] = i
		questions[i].Options = make(map[string]string)
	}
	rows, err := s.db.QueryContext(ctx, `SELECT question_id, option_key, content FROM rq_question_options
WHERE question_id IN (`+strings.Join(placeholders, ",")+`) ORDER BY display_order`, args...)
	if err != nil {
		return err
	}
	defer rows.Close()
	for rows.Next() {
		var id, key, content string
		if err := rows.Scan(&id, &key, &content); err != nil {
			return err
		}
		questions[index[id]].Options[key] = content
	}
	return rows.Err()
}

func (s *Store) SaveAttempt(ctx context.Context, userID int64, input domain.AttemptInput) (domain.AttemptResult, error) {
	question, err := s.GetQuestion(ctx, input.QuestionID)
	if err != nil {
		return domain.AttemptResult{}, err
	}
	if _, ok := question.Options[input.Selected]; !ok {
		return domain.AttemptResult{}, fmt.Errorf("invalid selected option")
	}
	if input.Rating != "" && input.Rating != "again" && input.Rating != "hard" && input.Rating != "good" && input.Rating != "easy" {
		return domain.AttemptResult{}, fmt.Errorf("invalid rating")
	}
	answeredAt := time.Now()
	insertSQL := `INSERT INTO rq_attempts
(user_id, question_id, selected_answer, is_correct, rating, answered_at) VALUES (?, ?, ?, ?, NULLIF(?, ''), ?)`
	insertArgs := []any{userID, question.ID, input.Selected, input.Selected == question.Answer, input.Rating, answeredAt}
	var dbResult sql.Result
	if input.SessionID > 0 {
		tx, err := s.db.BeginTx(ctx, nil)
		if err != nil {
			return domain.AttemptResult{}, err
		}
		defer tx.Rollback()
		var existingAttempt sql.NullInt64
		err = tx.QueryRowContext(ctx, `SELECT items.attempt_id
FROM rq_practice_session_items items
JOIN rq_practice_sessions sessions ON sessions.id=items.session_id
WHERE sessions.id=? AND sessions.user_id=? AND sessions.status='active' AND items.question_id=?
FOR UPDATE`, input.SessionID, userID, question.ID).Scan(&existingAttempt)
		if errors.Is(err, sql.ErrNoRows) {
			return domain.AttemptResult{}, domain.ErrNotFound
		}
		if err != nil {
			return domain.AttemptResult{}, err
		}
		if existingAttempt.Valid {
			_ = tx.Rollback()
			session, err := s.getPracticeSession(ctx, userID, input.SessionID)
			if err != nil {
				return domain.AttemptResult{}, err
			}
			for _, item := range session.Items {
				if item.Question.ID == question.ID && item.SessionAttempt != nil {
					return *item.SessionAttempt, nil
				}
			}
			return domain.AttemptResult{}, domain.ErrNotFound
		}
		dbResult, err = tx.ExecContext(ctx, insertSQL, insertArgs...)
		if err != nil {
			return domain.AttemptResult{}, err
		}
		attemptID, err := dbResult.LastInsertId()
		if err != nil {
			return domain.AttemptResult{}, err
		}
		if _, err := tx.ExecContext(ctx, `UPDATE rq_practice_session_items SET attempt_id=?
WHERE session_id=? AND question_id=?`, attemptID, input.SessionID, question.ID); err != nil {
			return domain.AttemptResult{}, err
		}
		if err := tx.Commit(); err != nil {
			return domain.AttemptResult{}, err
		}
	} else {
		dbResult, err = s.db.ExecContext(ctx, insertSQL, insertArgs...)
		if err != nil {
			return domain.AttemptResult{}, err
		}
	}
	attemptID, err := dbResult.LastInsertId()
	if err != nil {
		return domain.AttemptResult{}, err
	}
	return domain.AttemptResult{
		ID: attemptID, UserID: userID, QuestionID: question.ID, Selected: input.Selected, Correct: input.Selected == question.Answer,
		Answer: question.Answer, Analysis: question.Analysis, KnowledgeZh: question.KnowledgeZh,
		KnowledgeEn: question.KnowledgeEn, Source: question.Source,
		Rating: input.Rating, AnsweredAt: answeredAt,
	}, nil
}

func (s *Store) UpdateAttemptRating(ctx context.Context, userID, id int64, rating string) error {
	if rating != "again" && rating != "hard" && rating != "good" && rating != "easy" {
		return fmt.Errorf("invalid rating")
	}
	result, err := s.db.ExecContext(ctx, "UPDATE rq_attempts SET rating=? WHERE id=? AND user_id=?", rating, id, userID)
	if err != nil {
		return err
	}
	count, err := result.RowsAffected()
	if err != nil {
		return err
	}
	if count == 0 {
		return domain.ErrNotFound
	}
	return nil
}

func (s *Store) SetFavorite(ctx context.Context, userID int64, id string, favorite bool) error {
	if favorite {
		result, err := s.db.ExecContext(ctx, `INSERT INTO rq_favorites (user_id, question_id) VALUES (?, ?)
ON DUPLICATE KEY UPDATE created_at=created_at`, userID, id)
		if err != nil {
			return err
		}
		if count, _ := result.RowsAffected(); count == 0 {
			if _, err := s.GetQuestion(ctx, id); err != nil {
				return err
			}
		}
		return nil
	}
	_, err := s.db.ExecContext(ctx, "DELETE FROM rq_favorites WHERE user_id=? AND question_id=?", userID, id)
	return err
}

func (s *Store) GetStats(ctx context.Context, userID int64) (domain.Stats, error) {
	var stats domain.Stats
	err := s.db.QueryRowContext(ctx, `SELECT COUNT(*), COALESCE(SUM(is_correct), 0) FROM rq_attempts WHERE user_id=?`, userID).
		Scan(&stats.Answered, &stats.Correct)
	if err != nil {
		return stats, err
	}
	if err := s.db.QueryRowContext(ctx, `SELECT COUNT(*) FROM rq_favorites WHERE user_id=?`, userID).Scan(&stats.Favorites); err != nil {
		return stats, err
	}
	if stats.Answered > 0 {
		stats.Accuracy = float64(stats.Correct) / float64(stats.Answered)
	}
	return stats, nil
}

func (s *Store) ListVersions(ctx context.Context) ([]domain.AppVersion, error) {
	rows, err := s.db.QueryContext(ctx, `SELECT version, title, description, changes, released_at
FROM rq_app_versions ORDER BY released_at DESC, id DESC`)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	versions := make([]domain.AppVersion, 0)
	for rows.Next() {
		var version domain.AppVersion
		var changes []byte
		if err := rows.Scan(&version.Version, &version.Title, &version.Description, &changes, &version.ReleasedAt); err != nil {
			return nil, err
		}
		if err := json.Unmarshal(changes, &version.Changes); err != nil {
			return nil, err
		}
		versions = append(versions, version)
	}
	return versions, rows.Err()
}

func (s *Store) ImportQuestions(ctx context.Context, questions []domain.Question) error {
	return s.ImportCorpus(ctx, nil, nil, questions)
}

func (s *Store) ImportCorpus(ctx context.Context, sources []domain.Source, drafts, questions []domain.Question) error {
	tx, err := s.db.BeginTx(ctx, nil)
	if err != nil {
		return err
	}
	defer tx.Rollback()
	if err := importSources(ctx, tx, sources); err != nil {
		return err
	}
	if err := importDrafts(ctx, tx, drafts); err != nil {
		return err
	}
	if err := removeRetractedQuestions(ctx, tx, drafts, questions); err != nil {
		return err
	}
	if err := importQuestions(ctx, tx, questions); err != nil {
		return err
	}
	return tx.Commit()
}

func retractedQuestionIDs(drafts, questions []domain.Question) []string {
	readyIDs := make(map[string]struct{}, len(questions))
	for _, question := range questions {
		readyIDs[question.ID] = struct{}{}
	}
	ids := make([]string, 0)
	for _, draft := range drafts {
		if _, ready := readyIDs[draft.ID]; !ready {
			ids = append(ids, draft.ID)
		}
	}
	sort.Strings(ids)
	return ids
}

func removeRetractedQuestions(ctx context.Context, tx *sql.Tx, drafts, questions []domain.Question) error {
	for _, id := range retractedQuestionIDs(drafts, questions) {
		if _, err := tx.ExecContext(ctx, "DELETE FROM rq_questions WHERE id=?", id); err != nil {
			return fmt.Errorf("retract question %s: %w", id, err)
		}
	}
	return nil
}

func importSources(ctx context.Context, tx *sql.Tx, sources []domain.Source) error {
	const query = `INSERT INTO rq_sources
(id, exam_year, season, subject, is_recall, is_authentic_exam, source_label, verification_note,
canonical, relative_path, absolute_path, file_name, page_count, size_bytes, paragraph_count,
source_repository, source_revision, source_license)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
ON DUPLICATE KEY UPDATE exam_year=VALUES(exam_year), season=VALUES(season), subject=VALUES(subject),
is_recall=VALUES(is_recall), is_authentic_exam=VALUES(is_authentic_exam), source_label=VALUES(source_label),
verification_note=VALUES(verification_note), canonical=VALUES(canonical), relative_path=VALUES(relative_path),
absolute_path=VALUES(absolute_path), file_name=VALUES(file_name), page_count=VALUES(page_count),
size_bytes=VALUES(size_bytes), paragraph_count=VALUES(paragraph_count),
source_repository=VALUES(source_repository), source_revision=VALUES(source_revision),
source_license=VALUES(source_license)`
	for _, source := range sources {
		if _, err := tx.ExecContext(ctx, query, source.ID, source.Year, source.Season, source.Subject,
			source.IsRecall, source.IsAuthenticExam, source.SourceLabel, source.VerificationNote,
			source.Canonical, source.RelativePath, source.AbsolutePath, source.FileName,
			source.PageCount, source.SizeBytes, source.ParagraphCount, source.Repository,
			source.Revision, source.License); err != nil {
			return fmt.Errorf("upsert source %s: %w", source.ID, err)
		}
	}
	return nil
}

func importDrafts(ctx context.Context, tx *sql.Tx, drafts []domain.Question) error {
	const query = `INSERT INTO rq_question_drafts
(id, source_id, exam_year, season, subject, question_number, topic, is_recall, verified,
primary_category, categories, category_en, question_type, question_type_en, classification,
topic_heuristic, status, stem, options, question_media, option_media, analysis_media, answer, analysis, source,
source_page, raw_block, source_repository, source_revision, source_path, source_paragraph_start,
source_paragraph_end, corrections, transcription, source_license, duplicate_of)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
ON DUPLICATE KEY UPDATE source_id=VALUES(source_id), exam_year=VALUES(exam_year), season=VALUES(season),
subject=VALUES(subject), question_number=VALUES(question_number), topic=VALUES(topic), is_recall=VALUES(is_recall),
verified=VALUES(verified), status=VALUES(status), stem=VALUES(stem), options=VALUES(options), answer=VALUES(answer),
analysis=VALUES(analysis), source=VALUES(source), source_page=VALUES(source_page), raw_block=VALUES(raw_block),
primary_category=VALUES(primary_category), categories=VALUES(categories), category_en=VALUES(category_en),
question_type=VALUES(question_type), question_type_en=VALUES(question_type_en),
classification=VALUES(classification), topic_heuristic=VALUES(topic_heuristic),
question_media=VALUES(question_media), option_media=VALUES(option_media), analysis_media=VALUES(analysis_media),
source_repository=VALUES(source_repository), source_revision=VALUES(source_revision), source_path=VALUES(source_path),
source_paragraph_start=VALUES(source_paragraph_start), source_paragraph_end=VALUES(source_paragraph_end),
corrections=VALUES(corrections), transcription=VALUES(transcription), source_license=VALUES(source_license),
duplicate_of=VALUES(duplicate_of)`
	for _, draft := range drafts {
		options, err := json.Marshal(draft.Options)
		if err != nil {
			return fmt.Errorf("encode draft options %s: %w", draft.ID, err)
		}
		categories, err := json.Marshal(draft.Categories)
		if err != nil {
			return fmt.Errorf("encode draft categories %s: %w", draft.ID, err)
		}
		classification, err := json.Marshal(draft.Classification)
		if err != nil {
			return fmt.Errorf("encode draft classification %s: %w", draft.ID, err)
		}
		questionMedia, err := json.Marshal(draft.QuestionMedia)
		if err != nil {
			return fmt.Errorf("encode draft question media %s: %w", draft.ID, err)
		}
		optionMedia, err := json.Marshal(draft.OptionMedia)
		if err != nil {
			return fmt.Errorf("encode draft option media %s: %w", draft.ID, err)
		}
		analysisMedia, err := json.Marshal(draft.AnalysisMedia)
		if err != nil {
			return fmt.Errorf("encode draft analysis media %s: %w", draft.ID, err)
		}
		corrections, err := json.Marshal(draft.Corrections)
		if err != nil {
			return fmt.Errorf("encode draft corrections %s: %w", draft.ID, err)
		}
		if _, err := tx.ExecContext(ctx, query, draft.ID, draft.SourceID, draft.Year, draft.Season,
			draft.Subject, draft.Number, draft.Topic, draft.IsRecall, draft.Verified,
			draft.PrimaryCategory, categories, draft.CategoryEn, draft.QuestionType, draft.QuestionTypeEn,
			classification, draft.TopicHeuristic, draft.Status,
			draft.Stem, options, questionMedia, optionMedia, analysisMedia, draft.Answer, draft.Analysis,
			draft.Source, draft.SourcePage, draft.RawBlock, draft.SourceRepository, draft.SourceRevision,
			draft.SourcePath, draft.SourceParagraphStart, draft.SourceParagraphEnd, corrections,
			draft.Transcription, draft.License, draft.DuplicateOf); err != nil {
			return fmt.Errorf("upsert draft %s: %w", draft.ID, err)
		}
	}
	return nil
}

func importQuestions(ctx context.Context, tx *sql.Tx, questions []domain.Question) error {
	questionSQL := `INSERT INTO rq_questions
(id, exam_year, season, subject, question_number, topic, is_recall, verified, status, stem, answer, analysis, knowledge_zh, knowledge_en, source, source_id, source_page, raw_block)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
ON DUPLICATE KEY UPDATE exam_year=VALUES(exam_year), season=VALUES(season), subject=VALUES(subject),
question_number=VALUES(question_number), topic=VALUES(topic), is_recall=VALUES(is_recall), verified=VALUES(verified),
status=VALUES(status), stem=VALUES(stem), answer=VALUES(answer), analysis=VALUES(analysis),
knowledge_zh=VALUES(knowledge_zh), knowledge_en=VALUES(knowledge_en), source=VALUES(source),
source_id=VALUES(source_id), source_page=VALUES(source_page), raw_block=VALUES(raw_block)`
	for _, question := range questions {
		if _, err := tx.ExecContext(ctx, questionSQL, question.ID, question.Year, question.Season, question.Subject,
			question.Number, question.Topic, question.IsRecall, question.Verified, question.Status, question.Stem,
			question.Answer, question.Analysis, question.KnowledgeZh, question.KnowledgeEn, question.Source,
			question.SourceID, question.SourcePage, question.RawBlock); err != nil {
			return fmt.Errorf("upsert question %s: %w", question.ID, err)
		}
		if _, err := tx.ExecContext(ctx, "DELETE FROM rq_question_drafts WHERE id=?", question.ID); err != nil {
			return fmt.Errorf("remove promoted draft %s: %w", question.ID, err)
		}
		if _, err := tx.ExecContext(ctx, "DELETE FROM rq_question_options WHERE question_id=?", question.ID); err != nil {
			return err
		}
		keys := make([]string, 0, len(question.Options))
		for key := range question.Options {
			keys = append(keys, key)
		}
		sort.Strings(keys)
		for order, key := range keys {
			if _, err := tx.ExecContext(ctx, `INSERT INTO rq_question_options
(question_id, option_key, content, display_order) VALUES (?, ?, ?, ?)`, question.ID, key, question.Options[key], order); err != nil {
				return err
			}
		}
	}
	return nil
}

type scanner interface{ Scan(...any) error }

func scanQuestion(row scanner) (domain.Question, error) {
	var question domain.Question
	err := row.Scan(&question.ID, &question.Year, &question.Season, &question.Subject, &question.Number,
		&question.Topic, &question.IsRecall, &question.Verified, &question.Status, &question.Stem,
		&question.Answer, &question.Analysis, &question.KnowledgeZh, &question.KnowledgeEn,
		&question.Source, &question.SourceID, &question.SourcePage,
		&question.RawBlock, &question.Favorite)
	return question, err
}
