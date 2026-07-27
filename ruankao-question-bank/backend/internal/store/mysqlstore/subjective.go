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

	"ruankao-question-bank/backend/internal/domain"
)

const subjectiveSelect = `SELECT id, paper_id, exam_year, season, subject, item_number, item_type,
title, topic, prompt, requirements, reference_answer, scoring_points, is_recall, verified,
status, source, source_page_start, source_page_end, raw_block FROM rq_subjective_items`

func encodeSubjectiveJSON(value any) ([]byte, error) {
	payload, err := json.Marshal(value)
	if err != nil {
		return nil, fmt.Errorf("encode subjective JSON: %w", err)
	}
	return payload, nil
}

func decodeSubjectiveJSON(payload []byte, target any) error {
	if err := json.Unmarshal(payload, target); err != nil {
		return fmt.Errorf("decode subjective JSON: %w", err)
	}
	return nil
}

func retractedSubjectiveItemIDs(existing []string, incoming []domain.SubjectiveItem) []string {
	incomingIDs := make(map[string]struct{}, len(incoming))
	for _, item := range incoming {
		incomingIDs[item.ID] = struct{}{}
	}
	ids := make([]string, 0)
	for _, id := range existing {
		if _, ok := incomingIDs[id]; !ok {
			ids = append(ids, id)
		}
	}
	sort.Strings(ids)
	return ids
}

func (s *Store) ListSubjectCatalog(ctx context.Context) ([]domain.SubjectCatalogEntry, error) {
	entries := []domain.SubjectCatalogEntry{
		{Subject: domain.SubjectKnowledge, Kind: "objective"},
		{Subject: domain.SubjectCase, Kind: "subjective"},
		{Subject: domain.SubjectEssay, Kind: "subjective"},
	}
	rows, err := s.db.QueryContext(ctx, `SELECT exam_year, COUNT(*) FROM rq_questions WHERE subject=? GROUP BY exam_year ORDER BY exam_year DESC`, domain.SubjectKnowledge)
	if err != nil {
		return nil, err
	}
	for rows.Next() {
		var year, count int
		if err := rows.Scan(&year, &count); err != nil {
			rows.Close()
			return nil, err
		}
		entries[0].Years = append(entries[0].Years, year)
		entries[0].PublishedCount += count
	}
	if err := rows.Close(); err != nil {
		return nil, err
	}
	if err := s.db.QueryRowContext(ctx, `SELECT COUNT(*) FROM rq_question_drafts WHERE subject=?`, domain.SubjectKnowledge).Scan(&entries[0].DraftCount); err != nil {
		return nil, err
	}
	for index, subject := range []string{domain.SubjectCase, domain.SubjectEssay} {
		entry := &entries[index+1]
		rows, err := s.db.QueryContext(ctx, `SELECT DISTINCT exam_year FROM rq_papers WHERE subject=? ORDER BY exam_year DESC`, subject)
		if err != nil {
			return nil, err
		}
		for rows.Next() {
			var year int
			if err := rows.Scan(&year); err != nil {
				rows.Close()
				return nil, err
			}
			entry.Years = append(entry.Years, year)
		}
		if err := rows.Close(); err != nil {
			return nil, err
		}
		if err := s.db.QueryRowContext(ctx, `SELECT
COALESCE(SUM(status=?), 0), COALESCE(SUM(status<>?), 0)
FROM rq_subjective_items WHERE subject=?`, domain.StatusPublished, domain.StatusPublished, subject).
			Scan(&entry.PublishedCount, &entry.DraftCount); err != nil {
			return nil, err
		}
	}
	return entries, nil
}

