package mysqlstore

import (
	"context"
	"crypto/rand"
	"database/sql"
	"errors"
	"fmt"
	"math/big"
	"sort"
	"strings"
	"time"

	"ruankao-question-bank/backend/internal/domain"
)

type practiceItemRef struct {
	position   int
	questionID string
	attemptID  sql.NullInt64
}

func (s *Store) GetPracticeMeta(ctx context.Context, userID int64) (domain.PracticeMeta, error) {
	questions, err := s.ListQuestions(ctx, domain.QuestionFilter{Subject: domain.SubjectKnowledge, UserID: userID})
	if err != nil {
		return domain.PracticeMeta{}, err
	}
	yearSet := make(map[int]bool)
	topicCounts := make(map[string]int)
	for _, question := range questions {
		yearSet[question.Year] = true
		if question.Topic != "" {
			topicCounts[question.Topic]++
		}
	}
	meta := domain.PracticeMeta{
		Profiles: []string{
			domain.PracticeProfileBalanced,
			domain.PracticeProfileUnseen,
			domain.PracticeProfileReview,
			domain.PracticeProfileRandom,
		},
		Count: domain.PracticeQuestionCount,
	}
	for year := range yearSet {
		meta.Years = append(meta.Years, year)
	}
	sort.Sort(sort.Reverse(sort.IntSlice(meta.Years)))
	for topic, count := range topicCounts {
		meta.Topics = append(meta.Topics, domain.PracticeTopic{Name: topic, Count: count})
	}
	sort.Slice(meta.Topics, func(i, j int) bool {
		if meta.Topics[i].Count == meta.Topics[j].Count {
			return meta.Topics[i].Name < meta.Topics[j].Name
		}
		return meta.Topics[i].Count > meta.Topics[j].Count
	})
	return meta, nil
}

func (s *Store) GetActivePracticeSession(ctx context.Context, userID int64) (domain.PracticeSession, error) {
	var id int64
	err := s.db.QueryRowContext(ctx, `SELECT id FROM rq_practice_sessions
WHERE user_id=? AND status='active' ORDER BY updated_at DESC, id DESC LIMIT 1`, userID).Scan(&id)
	if errors.Is(err, sql.ErrNoRows) {
		return domain.PracticeSession{}, domain.ErrNotFound
	}
	if err != nil {
		return domain.PracticeSession{}, err
	}
	return s.getPracticeSession(ctx, userID, id)
}

