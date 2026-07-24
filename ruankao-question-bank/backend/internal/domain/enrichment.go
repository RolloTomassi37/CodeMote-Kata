package domain

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"time"
)

const (
	EnrichmentSchemaVersion = 1
	EnrichmentPromptVersion = 6
	EnrichmentStatusReady   = "ready"
	EnrichmentStatusFailed  = "failed"
)

type OptionJudgment struct {
	Key  string `json:"key"`
	Text string `json:"text"`
}

type CodexAnalysisZh struct {
	Focus     string           `json:"考点定位"`
	Options   []OptionJudgment `json:"逐项判断"`
	Approach  string           `json:"解题思路"`
	Pitfalls  string           `json:"易错点"`
	Extension string           `json:"延伸知识"`
}

type TechnicalNoteEn struct {
	Heading string `json:"heading"`
	Body    string `json:"body"`
}

type EnrichmentReference struct {
	Publisher string `json:"publisher"`
	Title     string `json:"title"`
	URL       string `json:"url"`
}

type QuestionEnrichmentContent struct {
	DisplayTopic     string                `json:"displayTopic"`
	RecallCue        string                `json:"recallCue"`
	AnswerSummary    string                `json:"answerSummary"`
	CodexAnalysisZh  CodexAnalysisZh       `json:"codexAnalysisZh"`
	TechnicalNotesEn []TechnicalNoteEn     `json:"technicalNotesEn"`
	EnglishTerms     []string              `json:"englishTerms"`
	References       []EnrichmentReference `json:"references"`
	QualityNote      string                `json:"qualityNote"`
	AnalysisMeta     string                `json:"analysisMeta"`
	DiagramPath      string                `json:"diagramPath,omitempty"`
}

type QuestionEnrichment struct {
	QuestionID    string
	Provider      string
	Model         string
	PromptVersion int
	SchemaVersion int
	SourceHash    string
	Content       QuestionEnrichmentContent
	Status        string
	ErrorMessage  string
	AttemptCount  int
	GeneratedAt   time.Time
}

func QuestionEnrichmentSourceHash(question Question) (string, error) {
	payload := struct {
		ID          string            `json:"id"`
		Topic       string            `json:"topic"`
		Status      string            `json:"status"`
		Verified    bool              `json:"verified"`
		Stem        string            `json:"stem"`
		Options     map[string]string `json:"options"`
		Answer      string            `json:"answer"`
		Analysis    string            `json:"analysis"`
		KnowledgeZh string            `json:"knowledgeZh"`
		KnowledgeEn string            `json:"knowledgeEn"`
	}{
		ID: question.ID, Topic: question.Topic, Status: question.Status,
		Verified: question.Verified, Stem: question.Stem, Options: question.Options,
		Answer: question.Answer, Analysis: question.Analysis,
		KnowledgeZh: question.KnowledgeZh, KnowledgeEn: question.KnowledgeEn,
	}
	encoded, err := json.Marshal(payload)
	if err != nil {
		return "", err
	}
	sum := sha256.Sum256(encoded)
	return hex.EncodeToString(sum[:]), nil
}
