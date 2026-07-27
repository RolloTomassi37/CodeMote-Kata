package httpapi_test

import (
	"bytes"
	"encoding/json"
	"io"
	"log/slog"
	"net/http"
	"net/http/cookiejar"
	"net/http/httptest"
	"strconv"
	"testing"

	"ruankao-question-bank/backend/internal/domain"
	"ruankao-question-bank/backend/internal/httpapi"
	"ruankao-question-bank/backend/internal/store/memory"
)

func TestAccountAuthenticationAndFavoriteIsolation(t *testing.T) {
	store := memory.New([]domain.Question{{
		ID: "q1", Year: 2025, Season: "下半年", Subject: "综合知识", Topic: "软件架构",
		Stem: "测试题", Options: map[string]string{"A": "甲", "B": "乙"}, Answer: "A",
	}})
	server := httptest.NewServer(httpapi.New(store, slog.New(slog.NewTextHandler(io.Discard, nil)), "http://localhost:5173"))
	defer server.Close()

	anonymous := &http.Client{}
	response := doJSON(t, anonymous, http.MethodPut, server.URL+"/api/v1/questions/q1/favorite", map[string]bool{"favorite": true})
	assertStatus(t, response, http.StatusUnauthorized)
	response.Body.Close()
	response = doJSON(t, anonymous, http.MethodPost, server.URL+"/api/v1/questions/q1/attempts", map[string]string{"selected": "A"})
	assertStatus(t, response, http.StatusUnauthorized)
	response.Body.Close()
	for _, path := range []string{"/api/v1/questions", "/api/v1/catalog", "/api/v1/versions", "/api/v1/practice/meta"} {
		response = doJSON(t, anonymous, http.MethodGet, server.URL+path, nil)
		assertStatus(t, response, http.StatusUnauthorized)
		if cacheControl := response.Header.Get("Cache-Control"); cacheControl != "private, no-store" {
			t.Fatalf("protected response %s has unsafe cache policy %q", path, cacheControl)
		}
		response.Body.Close()
	}

	first := clientWithCookies(t)
	response = doJSON(t, first, http.MethodPost, server.URL+"/api/v1/auth/register", map[string]string{
		"username": "architect.one",
		"password": "correct-horse-battery",
	})
	assertStatus(t, response, http.StatusCreated)
	cookies := response.Cookies()
	if len(cookies) != 1 || !cookies[0].HttpOnly || cookies[0].SameSite != http.SameSiteLaxMode {
		t.Fatalf("session cookie is missing secure browser attributes: %#v", cookies)
	}
	var registered struct {
		User domain.User `json:"user"`
	}
	decodeResponse(t, response, &registered)
	if registered.User.Username != "architect.one" {
		t.Fatalf("unexpected registered user: %#v", registered.User)
	}

	response = doJSON(t, first, http.MethodPut, server.URL+"/api/v1/questions/q1/favorite", map[string]bool{"favorite": true})
	assertStatus(t, response, http.StatusOK)
	response.Body.Close()
	assertQuestionFavorite(t, first, server.URL, true, 1)
	assertFavoriteStats(t, first, server.URL, 1)
	response = doJSON(t, first, http.MethodPost, server.URL+"/api/v1/questions/q1/attempts", map[string]string{"selected": "A"})
	assertStatus(t, response, http.StatusCreated)
	var firstAttempt domain.AttemptResult
	decodeResponse(t, response, &firstAttempt)
	assertLearningStats(t, first, server.URL, 1, 1)

	second := clientWithCookies(t)
	response = doJSON(t, second, http.MethodPost, server.URL+"/api/v1/auth/register", map[string]string{
		"username": "architect.two",
		"password": "another-secure-password",
	})
	assertStatus(t, response, http.StatusCreated)
	response.Body.Close()
	assertQuestionFavorite(t, second, server.URL, false, 0)
	assertFavoriteStats(t, second, server.URL, 0)
	assertLearningStats(t, second, server.URL, 0, 0)
	response = doJSON(t, second, http.MethodPut, server.URL+"/api/v1/attempts/"+strconv.FormatInt(firstAttempt.ID, 10)+"/rating", map[string]string{"rating": "easy"})
	assertStatus(t, response, http.StatusNotFound)
	response.Body.Close()

	response = doJSON(t, second, http.MethodPost, server.URL+"/api/v1/auth/logout", map[string]any{})
	assertStatus(t, response, http.StatusOK)
	response.Body.Close()
	response = doJSON(t, second, http.MethodGet, server.URL+"/api/v1/auth/me", nil)
	assertStatus(t, response, http.StatusUnauthorized)
	response.Body.Close()

	response = doJSON(t, anonymous, http.MethodPost, server.URL+"/api/v1/auth/login", map[string]string{
		"username": "architect.one",
		"password": "wrong-password",
	})
	assertStatus(t, response, http.StatusUnauthorized)
	response.Body.Close()
}

