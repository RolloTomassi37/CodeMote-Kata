package memory

import (
	"context"
	"encoding/json"
	"fmt"
	"os"
	"sort"
	"strings"
	"sync"
	"time"

	"ruankao-question-bank/backend/internal/domain"
)

type Store struct {
	mu        sync.RWMutex
	questions []domain.Question
	attempts  []domain.AttemptResult
	favorites map[string]bool
	versions  []domain.AppVersion
}

func Load(seedFile string) (*Store, error) {
	data, err := os.ReadFile(seedFile)
	if err != nil {
		return nil, fmt.Errorf("read seed file: %w", err)
	}
	var questions []domain.Question
	if err := json.Unmarshal(data, &questions); err != nil {
		return nil, fmt.Errorf("decode seed file: %w", err)
	}
	return New(questions), nil
}

func New(questions []domain.Question) *Store {
	return &Store{
		questions: questions,
		favorites: make(map[string]bool),
		versions: []domain.AppVersion{{
			Version: "0.5.0", Title: "OCR 复原第一批",
			Description: "分类 103 个 OCR 草稿块，并对照原 PDF 复原第一批题目。",
			Changes:     []string{"新增 OCR 草稿分类与复原报告", "复原 29 道题，正式题增至 69 道", "新增题目补齐中英文知识点", "生成 Anki V4 OCR 复原版"},
			ReleasedAt:  time.Date(2026, 7, 21, 12, 0, 0, 0, time.FixedZone("Asia/Shanghai", 8*60*60)),
		}, {
			Version: "0.4.0", Title: "题目校订与双语知识点",
			Description: "逐页核对正式题并补充中英文知识点。",
			Changes:     []string{"修正题干、选项、答案与解析中的 OCR 错误", "拆分 2021 年第 16、17 题", "答题后展示中英文知识点", "Anki 卡组同步双语内容"},
			ReleasedAt:  time.Date(2026, 7, 20, 12, 0, 0, 0, time.FixedZone("Asia/Shanghai", 8*60*60)),
		}, {
			Version: "0.3.0", Title: "MySQL 数据整合",
			Description: "将资料来源、待校验草稿和正式题库统一纳入 MySQL 管理。",
			Changes:     []string{"保存全部 PDF 来源及规范来源标记", "保存待校验与结构不完整草稿", "正式题、草稿和来源保持可追溯关联", "增加数据库状态检查命令"},
			ReleasedAt:  time.Date(2026, 7, 20, 1, 0, 0, 0, time.FixedZone("Asia/Shanghai", 8*60*60)),
		}, {
			Version: "0.2.0", Title: "HeroUI 视觉规范",
			Description: "以 HeroUI 的语义层级与可访问交互原则优化 React 刷题界面。",
			Changes:     []string{"统一语义化按钮与状态标签", "优化深色表面层次与焦点反馈", "增加移动端版本入口", "保持题库沉浸式主面板"},
			ReleasedAt:  time.Date(2026, 7, 20, 0, 0, 0, 0, time.FixedZone("Asia/Shanghai", 8*60*60)),
		}, {
			Version: "0.1.0", Title: "全栈基础版",
			Description: "将本地单页原型迁移为 React、Go 与 MySQL 架构。",
			Changes:     []string{"React 19 响应式刷题界面", "Go REST API", "MySQL 题库与学习记录", "应用版本记录"},
			ReleasedAt:  time.Date(2026, 7, 19, 0, 0, 0, 0, time.FixedZone("Asia/Shanghai", 8*60*60)),
		}},
	}
}

