package httpapi_test

import (
	"encoding/json"
	"io"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"strconv"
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
	client := registerTestUser(t, server.URL, "subjective.flow")

	response := doJSON(t, client, http.MethodGet, server.URL+"/api/v1/catalog", nil)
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

	response = doJSON(t, client, http.MethodGet, server.URL+"/api/v1/subjective-items?subject="+domain.SubjectCase+"&year=2022", nil)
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

	response = doJSON(t, client, http.MethodGet, server.URL+"/api/v1/subjective-items/case-1/draft", nil)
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

	response = doJSON(t, client, http.MethodPut, server.URL+"/api/v1/subjective-items/case-1/draft", map[string]any{
		"answer":         domain.SubjectiveAnswer{Kind: domain.ItemTypeCase, Responses: map[string]string{"q1": "仓库风格"}},
		"elapsedSeconds": 30,
	})
	defer response.Body.Close()
	if response.StatusCode != http.StatusOK {
		t.Fatalf("draft status = %d, want 200", response.StatusCode)
	}

	response = doJSON(t, client, http.MethodPost, server.URL+"/api/v1/subjective-items/case-1/attempts", map[string]any{
		"answer":         domain.SubjectiveAnswer{Kind: domain.ItemTypeCase, Responses: map[string]string{"q1": "仓库风格"}},
		"elapsedSeconds": 40,
	})
	response.Body.Close()
	if response.StatusCode != http.StatusBadRequest {
		t.Fatalf("incomplete submission status = %d, want 400", response.StatusCode)
	}

	response = doJSON(t, client, http.MethodPost, server.URL+"/api/v1/subjective-items/case-1/attempts", map[string]any{
		"answer":         domain.SubjectiveAnswer{Kind: domain.ItemTypeCase, Responses: map[string]string{"q1": "仓库风格", "q2": "便于共享数据。"}},
		"elapsedSeconds": 120,
	})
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

	response = doJSON(t, client, http.MethodGet, server.URL+"/api/v1/subjective-items/case-1/attempts", nil)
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

	response = doJSON(t, client, http.MethodPut, server.URL+"/api/v1/subjective-attempts/1/rating", map[string]string{"rating": "good"})
	defer response.Body.Close()
	if response.StatusCode != http.StatusOK {
		t.Fatalf("rating status = %d, want 200", response.StatusCode)
	}
}

func TestSubjectiveDraftRejectsUnknownFields(t *testing.T) {
	server := newSubjectiveServer(t)
	defer server.Close()
	client := registerTestUser(t, server.URL, "subjective.strict")
	response := doJSON(t, client, http.MethodPut, server.URL+"/api/v1/subjective-items/case-1/draft", map[string]any{
		"answer":  domain.SubjectiveAnswer{Kind: domain.ItemTypeCase},
		"unknown": true,
	})
	defer response.Body.Close()
	if response.StatusCode != http.StatusBadRequest {
		t.Fatalf("status = %d, want 400", response.StatusCode)
	}
}

func TestSubjectiveLearningRecordsAreAccountIsolated(t *testing.T) {
	server := newSubjectiveServer(t)
	defer server.Close()
	first := registerTestUser(t, server.URL, "subjective.first")
	second := registerTestUser(t, server.URL, "subjective.second")

	firstDraft := map[string]any{
		"answer":         domain.SubjectiveAnswer{Kind: domain.ItemTypeCase, Responses: map[string]string{"q1": "第一个账号的草稿"}},
		"elapsedSeconds": 25,
	}
	response := doJSON(t, first, http.MethodPut, server.URL+"/api/v1/subjective-items/case-1/draft", firstDraft)
	assertStatus(t, response, http.StatusOK)
	response.Body.Close()

	response = doJSON(t, second, http.MethodGet, server.URL+"/api/v1/subjective-items/case-1/draft", nil)
	assertStatus(t, response, http.StatusOK)
	var draft struct {
		Draft *domain.SubjectiveDraft `json:"draft"`
	}
	decodeResponse(t, response, &draft)
	if draft.Draft != nil {
		t.Fatalf("second account can see first account draft: %#v", draft.Draft)
	}

	response = doJSON(t, first, http.MethodPost, server.URL+"/api/v1/subjective-items/case-1/attempts", map[string]any{
		"answer": domain.SubjectiveAnswer{Kind: domain.ItemTypeCase, Responses: map[string]string{
			"q1": "仓库风格",
			"q2": "便于共享数据。",
		}},
		"elapsedSeconds": 120,
	})
	assertStatus(t, response, http.StatusCreated)
	var attempt domain.SubjectiveAttempt
	decodeResponse(t, response, &attempt)

	response = doJSON(t, second, http.MethodGet, server.URL+"/api/v1/subjective-items/case-1/attempts", nil)
	assertStatus(t, response, http.StatusOK)
	var history struct {
		Items []domain.SubjectiveAttempt `json:"items"`
	}
	decodeResponse(t, response, &history)
	if len(history.Items) != 0 {
		t.Fatalf("second account can see first account history: %#v", history.Items)
	}

	response = doJSON(t, second, http.MethodPut, server.URL+"/api/v1/subjective-attempts/"+strconv.FormatInt(attempt.ID, 10)+"/rating", map[string]string{"rating": "easy"})
	assertStatus(t, response, http.StatusNotFound)
	response.Body.Close()
}
