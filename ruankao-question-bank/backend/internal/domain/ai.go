package domain

import (
	"context"
	"time"
)

const (
	AIProviderDeepSeek = "deepseek"
	AIPromptVersion    = 1
)

type AIExplanation struct {
	QuestionID    string    `json:"questionId"`
	Provider      string    `json:"provider"`
	Model         string    `json:"model"`
	PromptVersion int       `json:"promptVersion"`
	Content       string    `json:"content"`
	Cached        bool      `json:"cached"`
	GeneratedAt   time.Time `json:"generatedAt"`
}

type AIExplainer interface {
	Model() string
	Explain(context.Context, Question) (string, error)
}