func (s *Store) ListQuestions(_ context.Context, filter domain.QuestionFilter) ([]domain.Question, error) {
	s.mu.RLock()
	defer s.mu.RUnlock()
	search := strings.ToLower(strings.TrimSpace(filter.Search))
	result := make([]domain.Question, 0, len(s.questions))
	for _, question := range s.questions {
		if filter.Year > 0 && question.Year != filter.Year || filter.Subject != "" && question.Subject != filter.Subject {
			continue
		}
		if filter.RecallOnly && !question.IsRecall || filter.FavoriteOnly && !s.favorites[question.ID] {
			continue
		}
		if search != "" && !matches(question, search) {
			continue
		}
		question.Favorite = s.favorites[question.ID]
		result = append(result, question)
	}
	return result, nil
}

func (s *Store) GetQuestion(_ context.Context, id string) (domain.Question, error) {
	s.mu.RLock()
	defer s.mu.RUnlock()
	for _, question := range s.questions {
		if question.ID == id {
			question.Favorite = s.favorites[id]
			return question, nil
		}
	}
	return domain.Question{}, domain.ErrNotFound
}

func (s *Store) SaveAttempt(ctx context.Context, input domain.AttemptInput) (domain.AttemptResult, error) {
	question, err := s.GetQuestion(ctx, input.QuestionID)
	if err != nil {
		return domain.AttemptResult{}, err
	}
	if _, ok := question.Options[input.Selected]; !ok {
		return domain.AttemptResult{}, fmt.Errorf("invalid selected option")
	}
	if !validRating(input.Rating) {
		return domain.AttemptResult{}, fmt.Errorf("invalid rating")
	}
	result := domain.AttemptResult{
		QuestionID: question.ID, Selected: input.Selected, Correct: input.Selected == question.Answer,
		Answer: question.Answer, Analysis: question.Analysis, KnowledgeZh: question.KnowledgeZh,
		KnowledgeEn: question.KnowledgeEn, Source: question.Source,
		Rating: input.Rating, AnsweredAt: time.Now(),
	}
	s.mu.Lock()
	result.ID = int64(len(s.attempts) + 1)
	s.attempts = append(s.attempts, result)
	s.mu.Unlock()
	return result, nil
}

func (s *Store) UpdateAttemptRating(_ context.Context, id int64, rating string) error {
	if !validRating(rating) || rating == "" {
		return fmt.Errorf("invalid rating")
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	for i := range s.attempts {
		if s.attempts[i].ID == id {
			s.attempts[i].Rating = rating
			return nil
		}
	}
	return domain.ErrNotFound
}

func (s *Store) SetFavorite(_ context.Context, id string, favorite bool) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	found := false
	for _, question := range s.questions {
		if question.ID == id {
			found = true
			break
		}
	}
	if !found {
		return domain.ErrNotFound
	}
	if favorite {
		s.favorites[id] = true
	} else {
		delete(s.favorites, id)
	}
	return nil
}

func (s *Store) GetStats(_ context.Context) (domain.Stats, error) {
	s.mu.RLock()
	defer s.mu.RUnlock()
	stats := domain.Stats{Answered: len(s.attempts), Favorites: len(s.favorites)}
	for _, attempt := range s.attempts {
		if attempt.Correct {
			stats.Correct++
		}
	}
	if stats.Answered > 0 {
		stats.Accuracy = float64(stats.Correct) / float64(stats.Answered)
	}
	return stats, nil
}

func (s *Store) ListVersions(_ context.Context) ([]domain.AppVersion, error) {
	s.mu.RLock()
	defer s.mu.RUnlock()
	result := append([]domain.AppVersion(nil), s.versions...)
	sort.Slice(result, func(i, j int) bool { return result[i].ReleasedAt.After(result[j].ReleasedAt) })
	return result, nil
}

func (s *Store) Close() error { return nil }

func matches(question domain.Question, search string) bool {
	values := []string{question.Stem, question.Topic, question.Analysis, question.KnowledgeZh, question.KnowledgeEn, question.Subject}
	for _, option := range question.Options {
		values = append(values, option)
	}
	return strings.Contains(strings.ToLower(strings.Join(values, " ")), search)
}

func validRating(rating string) bool {
	return rating == "" || rating == "again" || rating == "hard" || rating == "good" || rating == "easy"
}
