package domain

import (
	"errors"
	"strings"
	"time"
)

const (
	SubjectKnowledge = "综合知识"
	SubjectCase      = "案例分析"
	SubjectEssay     = "论文"

	ItemTypeCase  = "case"
	ItemTypeEssay = "essay"

	StatusPublished = "已发布"
	StatusDraft     = "草稿"
)

var ErrInvalidAnswer = errors.New("invalid subjective answer")

type Paper struct {
	ID           string `json:"id"`
	SourceID     string `json:"sourceId"`
	Year         int    `json:"year"`
	Season       string `json:"season"`
	Subject      string `json:"subject"`
	Title        string `json:"title"`
	Instructions string `json:"instructions"`
	IsRecall     bool   `json:"isRecall"`
	Verified     bool   `json:"verified"`
	Status       string `json:"status"`
}

type SubjectiveRequirement struct {
	ID       string `json:"id"`
	Label    string `json:"label"`
	Prompt   string `json:"prompt"`
	MaxScore int    `json:"maxScore,omitempty"`
}

type ScoringPoint struct {
	RequirementID string `json:"requirementId,omitempty"`
	Text          string `json:"text"`
	Score         int    `json:"score,omitempty"`
}

type SubjectiveAnswer struct {
	Kind      string            `json:"kind"`
	Responses map[string]string `json:"responses,omitempty"`
	Title     string            `json:"title,omitempty"`
	Abstract  string            `json:"abstract,omitempty"`
	Body      string            `json:"body,omitempty"`
}

type SubjectiveItem struct {
	ID              string                  `json:"id"`
	PaperID         string                  `json:"paperId"`
	Year            int                     `json:"year"`
	Season          string                  `json:"season"`
	Subject         string                  `json:"subject"`
	ItemNumber      string                  `json:"itemNumber"`
	ItemType        string                  `json:"itemType"`
	Title           string                  `json:"title"`
	Topic           string                  `json:"topic"`
	Prompt          string                  `json:"prompt"`
	Requirements    []SubjectiveRequirement `json:"requirements"`
	ReferenceAnswer SubjectiveAnswer        `json:"referenceAnswer,omitempty"`
	ScoringPoints   []ScoringPoint          `json:"scoringPoints,omitempty"`
	IsRecall        bool                    `json:"isRecall"`
	Verified        bool                    `json:"verified"`
	Status          string                  `json:"status"`
	Source          string                  `json:"source"`
	SourcePageStart int                     `json:"sourcePageStart"`
	SourcePageEnd   int                     `json:"sourcePageEnd"`
	RawBlock        string                  `json:"rawBlock,omitempty"`
}

type PublicSubjectiveItem struct {
	ID           string                  `json:"id"`
	PaperID      string                  `json:"paperId"`
	Year         int                     `json:"year"`
	Season       string                  `json:"season"`
	Subject      string                  `json:"subject"`
	ItemNumber   string                  `json:"itemNumber"`
	ItemType     string                  `json:"itemType"`
	Title        string                  `json:"title"`
	Topic        string                  `json:"topic"`
	Prompt       string                  `json:"prompt"`
	Requirements []SubjectiveRequirement `json:"requirements"`
	IsRecall     bool                    `json:"isRecall"`
	Verified     bool                    `json:"verified"`
	Status       string                  `json:"status"`
	Source       string                  `json:"source"`
}

func (item SubjectiveItem) Public() PublicSubjectiveItem {
	return PublicSubjectiveItem{
		ID: item.ID, PaperID: item.PaperID, Year: item.Year, Season: item.Season,
		Subject: item.Subject, ItemNumber: item.ItemNumber, ItemType: item.ItemType,
		Title: item.Title, Topic: item.Topic, Prompt: item.Prompt, Requirements: item.Requirements,
		IsRecall: item.IsRecall, Verified: item.Verified, Status: item.Status, Source: item.Source,
	}
}

type SubjectiveFilter struct {
	Year    int
	Subject string
	Search  string
}

type SubjectiveDraftInput struct {
	ItemID         string           `json:"-"`
	Answer         SubjectiveAnswer `json:"answer"`
	ElapsedSeconds int              `json:"elapsedSeconds"`
}

type SubjectiveDraft struct {
	ItemID         string           `json:"itemId"`
	UserID         int64            `json:"-"`
	Answer         SubjectiveAnswer `json:"answer"`
	ElapsedSeconds int              `json:"elapsedSeconds"`
	UpdatedAt      time.Time        `json:"updatedAt"`
}

type SubjectiveAttemptInput struct {
	ItemID         string           `json:"-"`
	Answer         SubjectiveAnswer `json:"answer"`
	ElapsedSeconds int              `json:"elapsedSeconds"`
	Rating         string           `json:"rating,omitempty"`
}

type SubjectiveAttempt struct {
	ID              int64            `json:"id"`
	UserID          int64            `json:"-"`
	ItemID          string           `json:"itemId"`
	Answer          SubjectiveAnswer `json:"answer"`
	ReferenceAnswer SubjectiveAnswer `json:"referenceAnswer,omitempty"`
	ScoringPoints   []ScoringPoint   `json:"scoringPoints,omitempty"`
	ElapsedSeconds  int              `json:"elapsedSeconds"`
	Rating          string           `json:"rating,omitempty"`
	SubmittedAt     time.Time        `json:"submittedAt"`
}

type SubjectCatalogEntry struct {
	Subject        string `json:"subject"`
	Kind           string `json:"kind"`
	Years          []int  `json:"years"`
	PublishedCount int    `json:"publishedCount"`
	DraftCount     int    `json:"draftCount"`
}

func ValidateDraftAnswer(item SubjectiveItem, answer SubjectiveAnswer) error {
	if answer.Kind != item.ItemType || answer.Kind != ItemTypeCase && answer.Kind != ItemTypeEssay {
		return ErrInvalidAnswer
	}
	if item.ItemType == ItemTypeCase {
		for key := range answer.Responses {
			found := false
			for _, requirement := range item.Requirements {
				if requirement.ID == key {
					found = true
					break
				}
			}
			if !found {
				return ErrInvalidAnswer
			}
		}
	}
	return nil
}

func IsSubjective(subject string) bool {
	return subject == SubjectCase || subject == SubjectEssay
}

func ValidRating(rating string, required bool) bool {
	if rating == "" {
		return !required
	}
	return rating == "again" || rating == "hard" || rating == "good" || rating == "easy"
}

func ValidateSubmittedAnswer(item SubjectiveItem, answer SubjectiveAnswer) error {
	if err := ValidateDraftAnswer(item, answer); err != nil {
		return err
	}
	if item.ItemType == ItemTypeCase {
		for _, requirement := range item.Requirements {
			if strings.TrimSpace(answer.Responses[requirement.ID]) == "" {
				return ErrInvalidAnswer
			}
		}
		return nil
	}
	if strings.TrimSpace(answer.Title) == "" || strings.TrimSpace(answer.Abstract) == "" || strings.TrimSpace(answer.Body) == "" {
		return ErrInvalidAnswer
	}
	return nil
}