func TestUntrustedOriginDoesNotReceiveCORSPermission(t *testing.T) {
	store := memory.New(nil)
	handler := httpapi.New(store, slog.New(slog.NewTextHandler(io.Discard, nil)), "http://localhost:5173")
	request := httptest.NewRequest(http.MethodPost, "/api/v1/auth/logout", bytes.NewBufferString("{}"))
	request.Header.Set("Content-Type", "application/json")
	request.Header.Set("Origin", "https://untrusted.example")
	response := httptest.NewRecorder()
	handler.ServeHTTP(response, request)
	if response.Code != http.StatusOK {
		t.Fatalf("expected request to reach the API, got %d", response.Code)
	}
	if origin := response.Header().Get("Access-Control-Allow-Origin"); origin != "" {
		t.Fatalf("unexpected CORS permission for untrusted origin: %s", origin)
	}
}

func clientWithCookies(t *testing.T) *http.Client {
	t.Helper()
	jar, err := cookiejar.New(nil)
	if err != nil {
		t.Fatal(err)
	}
	return &http.Client{Jar: jar}
}

func registerTestUser(t *testing.T, serverURL, username string) *http.Client {
	t.Helper()
	client := clientWithCookies(t)
	response := doJSON(t, client, http.MethodPost, serverURL+"/api/v1/auth/register", map[string]string{
		"username": username,
		"password": "test-password-2026",
	})
	assertStatus(t, response, http.StatusCreated)
	response.Body.Close()
	return client
}

func doJSON(t *testing.T, client *http.Client, method, url string, body any) *http.Response {
	t.Helper()
	var reader io.Reader
	if body != nil {
		data, err := json.Marshal(body)
		if err != nil {
			t.Fatal(err)
		}
		reader = bytes.NewReader(data)
	}
	request, err := http.NewRequest(method, url, reader)
	if err != nil {
		t.Fatal(err)
	}
	if body != nil {
		request.Header.Set("Content-Type", "application/json")
	}
	response, err := client.Do(request)
	if err != nil {
		t.Fatal(err)
	}
	return response
}

func assertQuestionFavorite(t *testing.T, client *http.Client, serverURL string, expected bool, favoriteTotal int) {
	t.Helper()
	response := doJSON(t, client, http.MethodGet, serverURL+"/api/v1/questions", nil)
	assertStatus(t, response, http.StatusOK)
	var list struct {
		Items []domain.PublicQuestion `json:"items"`
	}
	decodeResponse(t, response, &list)
	if len(list.Items) != 1 || list.Items[0].Favorite != expected {
		t.Fatalf("unexpected question favorite state: %#v", list.Items)
	}

	response = doJSON(t, client, http.MethodGet, serverURL+"/api/v1/questions?favorite=true", nil)
	assertStatus(t, response, http.StatusOK)
	var favorites struct {
		Total int `json:"total"`
	}
	decodeResponse(t, response, &favorites)
	if favorites.Total != favoriteTotal {
		t.Fatalf("expected %d favorite questions, got %d", favoriteTotal, favorites.Total)
	}
}

func assertFavoriteStats(t *testing.T, client *http.Client, serverURL string, expected int) {
	t.Helper()
	response := doJSON(t, client, http.MethodGet, serverURL+"/api/v1/stats", nil)
	assertStatus(t, response, http.StatusOK)
	var stats domain.Stats
	decodeResponse(t, response, &stats)
	if stats.Favorites != expected {
		t.Fatalf("expected %d favorites, got %d", expected, stats.Favorites)
	}
}

func assertLearningStats(t *testing.T, client *http.Client, serverURL string, answered, correct int) {
	t.Helper()
	response := doJSON(t, client, http.MethodGet, serverURL+"/api/v1/stats", nil)
	assertStatus(t, response, http.StatusOK)
	var stats domain.Stats
	decodeResponse(t, response, &stats)
	if stats.Answered != answered || stats.Correct != correct {
		t.Fatalf("expected learning stats answered=%d correct=%d, got %#v", answered, correct, stats)
	}
}

func assertStatus(t *testing.T, response *http.Response, expected int) {
	t.Helper()
	if response.StatusCode != expected {
		body, _ := io.ReadAll(response.Body)
		response.Body.Close()
		t.Fatalf("expected status %d, got %d: %s", expected, response.StatusCode, body)
	}
}

func decodeResponse(t *testing.T, response *http.Response, target any) {
	t.Helper()
	defer response.Body.Close()
	if err := json.NewDecoder(response.Body).Decode(target); err != nil {
		t.Fatal(err)
	}
}
