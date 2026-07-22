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

func newSubjectiveServer(t *testing.T) *httptest.Server {
	t.Helper()
	papers := []domain.Paper{{
		ID: "paper-case", SourceID: "source-case", Year: 2022, Season: "下半年",
		Subject: domain.SubjectCase, Title: "案例分析", Status: domain.StatusPublished,
	}}
	items := []domain.SubjectiveItem{{
		ID: "case-1", PaperID: "paper-case", Year: 2022, Season: "下半年",
		Subject: domain.SubjectCase, ItemNumber: "试题一", ItemType: domain.ItemTypeCase,
		Title: "架构评估", Prompt: "阅读材料。", Status: domain.StatusPublished,
		Requirements: []domain.SubjectiveRequirement{
			{ID: "q1", Label: "问题 1", Prompt: "选择架构风格。", MaxScore: 10},
			{ID: "q2", Label: "问题 2", Prompt: "说明理由。", MaxScore: 15},
		},
		ReferenceAnswer: domain.SubjectiveAnswer{Kind: domain.ItemTypeCase, Responses: map[string]string{
			"q1": "仓库风格", "q2": "便于共享数据。",
		}},
		ScoringPoints: []domain.ScoringPoint{{RequirementID: "q1", Text: "答出仓库风格", Score: 10}},
	}}
	store := memory.NewWithSubjective([]domain.Question{{
		ID: "q1", Year: 2025, Subject: domain.SubjectKnowledge, Status: "已校验",
	}}, papers, items)
	return httptest.NewServer(httpapi.New(store, slog.New(slog.NewTextHandler(io.Discard, nil)), ""))
}

func TestSubjectivePracticeFlow(t *testing.T) {
	server := newSubjectiveServer(t)
	defer server.Close()

	response, err := http.Get(server.URL + "/api/v1/catalog")
	if err != nil {
		t.Fatal(err)
	}
	defer response.Body.Close()
	if response.StatusCode != http.StatusOK {
		t.Fatalf("catalog status = %d, want 200", response.StatusCode)
	}
	var catalog struct {
		Subjects []domain.SubjectCatalogEntry `json:"subjects"`
	}
	if err := json.NewDecoder(response.Body).Decode(&catalog); err != nil {
		t.Fatal(err)
	}
	if len(catalog.Subjects) != 3 || catalog.Subjects[0].Subject != domain.SubjectKnowledge || catalog.Subjects[1].Subject != domain.SubjectCase || catalog.Subjects[2].Subject != domain.SubjectEssay {
		t.Fatalf("unexpected catalog: %#v", catalog.Subjects)
	}

	response, err = http.Get(server.URL + "/api/v1/subjective-items?subject=" + domain.SubjectCase + "&year=2022")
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
		t.Fatalf("subjective list length = %d, want 1", len(list.Items))
	}
	if _, exposed := list.Items[0]["referenceAnswer"]; exposed {
		t.Fatal("subjective list exposed referenceAnswer")
	}
	if _, exposed := list.Items[0]["scoringPoints"]; exposed {
		t.Fatal("subjective list exposed scoringPoints")
	}

	response, err = http.Get(server.URL + "/api/v1/subjective-items/case-1/draft")
	if err != nil {
		t.Fatal(err)
	}
	defer response.Body.Close()
	var emptyDraft struct {
		Draft *domain.SubjectiveDraft `json:"draft"`
	}
	if err := json.NewDecoder(response.Body).Decode(&emptyDraft); err != nil {
		t.Fatal(err)
	}
	if emptyDraft.Draft != nil {
		t.Fatalf("expected no draft, got %#v", emptyDraft.Draft)
	}

	request, err := http.NewRequest(http.MethodPut, server.URL+"/api/v1/subjective-items/case-1/draft", strings.NewReader(`{"answer":{"kind":"case","responses":{"q1":"仓库风格"}},"elapsedSeconds":30}`))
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
		t.Fatalf("draft status = %d, want 200", response.StatusCode)
	}

	response, err = http.Post(server.URL+"/api/v1/subjective-items/case-1/attempts", "application/json", strings.NewReader(`{"answer":{"kind":"case","responses":{"q1":"仓库风格"}},"elapsedSeconds":40}`))
	if err != nil {
		t.Fatal(err)
	}
	response.Body.Close()
	if response.StatusCode != http.StatusBadRequest {
		t.Fatalf("incomplete submission status = %d, want 400", response.StatusCode)
	}

	response, err = http.Post(server.URL+"/api/v1/subjective-items/case-1/attempts", "application/json", strings.NewReader(`{"answer":{"kind":"case","responses":{"q1":"仓库风格","q2":"便于共享数据。"}},"elapsedSeconds":120}`))
	if err != nil {
		t.Fatal(err)
	}
	defer response.Body.Close()
	if response.StatusCode != http.StatusCreated {
		t.Fatalf("submission status = %d, want 201", response.StatusCode)
	}
	var attempt domain.SubjectiveAttempt
	if err := json.NewDecoder(response.Body).Decode(&attempt); err != nil {
		t.Fatal(err)
	}
	if attempt.ID == 0 || attempt.ReferenceAnswer.Responses["q1"] == "" || len(attempt.ScoringPoints) == 0 {
		t.Fatalf("submission missing comparison data: %#v", attempt)
	}

	response, err = http.Get(server.URL + "/api/v1/subjective-items/case-1/attempts")
	if err != nil {
		t.Fatal(err)
	}
	defer response.Body.Close()
	var history struct {
		Items []domain.SubjectiveAttempt `json:"items"`
	}
	if err := json.NewDecoder(response.Body).Decode(&history); err != nil {
		t.Fatal(err)
	}
	if len(history.Items) != 1 || history.Items[0].Answer.Responses["q2"] == "" {
		t.Fatalf("unexpected history: %#v", history.Items)
	}

	request, err = http.NewRequest(http.MethodPut, server.URL+"/api/v1/subjective-attempts/1/rating", strings.NewReader(`{"rating":"good"}`))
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
		t.Fatalf("rating status = %d, want 200", response.StatusCode)
	}
}

func TestSubjectiveDraftRejectsUnknownFields(t *testing.T) {
	server := newSubjectiveServer(t)
	defer server.Close()
	request, err := http.NewRequest(http.MethodPut, server.URL+"/api/v1/subjective-items/case-1/draft", strings.NewReader(`{"answer":{"kind":"case"},"unknown":true}`))
	if err != nil {
		t.Fatal(err)
	}
	request.Header.Set("Content-Type", "application/json")
	response, err := http.DefaultClient.Do(request)
	if err != nil {
		t.Fatal(err)
	}
	defer response.Body.Close()
	if response.StatusCode != http.StatusBadRequest {
		t.Fatalf("status = %d, want 400", response.StatusCode)
	}
}