func (s *Store) ListSubjectiveItems(ctx context.Context, filter domain.SubjectiveFilter) ([]domain.PublicSubjectiveItem, error) {
	query := subjectiveSelect + ` WHERE status=?`
	args := []any{domain.StatusPublished}
	if filter.Subject != "" {
		query += ` AND subject=?`
		args = append(args, filter.Subject)
	}
	if filter.Year > 0 {
		query += ` AND exam_year=?`
		args = append(args, filter.Year)
	}
	if search := strings.TrimSpace(filter.Search); search != "" {
		query += ` AND (title LIKE ? OR topic LIKE ? OR prompt LIKE ?)`
		like := "%" + search + "%"
		args = append(args, like, like, like)
	}
	query += ` ORDER BY exam_year DESC, season DESC, paper_id, id`
	rows, err := s.db.QueryContext(ctx, query, args...)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	items := make([]domain.PublicSubjectiveItem, 0)
	for rows.Next() {
		item, err := scanSubjectiveItem(rows)
		if err != nil {
			return nil, err
		}
		items = append(items, item.Public())
	}
	return items, rows.Err()
}

func (s *Store) GetSubjectiveItem(ctx context.Context, id string) (domain.SubjectiveItem, error) {
	item, err := scanSubjectiveItem(s.db.QueryRowContext(ctx, subjectiveSelect+` WHERE id=? AND status=?`, id, domain.StatusPublished))
	if errors.Is(err, sql.ErrNoRows) {
		return domain.SubjectiveItem{}, domain.ErrNotFound
	}
	return item, err
}

func scanSubjectiveItem(row scanner) (domain.SubjectiveItem, error) {
	var item domain.SubjectiveItem
	var requirements, reference, scoring []byte
	err := row.Scan(&item.ID, &item.PaperID, &item.Year, &item.Season, &item.Subject,
		&item.ItemNumber, &item.ItemType, &item.Title, &item.Topic, &item.Prompt,
		&requirements, &reference, &scoring, &item.IsRecall, &item.Verified, &item.Status,
		&item.Source, &item.SourcePageStart, &item.SourcePageEnd, &item.RawBlock)
	if err != nil {
		return domain.SubjectiveItem{}, err
	}
	if err := decodeSubjectiveJSON(requirements, &item.Requirements); err != nil {
		return domain.SubjectiveItem{}, err
	}
	if err := decodeSubjectiveJSON(reference, &item.ReferenceAnswer); err != nil {
		return domain.SubjectiveItem{}, err
	}
	if err := decodeSubjectiveJSON(scoring, &item.ScoringPoints); err != nil {
		return domain.SubjectiveItem{}, err
	}
	return item, nil
}

func (s *Store) SaveSubjectiveDraft(ctx context.Context, userID int64, input domain.SubjectiveDraftInput) (domain.SubjectiveDraft, error) {
	item, err := s.GetSubjectiveItem(ctx, input.ItemID)
	if err != nil {
		return domain.SubjectiveDraft{}, err
	}
	if input.ElapsedSeconds < 0 || domain.ValidateDraftAnswer(item, input.Answer) != nil {
		return domain.SubjectiveDraft{}, domain.ErrInvalidAnswer
	}
	payload, err := encodeSubjectiveJSON(input.Answer)
	if err != nil {
		return domain.SubjectiveDraft{}, err
	}
	if _, err := s.db.ExecContext(ctx, `INSERT INTO rq_subjective_working_drafts (user_id, item_id, answer, elapsed_seconds)
VALUES (?, ?, ?, ?) ON DUPLICATE KEY UPDATE answer=VALUES(answer), elapsed_seconds=VALUES(elapsed_seconds), updated_at=CURRENT_TIMESTAMP`,
		userID, input.ItemID, payload, input.ElapsedSeconds); err != nil {
		return domain.SubjectiveDraft{}, err
	}
	return s.GetSubjectiveDraft(ctx, userID, input.ItemID)
}

func (s *Store) GetSubjectiveDraft(ctx context.Context, userID int64, itemID string) (domain.SubjectiveDraft, error) {
	var draft domain.SubjectiveDraft
	var payload []byte
	err := s.db.QueryRowContext(ctx, `SELECT user_id, item_id, answer, elapsed_seconds, updated_at
FROM rq_subjective_working_drafts WHERE user_id=? AND item_id=?`, userID, itemID).
		Scan(&draft.UserID, &draft.ItemID, &payload, &draft.ElapsedSeconds, &draft.UpdatedAt)
	if errors.Is(err, sql.ErrNoRows) {
		return domain.SubjectiveDraft{}, domain.ErrNotFound
	}
	if err != nil {
		return domain.SubjectiveDraft{}, err
	}
	if err := decodeSubjectiveJSON(payload, &draft.Answer); err != nil {
		return domain.SubjectiveDraft{}, err
	}
	return draft, nil
}

