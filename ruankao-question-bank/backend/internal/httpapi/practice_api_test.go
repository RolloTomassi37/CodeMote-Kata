package httpapi_test

import (
	"fmt"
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

func newPracticeServer(t *testing.T) *httptest.Server {
	t.Helper()
	questions := make([]domain.Question, 80)
	for index := range questions {
		questions[index] = domain.Question{
			ID: fmt.Sprintf("practice-%03d", index), Year: 2009 + index%16,
			Season: "上半年", Subject: domain.SubjectKnowledge,
			Number: strconv.Itoa(index + 1), Topic: fmt.Sprintf("考点-%d", index%5),
			Stem: "测试题目", Options: map[string]string{"A": "正确", "B": "错误"},
			Answer: "A", Status: "已校验",
		}
	}
	store := memory.New(questions)
	return httptest.NewServer(httpapi.New(store, slog.New(slog.NewTextHandler(io.Discard, nil)), ""))
}

func TestPracticeSessionPersistsOrderProgressAndAttempt(t *testing.T) {
	server := newPracticeServer(t)
	defer server.Close()
	client := registerTestUser(t, server.URL, "practice.owner")

	response := doJSON(t, client, http.MethodGet, server.URL+"/api/v1/practice-sessions/active", nil)
	assertStatus(t, response, http.StatusOK)
	var empty struct {
		Session *domain.PracticeSession `json:"session"`
	}
	decodeResponse(t, response, &empty)
	if empty.Session != nil {
		t.Fatal("new account should not have an active practice session")
	}

	response = doJSON(t, client, http.MethodPost, server.URL+"/api/v1/practice-sessions", domain.PracticeCriteria{
		Mode: domain.PracticeModeDefault, Profile: domain.PracticeProfileBalanced,
	})
	assertStatus(t, response, http.StatusCreated)
	var created domain.PracticeSession
	decodeResponse(t, response, &created)
	if len(created.Items) != domain.PracticeQuestionCount {
		t.Fatalf("created %d items", len(created.Items))
	}
	questionID := created.Items[7].Question.ID

	response = doJSON(t, client, http.MethodPatch, server.URL+"/api/v1/practice-sessions/"+strconv.FormatInt(created.ID, 10), map[string]int{"currentIndex": 7})
	assertStatus(t, response, http.StatusOK)
	response.Body.Close()
	response = doJSON(t, client, http.MethodPost, server.URL+"/api/v1/questions/"+questionID+"/attempts", map[string]any{
		"selected": "A", "sessionId": created.ID,
	})
	assertStatus(t, response, http.StatusCreated)
	response.Body.Close()

	response = doJSON(t, client, http.MethodGet, server.URL+"/api/v1/practice-sessions/active", nil)
	assertStatus(t, response, http.StatusOK)
	var loaded struct {
		Session domain.PracticeSession `json:"session"`
	}
	decodeResponse(t, response, &loaded)
	if loaded.Session.CurrentIndex != 7 || loaded.Session.Items[7].Question.ID != questionID {
		t.Fatalf("session order or index was not restored: %#v", loaded.Session)
	}
	if loaded.Session.Items[7].SessionAttempt == nil || !loaded.Session.Items[7].SessionAttempt.Correct {
		t.Fatalf("session attempt was not restored: %#v", loaded.Session.Items[7])
	}
}

func TestPracticeSessionIsAccountIsolated(t *testing.T) {
	server := newPracticeServer(t)
	defer server.Close()
	first := registerTestUser(t, server.URL, "practice.first")
	second := registerTestUser(t, server.URL, "practice.second")

	response := doJSON(t, first, http.MethodPost, server.URL+"/api/v1/practice-sessions", domain.PracticeCriteria{})
	assertStatus(t, response, http.StatusCreated)
	response.Body.Close()

	response = doJSON(t, second, http.MethodGet, server.URL+"/api/v1/practice-sessions/active", nil)
	assertStatus(t, response, http.StatusOK)
	var loaded struct {
		Session *domain.PracticeSession `json:"session"`
	}
	decodeResponse(t, response, &loaded)
	if loaded.Session != nil {
		t.Fatal("second account can see the first account practice session")
	}
}
