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
	mu                 sync.RWMutex
	questions          []domain.Question
	attempts           []domain.AttemptResult
	favorites          map[int64]map[string]bool
	users              map[string]domain.UserCredential
	sessions           map[string]domain.Session
	nextUserID         int64
	versions           []domain.AppVersion
	papers             []domain.Paper
	subjectiveItems    []domain.SubjectiveItem
	subjectiveDrafts   map[int64]map[string]domain.SubjectiveDraft
	subjectiveAttempts []domain.SubjectiveAttempt
	aiExplanations     map[string]domain.AIExplanation
	practiceSessions   map[int64]domain.PracticeSession
	nextPracticeID     int64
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

func LoadCorpus(questionFile, paperFile, subjectiveFile string) (*Store, error) {
	questionData, err := os.ReadFile(questionFile)
	if err != nil {
		return nil, fmt.Errorf("read question seed file: %w", err)
	}
	var questions []domain.Question
	if err := json.Unmarshal(questionData, &questions); err != nil {
		return nil, fmt.Errorf("decode question seed file: %w", err)
	}

	paperData, err := os.ReadFile(paperFile)
	if err != nil {
		return nil, fmt.Errorf("read paper seed file: %w", err)
	}
	var papers []domain.Paper
	if err := json.Unmarshal(paperData, &papers); err != nil {
		return nil, fmt.Errorf("decode paper seed file: %w", err)
	}

	subjectiveData, err := os.ReadFile(subjectiveFile)
	if err != nil {
		return nil, fmt.Errorf("read subjective seed file: %w", err)
	}
	var items []domain.SubjectiveItem
	if err := json.Unmarshal(subjectiveData, &items); err != nil {
		return nil, fmt.Errorf("decode subjective seed file: %w", err)
	}
	return NewWithSubjective(questions, papers, items), nil
}

