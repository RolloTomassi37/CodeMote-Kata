package httpapi

import (
	"encoding/json"
	"errors"
	"io"
	"log/slog"
	"net/http"
	"sort"
	"strconv"
	"strings"
	"sync"

	"ruankao-question-bank/backend/internal/domain"
)

type API struct {
	store          domain.Store
	logger         *slog.Logger
	allowedOrigins map[string]bool
	explainer      domain.AIExplainer
	aiMu           sync.Mutex
	auth           AuthOptions
}

func New(store domain.Store, logger *slog.Logger, origins string) http.Handler {
	return NewWithExplainer(store, nil, logger, origins)
}

func NewWithExplainer(store domain.Store, explainer domain.AIExplainer, logger *slog.Logger, origins string) http.Handler {
	return NewWithOptions(store, explainer, logger, origins, AuthOptions{})
}

func NewWithOptions(
	store domain.Store,
	explainer domain.AIExplainer,
	logger *slog.Logger,
	origins string,
	auth AuthOptions,
) http.Handler {
	api := &API{
		store: store, explainer: explainer, logger: logger,
		allowedOrigins: make(map[string]bool),
		auth:           auth.withDefaults(),
	}
	for _, origin := range strings.Split(origins, ",") {
		if value := strings.TrimSpace(origin); value != "" {
			api.allowedOrigins[value] = true
		}
	}
	mux := http.NewServeMux()
	mux.HandleFunc("GET /api/v1/health", api.health)
	mux.HandleFunc("POST /api/v1/auth/register", api.register)
	mux.HandleFunc("POST /api/v1/auth/login", api.login)
	mux.HandleFunc("POST /api/v1/auth/logout", api.logout)
	mux.HandleFunc("GET /api/v1/auth/me", api.me)
	mux.HandleFunc("GET /api/v1/questions", api.listQuestions)
	mux.HandleFunc("GET /api/v1/meta", api.meta)
	mux.HandleFunc("GET /api/v1/practice/meta", api.practiceMeta)
	mux.HandleFunc("GET /api/v1/practice-sessions/active", api.activePracticeSession)
	mux.HandleFunc("POST /api/v1/practice-sessions", api.createPracticeSession)
	mux.HandleFunc("PATCH /api/v1/practice-sessions/{id}", api.updatePracticeSession)
	mux.HandleFunc("POST /api/v1/questions/{id}/attempts", api.saveAttempt)
	mux.HandleFunc("POST /api/v1/questions/{id}/ai-explanation", api.aiExplanation)
	mux.HandleFunc("PUT /api/v1/attempts/{id}/rating", api.updateAttemptRating)
	mux.HandleFunc("PUT /api/v1/questions/{id}/favorite", api.setFavorite)
	mux.HandleFunc("GET /api/v1/stats", api.stats)
	mux.HandleFunc("GET /api/v1/versions", api.versions)
	mux.HandleFunc("GET /api/v1/catalog", api.catalog)
	mux.HandleFunc("GET /api/v1/subjective-items", api.listSubjectiveItems)
	mux.HandleFunc("GET /api/v1/subjective-items/{id}/draft", api.getSubjectiveDraft)
	mux.HandleFunc("PUT /api/v1/subjective-items/{id}/draft", api.saveSubjectiveDraft)
	mux.HandleFunc("GET /api/v1/subjective-items/{id}/attempts", api.listSubjectiveAttempts)
	mux.HandleFunc("POST /api/v1/subjective-items/{id}/attempts", api.submitSubjectiveAttempt)
	mux.HandleFunc("PUT /api/v1/subjective-attempts/{id}/rating", api.updateSubjectiveAttemptRating)
	return api.middleware(mux)
}

func (a *API) health(w http.ResponseWriter, _ *http.Request) {
	writeJSON(w, http.StatusOK, map[string]string{"status": "ok"})
}

func (a *API) listQuestions(w http.ResponseWriter, r *http.Request) {
	filter := domain.QuestionFilter{
		Subject: r.URL.Query().Get("subject"), Search: r.URL.Query().Get("q"),
		RecallOnly: parseBool(r.URL.Query().Get("recall")), FavoriteOnly: parseBool(r.URL.Query().Get("favorite")),
	}
	if user, ok := currentUser(r.Context()); ok {
		filter.UserID = user.ID
	} else if filter.FavoriteOnly {
		writeError(w, http.StatusUnauthorized, "请先登录后查看收藏题")
		return
	}
	if year := r.URL.Query().Get("year"); year != "" {
		value, err := strconv.Atoi(year)
		if err != nil {
			writeError(w, http.StatusBadRequest, "年份格式不正确")
			return
		}
		filter.Year = value
	}
	questions, err := a.store.ListQuestions(r.Context(), filter)
	if err != nil {
		a.internalError(w, r, err)
		return
	}
	items := make([]domain.PublicQuestion, len(questions))
	for i, question := range questions {
		items[i] = question.Public()
	}
	writeJSON(w, http.StatusOK, map[string]any{"items": items, "total": len(items)})
}

func (a *API) meta(w http.ResponseWriter, r *http.Request) {
	questions, err := a.store.ListQuestions(r.Context(), domain.QuestionFilter{})
	if err != nil {
		a.internalError(w, r, err)
		return
	}
	yearSet := make(map[int]bool)
	subjectSet := make(map[string]bool)
	for _, question := range questions {
		yearSet[question.Year] = true
		subjectSet[question.Subject] = true
	}
	years := make([]int, 0, len(yearSet))
	for year := range yearSet {
		years = append(years, year)
	}
	sort.Sort(sort.Reverse(sort.IntSlice(years)))
	subjects := make([]string, 0, len(subjectSet))
	for subject := range subjectSet {
		subjects = append(subjects, subject)
	}
	sort.Strings(subjects)
	writeJSON(w, http.StatusOK, map[string]any{"years": years, "subjects": subjects})
}