func (s *Store) SubmitSubjectiveAttempt(ctx context.Context, userID int64, input domain.SubjectiveAttemptInput) (domain.SubjectiveAttempt, error) {
	item, err := s.GetSubjectiveItem(ctx, input.ItemID)
	if err != nil {
		return domain.SubjectiveAttempt{}, err
	}
	if input.ElapsedSeconds < 0 || !domain.ValidRating(input.Rating, false) || domain.ValidateSubmittedAnswer(item, input.Answer) != nil {
		return domain.SubjectiveAttempt{}, domain.ErrInvalidAnswer
	}
	payload, err := encodeSubjectiveJSON(input.Answer)
	if err != nil {
		return domain.SubjectiveAttempt{}, err
	}
	tx, err := s.db.BeginTx(ctx, nil)
	if err != nil {
		return domain.SubjectiveAttempt{}, err
	}
	defer tx.Rollback()
	result, err := tx.ExecContext(ctx, `INSERT INTO rq_subjective_attempts (user_id, item_id, answer, elapsed_seconds, rating)
VALUES (?, ?, ?, ?, NULLIF(?, ''))`, userID, input.ItemID, payload, input.ElapsedSeconds, input.Rating)
	if err != nil {
		return domain.SubjectiveAttempt{}, err
	}
	id, err := result.LastInsertId()
	if err != nil {
		return domain.SubjectiveAttempt{}, err
	}
	if _, err := tx.ExecContext(ctx, `DELETE FROM rq_subjective_working_drafts WHERE user_id=? AND item_id=?`, userID, input.ItemID); err != nil {
		return domain.SubjectiveAttempt{}, err
	}
	if err := tx.Commit(); err != nil {
		return domain.SubjectiveAttempt{}, err
	}
	return domain.SubjectiveAttempt{
		ID: id, UserID: userID, ItemID: item.ID, Answer: input.Answer, ReferenceAnswer: item.ReferenceAnswer,
		ScoringPoints: item.ScoringPoints, ElapsedSeconds: input.ElapsedSeconds,
		Rating: input.Rating, SubmittedAt: time.Now(),
	}, nil
}

func (s *Store) ListSubjectiveAttempts(ctx context.Context, userID int64, itemID string) ([]domain.SubjectiveAttempt, error) {
	item, err := s.GetSubjectiveItem(ctx, itemID)
	if err != nil {
		return nil, err
	}
	rows, err := s.db.QueryContext(ctx, `SELECT id, user_id, item_id, answer, elapsed_seconds, COALESCE(rating, ''), submitted_at
FROM rq_subjective_attempts WHERE user_id=? AND item_id=? ORDER BY submitted_at DESC, id DESC`, userID, itemID)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	attempts := make([]domain.SubjectiveAttempt, 0)
	for rows.Next() {
		var attempt domain.SubjectiveAttempt
		var payload []byte
		if err := rows.Scan(&attempt.ID, &attempt.UserID, &attempt.ItemID, &payload, &attempt.ElapsedSeconds, &attempt.Rating, &attempt.SubmittedAt); err != nil {
			return nil, err
		}
		if err := decodeSubjectiveJSON(payload, &attempt.Answer); err != nil {
			return nil, err
		}
		attempt.ReferenceAnswer = item.ReferenceAnswer
		attempt.ScoringPoints = item.ScoringPoints
		attempts = append(attempts, attempt)
	}
	return attempts, rows.Err()
}

