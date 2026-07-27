package httpapi

import (
	"errors"
	"net/http"
	"strings"
	"time"

	"ruankao-question-bank/backend/internal/domain"
)

func (a *API) aiExplanation(w http.ResponseWriter, r *http.Request) {
	if _, ok := requireUser(w, r, "请先登录后生成 AI 题目解析"); !ok {
		return
	}
	var input struct {
		Refresh bool `json:"refresh"`
	}
	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, "请求内容格式不正确")
		return
	}
	if a.explainer == nil {
		writeError(w, http.StatusServiceUnavailable, "AI 解析尚未配置")
		return
	}

	questionID := strings.TrimSpace(r.PathValue("id"))
	if questionID == "" {
		writeError(w, http.StatusBadRequest, "题目标识不能为空")
		return
	}
	if !input.Refresh {
		explanation, err := a.cachedAIExplanation(r, questionID)
		if err == nil {
			writeJSON(w, http.StatusOK, explanation)
			return
		}
		if !errors.Is(err, domain.ErrNotFound) {
			a.internalError(w, r, err)
			return
		}
	}

	a.aiMu.Lock()
	defer a.aiMu.Unlock()
	if !input.Refresh {
		explanation, err := a.cachedAIExplanation(r, questionID)
		if err == nil {
			writeJSON(w, http.StatusOK, explanation)
			return
		}
		if !errors.Is(err, domain.ErrNotFound) {
			a.internalError(w, r, err)
			return
		}
	}

	question, err := a.store.GetQuestion(r.Context(), questionID)
	if errors.Is(err, domain.ErrNotFound) {
		writeError(w, http.StatusNotFound, "题目不存在")
		return
	}
	if err != nil {
		a.internalError(w, r, err)
		return
	}
	content, err := a.explainer.Explain(r.Context(), question)
	if err != nil {
		a.logger.Warn("AI explanation failed", "question_id", questionID, "model", a.explainer.Model(), "error", err)
		writeError(w, http.StatusBadGateway, "AI 解析服务暂时不可用，请稍后重试")
		return
	}
	explanation := domain.AIExplanation{
		QuestionID: question.ID, Provider: domain.AIProviderDeepSeek,
		Model: a.explainer.Model(), PromptVersion: domain.AIPromptVersion,
		Content: content, Cached: false, GeneratedAt: time.Now(),
	}
	if err := a.store.SaveAIExplanation(r.Context(), explanation); err != nil {
		a.logger.Warn("cache AI explanation", "question_id", questionID, "model", a.explainer.Model(), "error", err)
	}
	writeJSON(w, http.StatusOK, explanation)
}

func (a *API) cachedAIExplanation(r *http.Request, questionID string) (domain.AIExplanation, error) {
	return a.store.GetAIExplanation(
		r.Context(),
		questionID,
		domain.AIProviderDeepSeek,
		a.explainer.Model(),
		domain.AIPromptVersion,
	)
}