func (a *API) saveAttempt(w http.ResponseWriter, r *http.Request) {
	user, ok := requireUser(w, r, "请先登录后提交作答")
	if !ok {
		return
	}
	var input domain.AttemptInput
	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, "请求内容格式不正确")
		return
	}
	input.QuestionID = r.PathValue("id")
	input.Selected = strings.ToUpper(strings.TrimSpace(input.Selected))
	result, err := a.store.SaveAttempt(r.Context(), user.ID, input)
	if errors.Is(err, domain.ErrNotFound) {
		writeError(w, http.StatusNotFound, "题目或练习试卷不存在")
		return
	}
	if err != nil {
		if strings.HasPrefix(err.Error(), "invalid") {
			writeError(w, http.StatusBadRequest, "答案或复习难度不正确")
			return
		}
		a.internalError(w, r, err)
		return
	}
	writeJSON(w, http.StatusCreated, result)
}

func (a *API) setFavorite(w http.ResponseWriter, r *http.Request) {
	user, ok := currentUser(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "请先登录后收藏题目")
		return
	}
	var input struct {
		Favorite bool `json:"favorite"`
	}
	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, "请求内容格式不正确")
		return
	}
	if err := a.store.SetFavorite(r.Context(), user.ID, r.PathValue("id"), input.Favorite); err != nil {
		if errors.Is(err, domain.ErrNotFound) {
			writeError(w, http.StatusNotFound, "题目不存在")
			return
		}
		a.internalError(w, r, err)
		return
	}
	writeJSON(w, http.StatusOK, input)
}

func (a *API) updateAttemptRating(w http.ResponseWriter, r *http.Request) {
	user, ok := requireUser(w, r, "请先登录后更新学习记录")
	if !ok {
		return
	}
	id, err := strconv.ParseInt(r.PathValue("id"), 10, 64)
	if err != nil || id < 1 {
		writeError(w, http.StatusBadRequest, "作答记录格式不正确")
		return
	}
	var input struct {
		Rating string `json:"rating"`
	}
	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, "请求内容格式不正确")
		return
	}
	if err := a.store.UpdateAttemptRating(r.Context(), user.ID, id, input.Rating); err != nil {
		if errors.Is(err, domain.ErrNotFound) {
			writeError(w, http.StatusNotFound, "作答记录不存在")
			return
		}
		if strings.HasPrefix(err.Error(), "invalid") {
			writeError(w, http.StatusBadRequest, "复习难度不正确")
			return
		}
		a.internalError(w, r, err)
		return
	}
	writeJSON(w, http.StatusOK, input)
}

func (a *API) stats(w http.ResponseWriter, r *http.Request) {
	var userID int64
	if user, ok := currentUser(r.Context()); ok {
		userID = user.ID
	}
	stats, err := a.store.GetStats(r.Context(), userID)
	if err != nil {
		a.internalError(w, r, err)
		return
	}
	writeJSON(w, http.StatusOK, stats)
}

func (a *API) versions(w http.ResponseWriter, r *http.Request) {
	versions, err := a.store.ListVersions(r.Context())
	if err != nil {
		a.internalError(w, r, err)
		return
	}
	writeJSON(w, http.StatusOK, map[string]any{"items": versions, "total": len(versions)})
}

func (a *API) middleware(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		origin := r.Header.Get("Origin")
		if a.allowedOrigins[origin] {
			w.Header().Set("Access-Control-Allow-Origin", origin)
			w.Header().Set("Vary", "Origin")
			w.Header().Set("Access-Control-Allow-Headers", "Content-Type")
			w.Header().Set("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
			w.Header().Set("Access-Control-Allow-Credentials", "true")
		}
		if r.Method == http.MethodOptions {
			w.WriteHeader(http.StatusNoContent)
			return
		}
		w.Header().Set("X-Content-Type-Options", "nosniff")
		w.Header().Set("Referrer-Policy", "no-referrer")
		w.Header().Set("X-Frame-Options", "DENY")
		w.Header().Set("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
		a.withAuthenticatedUser(a.requireAuthenticatedAccess(next)).ServeHTTP(w, r)
	})
}

func (a *API) requireAuthenticatedAccess(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path == "/api/v1/health" || strings.HasPrefix(r.URL.Path, "/api/v1/auth/") {
			next.ServeHTTP(w, r)
			return
		}
		w.Header().Set("Cache-Control", "private, no-store")
		if _, ok := currentUser(r.Context()); !ok {
			writeError(w, http.StatusUnauthorized, "请先登录后访问学习工作区")
			return
		}
		next.ServeHTTP(w, r)
	})
}

func (a *API) internalError(w http.ResponseWriter, r *http.Request, err error) {
	a.logger.Error("request failed", "method", r.Method, "path", r.URL.Path, "error", err)
	writeError(w, http.StatusInternalServerError, "服务暂时不可用")
}

func decodeJSON(r *http.Request, target any) error {
	decoder := json.NewDecoder(io.LimitReader(r.Body, 1<<20))
	decoder.DisallowUnknownFields()
	return decoder.Decode(target)
}

func writeError(w http.ResponseWriter, status int, message string) {
	writeJSON(w, status, map[string]string{"error": message})
}

func writeJSON(w http.ResponseWriter, status int, value any) {
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(value)
}

func parseBool(value string) bool {
	parsed, _ := strconv.ParseBool(value)
	return parsed
}