func (s *Store) UpdateSubjectiveAttemptRating(ctx context.Context, userID, id int64, rating string) error {
	if !domain.ValidRating(rating, true) {
		return fmt.Errorf("invalid rating")
	}
	result, err := s.db.ExecContext(ctx, `UPDATE rq_subjective_attempts SET rating=? WHERE id=? AND user_id=?`, rating, id, userID)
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

func (s *Store) ImportSubjectiveCorpus(ctx context.Context, papers []domain.Paper, items []domain.SubjectiveItem) error {
	tx, err := s.db.BeginTx(ctx, nil)
	if err != nil {
		return err
	}
	defer tx.Rollback()
	for _, paper := range papers {
		if _, err := tx.ExecContext(ctx, `INSERT INTO rq_papers
(id, source_id, exam_year, season, subject, title, instructions, is_recall, verified, status)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
ON DUPLICATE KEY UPDATE source_id=VALUES(source_id), exam_year=VALUES(exam_year), season=VALUES(season),
subject=VALUES(subject), title=VALUES(title), instructions=VALUES(instructions), is_recall=VALUES(is_recall),
verified=VALUES(verified), status=VALUES(status)`, paper.ID, paper.SourceID, paper.Year, paper.Season,
			paper.Subject, paper.Title, paper.Instructions, paper.IsRecall, paper.Verified, paper.Status); err != nil {
			return fmt.Errorf("upsert paper %s: %w", paper.ID, err)
		}
	}
	itemsByPaper := make(map[string][]domain.SubjectiveItem)
	for _, item := range items {
		itemsByPaper[item.PaperID] = append(itemsByPaper[item.PaperID], item)
	}
	for _, paper := range papers {
		rows, err := tx.QueryContext(ctx, `SELECT id FROM rq_subjective_items WHERE paper_id=?`, paper.ID)
		if err != nil {
			return err
		}
		existing := make([]string, 0)
		for rows.Next() {
			var id string
			if err := rows.Scan(&id); err != nil {
				rows.Close()
				return err
			}
			existing = append(existing, id)
		}
		if err := rows.Close(); err != nil {
			return err
		}
		for _, id := range retractedSubjectiveItemIDs(existing, itemsByPaper[paper.ID]) {
			if _, err := tx.ExecContext(ctx, `UPDATE rq_subjective_items SET status=?, verified=FALSE WHERE id=?`, domain.StatusDraft, id); err != nil {
				return err
			}
		}
	}
	for _, item := range items {
		requirements, err := encodeSubjectiveJSON(item.Requirements)
		if err != nil {
			return err
		}
		reference, err := encodeSubjectiveJSON(item.ReferenceAnswer)
		if err != nil {
			return err
		}
		scoring, err := encodeSubjectiveJSON(item.ScoringPoints)
		if err != nil {
			return err
		}
		if _, err := tx.ExecContext(ctx, `INSERT INTO rq_subjective_items
(id, paper_id, exam_year, season, subject, item_number, item_type, title, topic, prompt, requirements,
reference_answer, scoring_points, is_recall, verified, status, source, source_page_start, source_page_end, raw_block)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
ON DUPLICATE KEY UPDATE paper_id=VALUES(paper_id), exam_year=VALUES(exam_year), season=VALUES(season),
subject=VALUES(subject), item_number=VALUES(item_number), item_type=VALUES(item_type), title=VALUES(title),
topic=VALUES(topic), prompt=VALUES(prompt), requirements=VALUES(requirements), reference_answer=VALUES(reference_answer),
scoring_points=VALUES(scoring_points), is_recall=VALUES(is_recall), verified=VALUES(verified), status=VALUES(status),
source=VALUES(source), source_page_start=VALUES(source_page_start), source_page_end=VALUES(source_page_end), raw_block=VALUES(raw_block)`,
			item.ID, item.PaperID, item.Year, item.Season, item.Subject, item.ItemNumber, item.ItemType,
			item.Title, item.Topic, item.Prompt, requirements, reference, scoring, item.IsRecall,
			item.Verified, item.Status, item.Source, item.SourcePageStart, item.SourcePageEnd, item.RawBlock); err != nil {
			return fmt.Errorf("upsert subjective item %s: %w", item.ID, err)
		}
	}
	return tx.Commit()
}