func New(questions []domain.Question) *Store {
	return &Store{
		questions:        questions,
		favorites:        make(map[int64]map[string]bool),
		users:            make(map[string]domain.UserCredential),
		sessions:         make(map[string]domain.Session),
		nextUserID:       1,
		subjectiveDrafts: make(map[int64]map[string]domain.SubjectiveDraft),
		aiExplanations:   make(map[string]domain.AIExplanation),
		practiceSessions: make(map[int64]domain.PracticeSession),
		nextPracticeID:   1,
		versions: []domain.AppVersion{{
			Version:     "0.16.0",
			Title:       "智能随机组卷",
			Description: "为综合知识建立可恢复的账号级 50 题随机试卷，并记忆已刷题和当前进度。",
			Changes:     []string{"四种组卷模式", "四种抽题策略", "最近试卷题目降权", "跨页面恢复试卷与作答"},
			ReleasedAt:  time.Date(2026, 7, 25, 0, 30, 0, 0, time.FixedZone("Asia/Shanghai", 8*60*60)),
		}, {
			Version:     "0.15.1",
			Title:       "局域网开发访问",
			Description: "前端与 API 开发服务监听全部网卡，支持同一局域网设备访问。",
			Changes:     []string{"Vite 监听 0.0.0.0:5173", "Go API 监听 0.0.0.0:8080", "保留本机 API 代理", "补充局域网配置说明"},
			ReleasedAt:  time.Date(2026, 7, 24, 23, 30, 0, 0, time.FixedZone("Asia/Shanghai", 8*60*60)),
		}, {
			Version:     "0.15.0",
			Title:       "账号学习记录隔离",
			Description: "将客观题作答、统计、主观题草稿和提交历史完整归属到学习账号。",
			Changes:     []string{"客观题学习记录按账号归属", "主观题草稿独立保存", "提交历史与自评防止越权", "旧记录保留在 legacy 表"},
			ReleasedAt:  time.Date(2026, 7, 24, 23, 0, 0, 0, time.FixedZone("Asia/Shanghai", 8*60*60)),
		}, {
			Version:     "0.14.1",
			Title:       "本地来源兼容修复",
			Description: "修复本地代理或局域网地址访问时被严格来源校验误拦截的问题。",
			Changes:     []string{"未知 Origin 不再主动返回 403", "CORS 权限仍由白名单控制", "保留会话 Cookie 保护"},
			ReleasedAt:  time.Date(2026, 7, 24, 22, 0, 0, 0, time.FixedZone("Asia/Shanghai", 8*60*60)),
		}, {
			Version:     "0.14.0",
			Title:       "账号与收藏隔离",
			Description: "新增注册、登录和服务端会话，收藏记录按账号独立保存。",
			Changes:     []string{"账号注册与登录", "bcrypt 密码哈希", "HttpOnly 会话 Cookie", "收藏按账号隔离"},
			ReleasedAt:  time.Date(2026, 7, 24, 21, 0, 0, 0, time.FixedZone("Asia/Shanghai", 8*60*60)),
		}, {
			Version:     "0.13.0",
			Title:       "Focus Sheet 全题双语富化",
			Description: "为正式选择题建立结构化中文深度解析与英文技术说明数据层。",
			Changes:     []string{"题目富化版本表", "断点续跑与失败重试", "MySQL 解析导出", "来源哈希失效检测"},
			ReleasedAt:  time.Date(2026, 7, 23, 21, 0, 0, 0, time.FixedZone("Asia/Shanghai", 8*60*60)),
		}, {
			Version:     "0.12.0",
			Title:       "DeepSeek AI 题目解析",
			Description: "答题后可按需生成结构化 AI 深度解析，并缓存重复请求。",
			Changes:     []string{"服务端安全调用 DeepSeek API", "题目解析缓存", "结构化 AI 解析面板", "支持手动重新生成"},
			ReleasedAt:  time.Date(2026, 7, 23, 20, 0, 0, 0, time.FixedZone("Asia/Shanghai", 8*60*60)),
		}, {
			Version: "0.11.0", Title: "三科练习与主观题作答",
			Description: "按综合知识、案例分析和论文组织题库，并保存主观题草稿与历次作答。",
			Changes:     []string{"三科独立练习入口", "案例按小问作答", "论文结构化写作", "服务端草稿与历史记录"},
			ReleasedAt:  time.Date(2026, 7, 22, 18, 0, 0, 0, time.FixedZone("Asia/Shanghai", 8*60*60)),
		}, {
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

func NewWithSubjective(questions []domain.Question, papers []domain.Paper, items []domain.SubjectiveItem) *Store {
	store := New(questions)
	store.papers = append([]domain.Paper(nil), papers...)
	store.subjectiveItems = append([]domain.SubjectiveItem(nil), items...)
	return store
}

func (s *Store) ListSubjectiveItems(_ context.Context, filter domain.SubjectiveFilter) ([]domain.PublicSubjectiveItem, error) {
	s.mu.RLock()
	defer s.mu.RUnlock()
	search := strings.ToLower(strings.TrimSpace(filter.Search))
	items := make([]domain.PublicSubjectiveItem, 0, len(s.subjectiveItems))
	for _, item := range s.subjectiveItems {
		if item.Status != domain.StatusPublished || filter.Year > 0 && item.Year != filter.Year || filter.Subject != "" && item.Subject != filter.Subject {
			continue
		}
		if search != "" && !strings.Contains(strings.ToLower(item.Title+" "+item.Topic+" "+item.Prompt), search) {
			continue
		}
		items = append(items, item.Public())
	}
	return items, nil
}

func (s *Store) GetSubjectiveItem(_ context.Context, id string) (domain.SubjectiveItem, error) {
	s.mu.RLock()
	defer s.mu.RUnlock()
	for _, item := range s.subjectiveItems {
		if item.ID == id && item.Status == domain.StatusPublished {
			return item, nil
		}
	}
	return domain.SubjectiveItem{}, domain.ErrNotFound
}

func (s *Store) SaveSubjectiveDraft(ctx context.Context, userID int64, input domain.SubjectiveDraftInput) (domain.SubjectiveDraft, error) {
	item, err := s.GetSubjectiveItem(ctx, input.ItemID)
	if err != nil {
		return domain.SubjectiveDraft{}, err
	}
	if input.ElapsedSeconds < 0 || domain.ValidateDraftAnswer(item, input.Answer) != nil {
		return domain.SubjectiveDraft{}, domain.ErrInvalidAnswer
	}
	draft := domain.SubjectiveDraft{ItemID: item.ID, UserID: userID, Answer: input.Answer, ElapsedSeconds: input.ElapsedSeconds, UpdatedAt: time.Now()}
	s.mu.Lock()
	if s.subjectiveDrafts[userID] == nil {
		s.subjectiveDrafts[userID] = make(map[string]domain.SubjectiveDraft)
	}
	s.subjectiveDrafts[userID][item.ID] = draft
	s.mu.Unlock()
	return draft, nil
}

func (s *Store) GetSubjectiveDraft(_ context.Context, userID int64, itemID string) (domain.SubjectiveDraft, error) {
	s.mu.RLock()
	defer s.mu.RUnlock()
	draft, ok := s.subjectiveDrafts[userID][itemID]
	if !ok {
		return domain.SubjectiveDraft{}, domain.ErrNotFound
	}
	return draft, nil
}

func (s *Store) SubmitSubjectiveAttempt(ctx context.Context, userID int64, input domain.SubjectiveAttemptInput) (domain.SubjectiveAttempt, error) {
	item, err := s.GetSubjectiveItem(ctx, input.ItemID)
	if err != nil {
		return domain.SubjectiveAttempt{}, err
	}
	if input.ElapsedSeconds < 0 || !validRating(input.Rating) || domain.ValidateSubmittedAnswer(item, input.Answer) != nil {
		return domain.SubjectiveAttempt{}, domain.ErrInvalidAnswer
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	attempt := domain.SubjectiveAttempt{
		ID: int64(len(s.subjectiveAttempts) + 1), UserID: userID, ItemID: item.ID, Answer: input.Answer,
		ReferenceAnswer: item.ReferenceAnswer, ScoringPoints: item.ScoringPoints,
		ElapsedSeconds: input.ElapsedSeconds, Rating: input.Rating, SubmittedAt: time.Now(),
	}
	s.subjectiveAttempts = append(s.subjectiveAttempts, attempt)
	delete(s.subjectiveDrafts[userID], item.ID)
	return attempt, nil
}

func (s *Store) ListSubjectiveAttempts(ctx context.Context, userID int64, itemID string) ([]domain.SubjectiveAttempt, error) {
	item, err := s.GetSubjectiveItem(ctx, itemID)
	if err != nil {
		return nil, err
	}
	s.mu.RLock()
	defer s.mu.RUnlock()
	result := make([]domain.SubjectiveAttempt, 0)
	for index := len(s.subjectiveAttempts) - 1; index >= 0; index-- {
		attempt := s.subjectiveAttempts[index]
		if attempt.UserID == userID && attempt.ItemID == itemID {
			attempt.ReferenceAnswer = item.ReferenceAnswer
			attempt.ScoringPoints = item.ScoringPoints
			result = append(result, attempt)
		}
	}
	return result, nil
}

func (s *Store) UpdateSubjectiveAttemptRating(_ context.Context, userID, id int64, rating string) error {
	if !domain.ValidRating(rating, true) {
		return fmt.Errorf("invalid rating")
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	for index := range s.subjectiveAttempts {
		if s.subjectiveAttempts[index].ID == id && s.subjectiveAttempts[index].UserID == userID {
			s.subjectiveAttempts[index].Rating = rating
			return nil
		}
	}
	return domain.ErrNotFound
}

func (s *Store) ListSubjectCatalog(_ context.Context) ([]domain.SubjectCatalogEntry, error) {
	s.mu.RLock()
	defer s.mu.RUnlock()
	entries := []domain.SubjectCatalogEntry{
		{Subject: domain.SubjectKnowledge, Kind: "objective"},
		{Subject: domain.SubjectCase, Kind: "subjective"},
		{Subject: domain.SubjectEssay, Kind: "subjective"},
	}
	years := make([]map[int]bool, len(entries))
	for index := range years {
		years[index] = make(map[int]bool)
	}
	for _, question := range s.questions {
		if question.Subject == domain.SubjectKnowledge {
			entries[0].PublishedCount++
			years[0][question.Year] = true
		}
	}
	for _, paper := range s.papers {
		if paper.Subject == domain.SubjectCase {
			years[1][paper.Year] = true
		} else if paper.Subject == domain.SubjectEssay {
			years[2][paper.Year] = true
		}
	}
	for _, item := range s.subjectiveItems {
		index := 1
		if item.Subject == domain.SubjectEssay {
			index = 2
		} else if item.Subject != domain.SubjectCase {
			continue
		}
		if item.Status == domain.StatusPublished {
			entries[index].PublishedCount++
		} else {
			entries[index].DraftCount++
		}
	}
	for index := range entries {
		for year := range years[index] {
			entries[index].Years = append(entries[index].Years, year)
		}
		sort.Sort(sort.Reverse(sort.IntSlice(entries[index].Years)))
	}
	return entries, nil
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
		favorites := s.favorites[filter.UserID]
		if filter.RecallOnly && !question.IsRecall || filter.FavoriteOnly && !favorites[question.ID] {
			continue
		}
		if search != "" && !matches(question, search) {
			continue
		}
		question.Favorite = favorites[question.ID]
		result = append(result, question)
	}
	return result, nil
}

func (s *Store) GetAIExplanation(
	_ context.Context,
	questionID, provider, model string,
	promptVersion int,
) (domain.AIExplanation, error) {
	s.mu.RLock()
	defer s.mu.RUnlock()
	explanation, ok := s.aiExplanations[aiExplanationKey(questionID, provider, model, promptVersion)]
	if !ok {
		return domain.AIExplanation{}, domain.ErrNotFound
	}
	explanation.Cached = true
	return explanation, nil
}

func (s *Store) SaveAIExplanation(_ context.Context, explanation domain.AIExplanation) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	explanation.Cached = false
	s.aiExplanations[aiExplanationKey(
		explanation.QuestionID,
		explanation.Provider,
		explanation.Model,
		explanation.PromptVersion,
	)] = explanation
	return nil
}

func aiExplanationKey(questionID, provider, model string, promptVersion int) string {
	return fmt.Sprintf("%s\x00%s\x00%s\x00%d", questionID, provider, model, promptVersion)
}

func (s *Store) GetQuestion(_ context.Context, id string) (domain.Question, error) {
	s.mu.RLock()
	defer s.mu.RUnlock()
	for _, question := range s.questions {
		if question.ID == id {
			question.Favorite = false
			return question, nil
		}
	}
	return domain.Question{}, domain.ErrNotFound
}

func (s *Store) SaveAttempt(ctx context.Context, userID int64, input domain.AttemptInput) (domain.AttemptResult, error) {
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
	if input.SessionID > 0 {
		s.mu.RLock()
		session, ok := s.practiceSessions[userID]
		if !ok || session.ID != input.SessionID {
			s.mu.RUnlock()
			return domain.AttemptResult{}, domain.ErrNotFound
		}
		belongsToSession := false
		for _, item := range session.Items {
			if item.Question.ID == question.ID {
				belongsToSession = true
				if item.SessionAttempt != nil {
					result := *item.SessionAttempt
					s.mu.RUnlock()
					return result, nil
				}
			}
		}
		s.mu.RUnlock()
		if !belongsToSession {
			return domain.AttemptResult{}, domain.ErrNotFound
		}
	}
	result := domain.AttemptResult{
		UserID: userID, QuestionID: question.ID, Selected: input.Selected, Correct: input.Selected == question.Answer,
		Answer: question.Answer, Analysis: question.Analysis, KnowledgeZh: question.KnowledgeZh,
		KnowledgeEn: question.KnowledgeEn, Source: question.Source,
		Rating: input.Rating, AnsweredAt: time.Now(),
	}
	s.mu.Lock()
	result.ID = int64(len(s.attempts) + 1)
	s.attempts = append(s.attempts, result)
	if input.SessionID > 0 {
		session := s.practiceSessions[userID]
		for index := range session.Items {
			if session.Items[index].Question.ID == question.ID {
				resultCopy := result
				session.Items[index].SessionAttempt = &resultCopy
				session.Items[index].SeenBefore = true
				session.Items[index].AttemptCount++
				break
			}
		}
		session.UpdatedAt = time.Now()
		s.practiceSessions[userID] = session
	}
	s.mu.Unlock()
	return result, nil
}

func (s *Store) UpdateAttemptRating(_ context.Context, userID, id int64, rating string) error {
	if !validRating(rating) || rating == "" {
		return fmt.Errorf("invalid rating")
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	for i := range s.attempts {
		if s.attempts[i].ID == id && s.attempts[i].UserID == userID {
			s.attempts[i].Rating = rating
			return nil
		}
	}
	return domain.ErrNotFound
}

func (s *Store) SetFavorite(_ context.Context, userID int64, id string, favorite bool) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	if userID < 1 {
		return domain.ErrUnauthorized
	}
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
	favorites := s.favorites[userID]
	if favorites == nil {
		favorites = make(map[string]bool)
		s.favorites[userID] = favorites
	}
	if favorite {
		favorites[id] = true
	} else {
		delete(favorites, id)
	}
	return nil
}

func (s *Store) GetStats(_ context.Context, userID int64) (domain.Stats, error) {
	s.mu.RLock()
	defer s.mu.RUnlock()
	stats := domain.Stats{Favorites: len(s.favorites[userID])}
	for _, attempt := range s.attempts {
		if attempt.UserID != userID {
			continue
		}
		stats.Answered++
		if attempt.Correct {
			stats.Correct++
		}
	}
	if stats.Answered > 0 {
		stats.Accuracy = float64(stats.Correct) / float64(stats.Answered)
	}
	return stats, nil
}

func (s *Store) GetPracticeMeta(_ context.Context, userID int64) (domain.PracticeMeta, error) {
	s.mu.RLock()
	defer s.mu.RUnlock()
	yearSet := make(map[int]bool)
	topicCounts := make(map[string]int)
	for _, question := range s.questions {
		if question.Subject != domain.SubjectKnowledge {
			continue
		}
		yearSet[question.Year] = true
		topicCounts[question.Topic]++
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

func (s *Store) GetActivePracticeSession(_ context.Context, userID int64) (domain.PracticeSession, error) {
	s.mu.RLock()
	defer s.mu.RUnlock()
	session, ok := s.practiceSessions[userID]
	if !ok {
		return domain.PracticeSession{}, domain.ErrNotFound
	}
	return clonePracticeSession(session), nil
}

func (s *Store) CreatePracticeSession(_ context.Context, userID int64, input domain.PracticeCriteria) (domain.PracticeSession, error) {
	criteria, err := input.Normalize()
	if err != nil {
		return domain.PracticeSession{}, err
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	candidates := make([]domain.PracticeCandidate, 0, len(s.questions))
	candidateIndex := make(map[string]int)
	for _, question := range s.questions {
		if question.Subject != domain.SubjectKnowledge {
			continue
		}
		question.Favorite = s.favorites[userID][question.ID]
		candidateIndex[question.ID] = len(candidates)
		candidates = append(candidates, domain.PracticeCandidate{Question: question})
	}
	for _, attempt := range s.attempts {
		if attempt.UserID != userID {
			continue
		}
		index, ok := candidateIndex[attempt.QuestionID]
		if !ok {
			continue
		}
		candidate := &candidates[index]
		candidate.AttemptCount++
		if !attempt.Correct {
			candidate.WrongCount++
		}
		if !candidate.HasLastAttempt || attempt.AnsweredAt.After(candidate.LastAnsweredAt) {
			candidate.HasLastAttempt = true
			candidate.LastCorrect = attempt.Correct
			candidate.LastRating = attempt.Rating
			candidate.LastAnsweredAt = attempt.AnsweredAt
		}
	}
	if previous, ok := s.practiceSessions[userID]; ok {
		for _, item := range previous.Items {
			if index, exists := candidateIndex[item.Question.ID]; exists {
				candidates[index].RecentSessionHits++
			}
		}
	}
	seed := time.Now().UnixNano() & ((1 << 52) - 1)
	selection, err := domain.GeneratePracticeSelection(candidates, criteria, seed)
	if err != nil {
		return domain.PracticeSession{}, err
	}
	now := time.Now()
	session := domain.PracticeSession{
		ID: s.nextPracticeID, Criteria: criteria, RandomSeed: seed,
		QuestionCount: len(selection.Candidates), FallbackCount: selection.FallbackCount,
		CreatedAt: now, UpdatedAt: now,
	}
	s.nextPracticeID++
	for position, candidate := range selection.Candidates {
		session.Items = append(session.Items, domain.PracticeSessionItem{
			Position: position, Question: candidate.Question.Public(),
			SeenBefore: candidate.AttemptCount > 0, AttemptCount: candidate.AttemptCount,
		})
	}
	s.practiceSessions[userID] = session
	return clonePracticeSession(session), nil
}

func (s *Store) UpdatePracticeSessionIndex(_ context.Context, userID, sessionID int64, index int) error {
	if index < 0 || index >= domain.PracticeQuestionCount {
		return fmt.Errorf("invalid current index")
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	session, ok := s.practiceSessions[userID]
	if !ok || session.ID != sessionID || index >= len(session.Items) {
		return domain.ErrNotFound
	}
	session.CurrentIndex = index
	session.UpdatedAt = time.Now()
	s.practiceSessions[userID] = session
	return nil
}

func clonePracticeSession(session domain.PracticeSession) domain.PracticeSession {
	session.Items = append([]domain.PracticeSessionItem(nil), session.Items...)
	for index := range session.Items {
		if session.Items[index].SessionAttempt != nil {
			attempt := *session.Items[index].SessionAttempt
			session.Items[index].SessionAttempt = &attempt
		}
		session.Items[index].Question.Options = cloneOptions(session.Items[index].Question.Options)
	}
	return session
}

func cloneOptions(options map[string]string) map[string]string {
	cloned := make(map[string]string, len(options))
	for key, value := range options {
		cloned[key] = value
	}
	return cloned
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
	return domain.ValidRating(rating, false)
}
