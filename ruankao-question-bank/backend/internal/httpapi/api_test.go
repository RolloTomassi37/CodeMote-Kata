package httpapi_test

import (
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

func TestQuestionFlow(t *testing.T) {
	store := memory.New([]domain.Question{{
		ID: "q1", Year: 2025, Season: "下半年", Subject: "综合知识", Topic: "软件架构",
		Stem: "CBAM 关注什么？", Options: map[string]string{"A": "成本", "B": "投资回报"},
		Answer: "B", Analysis: "CBAM 用于成本收益分析。", KnowledgeZh: "中文知识点",
		KnowledgeEn: "English knowledge note.", Source: "测试来源",
	}})
	server := httptest.NewServer(httpapi.New(store, slog.New(slog.NewTextHandler(io.Discard, nil)), "http://localhost:5173"))
	defer server.Close()

	response, err := http.Get(server.URL + "/api/v1/questions?year=2025")
	if err != nil {
		t.Fatal(err)
	}
	defer response.Body.Close()
	var list struct {
		Items []map[string]any `json:"items"`
	}
	if err := json.NewDecoder(response.Body).Decode(&list); err != nil {
		t.Fatal(err)
	}
	if len(list.Items) != 1 {
		t.Fatalf("expected one question, got %d", len(list.Items))
	}
	if _, exposed := list.Items[0]["answer"]; exposed {
		t.Fatal("question list must not expose answer")
	}
	if _, exposed := list.Items[0]["knowledgeZh"]; exposed {
		t.Fatal("question list must not expose knowledge notes")
	}

	response, err = http.Post(server.URL+"/api/v1/questions/q1/attempts", "application/json", strings.NewReader(`{"selected":"B","rating":"good"}`))
	if err != nil {
		t.Fatal(err)
	}
	defer response.Body.Close()
	var attempt domain.AttemptResult
	if err := json.NewDecoder(response.Body).Decode(&attempt); err != nil {
		t.Fatal(err)
	}
	if !attempt.Correct || attempt.Answer != "B" {
		t.Fatalf("unexpected attempt result: %#v", attempt)
	}
	if attempt.KnowledgeZh != "中文知识点" || attempt.KnowledgeEn != "English knowledge note." {
		t.Fatalf("attempt result is missing bilingual knowledge notes: %#v", attempt)
	}
	request, err := http.NewRequest(http.MethodPut, server.URL+"/api/v1/attempts/1/rating", strings.NewReader(`{"rating":"easy"}`))
	if err != nil {
		t.Fatal(err)
	}
	request.Header.Set("Content-Type", "application/json")
	response, err = http.DefaultClient.Do(request)
	if err != nil {
		t.Fatal(err)
	}
	defer response.Body.Close()
	if response.StatusCode != http.StatusOK {
		t.Fatalf("unexpected rating status: %d", response.StatusCode)
	}
}
