package httpapi_test

import (
	"context"
	"encoding/json"
	"io"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	"ruankao-question-bank/backend/internal/domain"
	"ruankao-question-bank/backend/internal/httpapi"
	"ruankao-question-bank/backend/internal/store/memory"
)

type fakeExplainer struct {
	calls int
}

func (f *fakeExplainer) Model() string { return "deepseek-v4-flash" }

func (f *fakeExplainer) Explain(_ context.Context, question domain.Question) (string, error) {
	f.calls++
	return "AI 解析：" + question.Stem, nil
}

func TestAIExplanationCachesAndSupportsRefresh(t *testing.T) {
	store := memory.New([]domain.Question{{
		ID: "q1", Stem: "CBAM 主要关注什么？", Options: map[string]string{"A": "成本收益"}, Answer: "A",
	}})
	explainer := &fakeExplainer{}
	server := httptest.NewServer(httpapi.NewWithExplainer(
		store, explainer, slog.New(slog.NewTextHandler(io.Discard, nil)), "",
	))
	defer server.Close()

	first := requestAIExplanation(t, server.URL, false)
	if first.Content != "AI 解析：CBAM 主要关注什么？" || first.Cached {
		t.Fatalf("first response = %#v", first)
	}
	second := requestAIExplanation(t, server.URL, false)
	if !second.Cached || explainer.calls != 1 {
		t.Fatalf("cached response = %#v, calls = %d", second, explainer.calls)
	}
	refreshed := requestAIExplanation(t, server.URL, true)
	if refreshed.Cached || explainer.calls != 2 {
		t.Fatalf("refreshed response = %#v, calls = %d", refreshed, explainer.calls)
	}
}

func TestAIExplanationReturnsServiceUnavailableWhenNotConfigured(t *testing.T) {
	store := memory.New([]domain.Question{{
		ID: "q1", Stem: "test", Options: map[string]string{"A": "one"}, Answer: "A",
	}})
	server := httptest.NewServer(httpapi.NewWithExplainer(
		store, nil, slog.New(slog.NewTextHandler(io.Discard, nil)), "",
	))
	defer server.Close()

	response, err := http.Post(
		server.URL+"/api/v1/questions/q1/ai-explanation",
		"application/json",
		strings.NewReader(`{"refresh":false}`),
	)
	if err != nil {
		t.Fatal(err)
	}
	defer response.Body.Close()
	if response.StatusCode != http.StatusServiceUnavailable {
		t.Fatalf("status = %d", response.StatusCode)
	}
}

func requestAIExplanation(t *testing.T, baseURL string, refresh bool) domain.AIExplanation {
	t.Helper()
	body := `{"refresh":false}`
	if refresh {
		body = `{"refresh":true}`
	}
	response, err := http.Post(
		baseURL+"/api/v1/questions/q1/ai-explanation",
		"application/json",
		strings.NewReader(body),
	)
	if err != nil {
		t.Fatal(err)
	}
	defer response.Body.Close()
	if response.StatusCode != http.StatusOK {
		t.Fatalf("status = %d", response.StatusCode)
	}
	var result domain.AIExplanation
	if err := json.NewDecoder(response.Body).Decode(&result); err != nil {
		t.Fatal(err)
	}
	return result
}
