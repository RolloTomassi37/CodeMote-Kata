package domain

import (
	"context"
	"time"
)

type Question struct {
	ID         string            `json:"id"`
	Year       int               `json:"year"`
	Season     string            `json:"season"`
	Subject    string            `json:"subject"`
	Number     string            `json:"number"`
	Topic      string            `json:"topic"`
	IsRecall   bool              `json:"isRecall"`
	Verified   bool              `json:"verified"`
	Status     string            `json:"status"`
	Stem       string            `json:"stem"`
	Options    map[string]string `json:"options"`
	Answer     string            `json:"answer,omitempty"`
	Analysis   string            `json:"analysis,omitempty"`
	Source     string            `json:"source,omitempty"`
	SourceID   string            `json:"sourceId,omitempty"`
	SourcePage int               `json:"sourcePage,omitempty"`
	RawBlock   string            `json:"rawBlock,omitempty"`
	Favorite   bool              `json:"favorite"`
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
}

type AttemptInput struct {
	QuestionID string `json:"-"`
	Selected   string `json:"selected"`
	Rating     string `json:"rating"`
}

type AttemptResult struct {
	ID         int64     `json:"id"`
	QuestionID string    `json:"questionId"`
	Selected   string    `json:"selected"`
	Correct    bool      `json:"correct"`
	Answer     string    `json:"answer"`
	Analysis   string    `json:"analysis"`
	Source     string    `json:"source"`
	Rating     string    `json:"rating,omitempty"`
	AnsweredAt time.Time `json:"answeredAt"`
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
	SaveAttempt(context.Context, AttemptInput) (AttemptResult, error)
	UpdateAttemptRating(context.Context, int64, string) error
	SetFavorite(context.Context, string, bool) error
	GetStats(context.Context) (Stats, error)
	ListVersions(context.Context) ([]AppVersion, error)
	Close() error
}
