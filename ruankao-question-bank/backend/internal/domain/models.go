package domain

import (
	"context"
	"time"
)

type Question struct {
	ID                   string               `json:"id"`
	Year                 int                  `json:"year"`
	Season               string               `json:"season"`
	Subject              string               `json:"subject"`
	Number               string               `json:"number"`
	Topic                string               `json:"topic"`
	PrimaryCategory      string               `json:"primaryCategory,omitempty"`
	Categories           []string             `json:"categories,omitempty"`
	CategoryEn           string               `json:"categoryEn,omitempty"`
	QuestionType         string               `json:"questionType,omitempty"`
	QuestionTypeEn       string               `json:"questionTypeEn,omitempty"`
	Classification       map[string]any       `json:"classification,omitempty"`
	TopicHeuristic       string               `json:"topicHeuristic,omitempty"`
	IsRecall             bool                 `json:"isRecall"`
	Verified             bool                 `json:"verified"`
	Status               string               `json:"status"`
	Stem                 string               `json:"stem"`
	Options              map[string]string    `json:"options"`
	Answer               string               `json:"answer,omitempty"`
	Analysis             string               `json:"analysis,omitempty"`
	KnowledgeZh          string               `json:"knowledgeZh,omitempty"`
	KnowledgeEn          string               `json:"knowledgeEn,omitempty"`
	Source               string               `json:"source,omitempty"`
	SourceID             string               `json:"sourceId,omitempty"`
	SourcePage           int                  `json:"sourcePage,omitempty"`
	RawBlock             string               `json:"rawBlock,omitempty"`
	QuestionMedia        []string             `json:"questionMedia,omitempty"`
	OptionMedia          map[string][]string  `json:"optionMedia,omitempty"`
	AnalysisMedia        []string             `json:"analysisMedia,omitempty"`
	SourceRepository     string               `json:"sourceRepository,omitempty"`
	SourceRevision       string               `json:"sourceRevision,omitempty"`
	SourcePath           string               `json:"sourcePath,omitempty"`
	SourceParagraphStart int                  `json:"sourceParagraphStart,omitempty"`
	SourceParagraphEnd   int                  `json:"sourceParagraphEnd,omitempty"`
	Corrections          []QuestionCorrection `json:"corrections,omitempty"`
	Transcription        string               `json:"transcription,omitempty"`
	License              string               `json:"license,omitempty"`
	DuplicateOf          string               `json:"duplicateOf,omitempty"`
	Favorite             bool                 `json:"favorite"`
}

type QuestionCorrection struct {
	Type      string `json:"type"`
	Note      string `json:"note"`
	Reference string `json:"reference"`
}

type PublicQuestion struct {
	ID       string            `json:"id"`
	Year     int               `json:"year"`
	Season   string            `json:"season"`
	Subject  string            `json:"subject"`
	Number   string            `json:"number"`
	Topic    string            `json:"topic"`
	IsRecall bool              `json:"isRecall"`
	Verified bool              `json:"verified"`
	Status   string            `json:"status"`
	Stem     string            `json:"stem"`
	Options  map[string]string `json:"options"`
	Favorite bool              `json:"favorite"`
}

func (q Question) Public() PublicQuestion {
	return PublicQuestion{
		ID: q.ID, Year: q.Year, Season: q.Season, Subject: q.Subject,
		Number: q.Number, Topic: q.Topic, IsRecall: q.IsRecall,
		Verified: q.Verified, Status: q.Status, Stem: q.Stem,
		Options: q.Options, Favorite: q.Favorite,
	}
}

type QuestionFilter struct {
	Year         int
	Subject      string
	RecallOnly   bool
	FavoriteOnly bool
	Search       string
	UserID       int64
}

type AttemptInput struct {
	QuestionID string `json:"-"`
	Selected   string `json:"selected"`
	Rating     string `json:"rating"`
	SessionID  int64  `json:"sessionId,omitempty"`
}

type AttemptResult struct {
	ID          int64     `json:"id"`
	UserID      int64     `json:"-"`
	QuestionID  string    `json:"questionId"`
	Selected    string    `json:"selected"`
	Correct     bool      `json:"correct"`
	Answer      string    `json:"answer"`
	Analysis    string    `json:"analysis"`
	KnowledgeZh string    `json:"knowledgeZh"`
	KnowledgeEn string    `json:"knowledgeEn"`
	Source      string    `json:"source"`
	Rating      string    `json:"rating,omitempty"`
	AnsweredAt  time.Time `json:"answeredAt"`
}

type Stats struct {
	Answered  int     `json:"answered"`
	Correct   int     `json:"correct"`
	Accuracy  float64 `json:"accuracy"`
	Favorites int     `json:"favorites"`
}

type AppVersion struct {
	Version     string    `json:"version"`
	Title       string    `json:"title"`
	Description string    `json:"description"`
	Changes     []string  `json:"changes"`
	ReleasedAt  time.Time `json:"releasedAt"`
}

type Store interface {
	ListQuestions(context.Context, QuestionFilter) ([]Question, error)
	GetQuestion(context.Context, string) (Question, error)
	SaveAttempt(context.Context, int64, AttemptInput) (AttemptResult, error)
	UpdateAttemptRating(context.Context, int64, int64, string) error
	SetFavorite(context.Context, int64, string, bool) error
	GetStats(context.Context, int64) (Stats, error)
	GetPracticeMeta(context.Context, int64) (PracticeMeta, error)
	GetActivePracticeSession(context.Context, int64) (PracticeSession, error)
	CreatePracticeSession(context.Context, int64, PracticeCriteria) (PracticeSession, error)
	UpdatePracticeSessionIndex(context.Context, int64, int64, int) error
	CreateUser(context.Context, string, string) (User, error)
	GetUserByUsername(context.Context, string) (UserCredential, error)
	CreateSession(context.Context, Session) error
	GetUserBySession(context.Context, string, time.Time) (User, error)
	DeleteSession(context.Context, string) error
	ListVersions(context.Context) ([]AppVersion, error)
	ListSubjectCatalog(context.Context) ([]SubjectCatalogEntry, error)
	ListSubjectiveItems(context.Context, SubjectiveFilter) ([]PublicSubjectiveItem, error)
	GetSubjectiveItem(context.Context, string) (SubjectiveItem, error)
	GetSubjectiveDraft(context.Context, int64, string) (SubjectiveDraft, error)
	SaveSubjectiveDraft(context.Context, int64, SubjectiveDraftInput) (SubjectiveDraft, error)
	SubmitSubjectiveAttempt(context.Context, int64, SubjectiveAttemptInput) (SubjectiveAttempt, error)
	ListSubjectiveAttempts(context.Context, int64, string) ([]SubjectiveAttempt, error)
	UpdateSubjectiveAttemptRating(context.Context, int64, int64, string) error
	GetAIExplanation(context.Context, string, string, string, int) (AIExplanation, error)
	SaveAIExplanation(context.Context, AIExplanation) error
	Close() error
}