func (s *Store) CreatePracticeSession(ctx context.Context, userID int64, input domain.PracticeCriteria) (domain.PracticeSession, error) {
	criteria, err := input.Normalize()
	if err != nil {
		return domain.PracticeSession{}, err
	}
	candidates, err := s.loadPracticeCandidates(ctx, userID)
	if err != nil {
		return domain.PracticeSession{}, err
	}
	seedValue, err := rand.Int(rand.Reader, big.NewInt(1<<52))
	if err != nil {
		return domain.PracticeSession{}, fmt.Errorf("generate practice seed: %w", err)
	}
	seed := seedValue.Int64()
	selection, err := domain.GeneratePracticeSelection(candidates, criteria, seed)
	if err != nil {
		return domain.PracticeSession{}, err
	}

	tx, err := s.db.BeginTx(ctx, nil)
	if err != nil {
		return domain.PracticeSession{}, err
	}
	defer tx.Rollback()
	if _, err := tx.ExecContext(ctx, `UPDATE rq_practice_sessions
SET status='replaced' WHERE user_id=? AND status='active'`, userID); err != nil {
		return domain.PracticeSession{}, err
	}
	result, err := tx.ExecContext(ctx, `INSERT INTO rq_practice_sessions
(user_id, mode, profile, exam_year, topic, recall_only, favorite_only, random_seed, question_count, fallback_count)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
		userID, criteria.Mode, criteria.Profile, criteria.Year, criteria.Topic,
		criteria.RecallOnly, criteria.FavoriteOnly, seed, len(selection.Candidates), selection.FallbackCount)
	if err != nil {
		return domain.PracticeSession{}, err
	}
	sessionID, err := result.LastInsertId()
	if err != nil {
		return domain.PracticeSession{}, err
	}
	for position, candidate := range selection.Candidates {
		if _, err := tx.ExecContext(ctx, `INSERT INTO rq_practice_session_items
(session_id, position, question_id) VALUES (?, ?, ?)`, sessionID, position, candidate.Question.ID); err != nil {
			return domain.PracticeSession{}, err
		}
	}
	if err := tx.Commit(); err != nil {
		return domain.PracticeSession{}, err
	}
	return s.getPracticeSession(ctx, userID, sessionID)
}

func (s *Store) UpdatePracticeSessionIndex(ctx context.Context, userID, sessionID int64, index int) error {
	if index < 0 || index >= domain.PracticeQuestionCount {
		return fmt.Errorf("invalid current index")
	}
	result, err := s.db.ExecContext(ctx, `UPDATE rq_practice_sessions SET current_index=?
WHERE id=? AND user_id=? AND status='active'`, index, sessionID, userID)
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

func (s *Store) getPracticeSession(ctx context.Context, userID, sessionID int64) (domain.PracticeSession, error) {
	var session domain.PracticeSession
	session.ID = sessionID
	err := s.db.QueryRowContext(ctx, `SELECT mode, profile, exam_year, topic, recall_only, favorite_only,
random_seed, question_count, fallback_count, current_index, created_at, updated_at
FROM rq_practice_sessions WHERE id=? AND user_id=? AND status='active'`, sessionID, userID).
		Scan(&session.Criteria.Mode, &session.Criteria.Profile, &session.Criteria.Year, &session.Criteria.Topic,
			&session.Criteria.RecallOnly, &session.Criteria.FavoriteOnly, &session.RandomSeed,
			&session.QuestionCount, &session.FallbackCount, &session.CurrentIndex,
			&session.CreatedAt, &session.UpdatedAt)
	if errors.Is(err, sql.ErrNoRows) {
		return domain.PracticeSession{}, domain.ErrNotFound
	}
	if err != nil {
		return domain.PracticeSession{}, err
	}

	rows, err := s.db.QueryContext(ctx, `SELECT position, question_id, attempt_id
FROM rq_practice_session_items WHERE session_id=? ORDER BY position`, sessionID)
	if err != nil {
		return domain.PracticeSession{}, err
	}
	refs := make([]practiceItemRef, 0, session.QuestionCount)
	for rows.Next() {
		var ref practiceItemRef
		if err := rows.Scan(&ref.position, &ref.questionID, &ref.attemptID); err != nil {
			rows.Close()
			return domain.PracticeSession{}, err
		}
		refs = append(refs, ref)
	}
	if err := rows.Close(); err != nil {
		return domain.PracticeSession{}, err
	}
	if err := rows.Err(); err != nil {
		return domain.PracticeSession{}, err
	}

	candidates, err := s.loadPracticeCandidates(ctx, userID)
	if err != nil {
		return domain.PracticeSession{}, err
	}
	candidateByID := make(map[string]domain.PracticeCandidate, len(candidates))
	for _, candidate := range candidates {
		candidateByID[candidate.Question.ID] = candidate
	}
	attempts, err := s.loadPracticeAttempts(ctx, userID, refs, candidateByID)
	if err != nil {
		return domain.PracticeSession{}, err
	}
	session.Items = make([]domain.PracticeSessionItem, 0, len(refs))
	for _, ref := range refs {
		candidate, ok := candidateByID[ref.questionID]
		if !ok {
			continue
		}
		item := domain.PracticeSessionItem{
			Position: ref.position, Question: candidate.Question.Public(),
			SeenBefore: candidate.AttemptCount > 0, AttemptCount: candidate.AttemptCount,
		}
		if ref.attemptID.Valid {
			if attempt, ok := attempts[ref.attemptID.Int64]; ok {
				attemptCopy := attempt
				item.SessionAttempt = &attemptCopy
			}
		}
		session.Items = append(session.Items, item)
	}
	if session.CurrentIndex >= len(session.Items) {
		session.CurrentIndex = max(0, len(session.Items)-1)
	}
	return session, nil
}

func (s *Store) loadPracticeCandidates(ctx context.Context, userID int64) ([]domain.PracticeCandidate, error) {
	questions, err := s.ListQuestions(ctx, domain.QuestionFilter{Subject: domain.SubjectKnowledge, UserID: userID})
	if err != nil {
		return nil, err
	}
	candidates := make([]domain.PracticeCandidate, len(questions))
	index := make(map[string]int, len(questions))
	for position, question := range questions {
		candidates[position].Question = question
		index[question.ID] = position
	}

	rows, err := s.db.QueryContext(ctx, `SELECT summary.question_id, summary.attempt_count, summary.wrong_count,
latest.is_correct, COALESCE(latest.rating, ''), latest.answered_at
FROM (
    SELECT question_id, COUNT(*) attempt_count, SUM(NOT is_correct) wrong_count, MAX(id) latest_id
    FROM rq_attempts WHERE user_id=? GROUP BY question_id
) summary
JOIN rq_attempts latest ON latest.id=summary.latest_id`, userID)
	if err != nil {
		return nil, err
	}
	for rows.Next() {
		var questionID string
		var attemptCount, wrongCount int
		var lastCorrect bool
		var lastRating string
		var lastAnsweredAt time.Time
		if err := rows.Scan(&questionID, &attemptCount, &wrongCount, &lastCorrect, &lastRating, &lastAnsweredAt); err != nil {
			rows.Close()
			return nil, err
		}
		if position, ok := index[questionID]; ok {
			candidates[position].AttemptCount = attemptCount
			candidates[position].WrongCount = wrongCount
			candidates[position].HasLastAttempt = true
			candidates[position].LastCorrect = lastCorrect
			candidates[position].LastRating = lastRating
			candidates[position].LastAnsweredAt = lastAnsweredAt
		}
	}
	if err := rows.Close(); err != nil {
		return nil, err
	}
	if err := rows.Err(); err != nil {
		return nil, err
	}

	recentRows, err := s.db.QueryContext(ctx, `SELECT items.question_id, COUNT(*)
FROM rq_practice_session_items items
JOIN (
    SELECT id FROM rq_practice_sessions WHERE user_id=? ORDER BY created_at DESC, id DESC LIMIT 2
) recent ON recent.id=items.session_id
GROUP BY items.question_id`, userID)
	if err != nil {
		return nil, err
	}
	defer recentRows.Close()
	for recentRows.Next() {
		var questionID string
		var hits int
		if err := recentRows.Scan(&questionID, &hits); err != nil {
			return nil, err
		}
		if position, ok := index[questionID]; ok {
			candidates[position].RecentSessionHits = hits
		}
	}
	return candidates, recentRows.Err()
}

func (s *Store) loadPracticeAttempts(
	ctx context.Context,
	userID int64,
	refs []practiceItemRef,
	candidateByID map[string]domain.PracticeCandidate,
) (map[int64]domain.AttemptResult, error) {
	ids := make([]int64, 0)
	questionByAttempt := make(map[int64]string)
	for _, ref := range refs {
		if ref.attemptID.Valid {
			ids = append(ids, ref.attemptID.Int64)
			questionByAttempt[ref.attemptID.Int64] = ref.questionID
		}
	}
	attempts := make(map[int64]domain.AttemptResult, len(ids))
	if len(ids) == 0 {
		return attempts, nil
	}
	placeholders := make([]string, len(ids))
	args := make([]any, 0, len(ids)+1)
	args = append(args, userID)
	for index, id := range ids {
		placeholders[index] = "?"
		args = append(args, id)
	}
	rows, err := s.db.QueryContext(ctx, `SELECT id, question_id, selected_answer, is_correct,
COALESCE(rating, ''), answered_at FROM rq_attempts
WHERE user_id=? AND id IN (`+strings.Join(placeholders, ",")+`)`, args...)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	for rows.Next() {
		var attempt domain.AttemptResult
		if err := rows.Scan(&attempt.ID, &attempt.QuestionID, &attempt.Selected, &attempt.Correct, &attempt.Rating, &attempt.AnsweredAt); err != nil {
			return nil, err
		}
		attempt.UserID = userID
		questionID := questionByAttempt[attempt.ID]
		candidate := candidateByID[questionID]
		attempt.Answer = candidate.Question.Answer
		attempt.Analysis = candidate.Question.Analysis
		attempt.KnowledgeZh = candidate.Question.KnowledgeZh
		attempt.KnowledgeEn = candidate.Question.KnowledgeEn
		attempt.Source = candidate.Question.Source
		attempts[attempt.ID] = attempt
	}
	return attempts, rows.Err()
}
