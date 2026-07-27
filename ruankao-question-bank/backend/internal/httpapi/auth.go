package httpapi

import (
	"context"
	"crypto/rand"
	"crypto/sha256"
	"encoding/base64"
	"encoding/hex"
	"errors"
	"net/http"
	"strings"
	"time"
	"unicode"
	"unicode/utf8"

	"golang.org/x/crypto/bcrypt"
	"ruankao-question-bank/backend/internal/domain"
)

const sessionCookieName = "codemote_session"

var dummyPasswordHash, _ = bcrypt.GenerateFromPassword([]byte("invalid-password"), bcrypt.DefaultCost)

type AuthOptions struct {
	SessionTTL   time.Duration
	CookieSecure bool
}

func (o AuthOptions) withDefaults() AuthOptions {
	if o.SessionTTL <= 0 {
		o.SessionTTL = 30 * 24 * time.Hour
	}
	return o
}

type authContextKey struct{}

func currentUser(ctx context.Context) (domain.User, bool) {
	user, ok := ctx.Value(authContextKey{}).(domain.User)
	return user, ok
}

func requireUser(w http.ResponseWriter, r *http.Request, message string) (domain.User, bool) {
	user, ok := currentUser(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, message)
	}
	return user, ok
}

func (a *API) register(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Cache-Control", "no-store")
	username, password, ok := decodeCredentials(w, r)
	if !ok {
		return
	}
	if message := validateUsername(username); message != "" {
		writeError(w, http.StatusBadRequest, message)
		return
	}
	if message := validatePassword(password); message != "" {
		writeError(w, http.StatusBadRequest, message)
		return
	}
	passwordHash, err := bcrypt.GenerateFromPassword([]byte(password), bcrypt.DefaultCost)
	if err != nil {
		a.internalError(w, r, err)
		return
	}
	user, err := a.store.CreateUser(r.Context(), username, string(passwordHash))
	if errors.Is(err, domain.ErrConflict) {
		writeError(w, http.StatusConflict, "用户名已被使用")
		return
	}
	if err != nil {
		a.internalError(w, r, err)
		return
	}
	if err := a.startSession(w, r, user); err != nil {
		a.internalError(w, r, err)
		return
	}
	writeJSON(w, http.StatusCreated, map[string]any{"user": user})
}

func (a *API) login(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Cache-Control", "no-store")
	username, password, ok := decodeCredentials(w, r)
	if !ok {
		return
	}
	credential, err := a.store.GetUserByUsername(r.Context(), username)
	if errors.Is(err, domain.ErrNotFound) {
		_ = bcrypt.CompareHashAndPassword(dummyPasswordHash, []byte(password))
		writeError(w, http.StatusUnauthorized, "用户名或密码错误")
		return
	}
	if err != nil {
		a.internalError(w, r, err)
		return
	}
	if bcrypt.CompareHashAndPassword([]byte(credential.PasswordHash), []byte(password)) != nil {
		writeError(w, http.StatusUnauthorized, "用户名或密码错误")
		return
	}
	if err := a.startSession(w, r, credential.User); err != nil {
		a.internalError(w, r, err)
		return
	}
	writeJSON(w, http.StatusOK, map[string]any{"user": credential.User})
}

func (a *API) logout(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Cache-Control", "no-store")
	if cookie, err := r.Cookie(sessionCookieName); err == nil && cookie.Value != "" {
		if err := a.store.DeleteSession(r.Context(), hashSessionToken(cookie.Value)); err != nil {
			a.internalError(w, r, err)
			return
		}
	}
	a.clearSessionCookie(w)
	writeJSON(w, http.StatusOK, map[string]bool{"ok": true})
}

func (a *API) me(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Cache-Control", "no-store")
	user, ok := currentUser(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "尚未登录")
		return
	}
	writeJSON(w, http.StatusOK, map[string]any{"user": user})
}

func (a *API) startSession(w http.ResponseWriter, r *http.Request, user domain.User) error {
	tokenBytes := make([]byte, 32)
	if _, err := rand.Read(tokenBytes); err != nil {
		return err
	}
	token := base64.RawURLEncoding.EncodeToString(tokenBytes)
	expiresAt := time.Now().Add(a.auth.SessionTTL)
	if err := a.store.CreateSession(r.Context(), domain.Session{
		TokenHash: hashSessionToken(token),
		UserID:    user.ID,
		ExpiresAt: expiresAt,
	}); err != nil {
		return err
	}
	http.SetCookie(w, &http.Cookie{
		Name:     sessionCookieName,
		Value:    token,
		Path:     "/",
		HttpOnly: true,
		Secure:   a.auth.CookieSecure,
		SameSite: http.SameSiteLaxMode,
		Expires:  expiresAt,
		MaxAge:   int(a.auth.SessionTTL.Seconds()),
	})
	return nil
}

func (a *API) clearSessionCookie(w http.ResponseWriter) {
	http.SetCookie(w, &http.Cookie{
		Name:     sessionCookieName,
		Value:    "",
		Path:     "/",
		HttpOnly: true,
		Secure:   a.auth.CookieSecure,
		SameSite: http.SameSiteLaxMode,
		Expires:  time.Unix(1, 0),
		MaxAge:   -1,
	})
}

func (a *API) withAuthenticatedUser(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		cookie, err := r.Cookie(sessionCookieName)
		if err != nil || cookie.Value == "" {
			next.ServeHTTP(w, r)
			return
		}
		user, err := a.store.GetUserBySession(r.Context(), hashSessionToken(cookie.Value), time.Now())
		if errors.Is(err, domain.ErrNotFound) {
			a.clearSessionCookie(w)
			next.ServeHTTP(w, r)
			return
		}
		if err != nil {
			a.logger.Error("resolve session", "path", r.URL.Path, "error", err)
			next.ServeHTTP(w, r)
			return
		}
		next.ServeHTTP(w, r.WithContext(context.WithValue(r.Context(), authContextKey{}, user)))
	})
}

func decodeCredentials(w http.ResponseWriter, r *http.Request) (string, string, bool) {
	var input struct {
		Username string `json:"username"`
		Password string `json:"password"`
	}
	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, "请求内容格式不正确")
		return "", "", false
	}
	return strings.TrimSpace(input.Username), input.Password, true
}

func validateUsername(username string) string {
	count := utf8.RuneCountInString(username)
	if count < 3 || count > 32 {
		return "用户名长度需为 3 至 32 个字符"
	}
	for _, value := range username {
		if !unicode.IsLetter(value) && !unicode.IsNumber(value) && !strings.ContainsRune("_-.", value) {
			return "用户名只能包含文字、数字、下划线、短横线或句点"
		}
	}
	return ""
}

func validatePassword(password string) string {
	if utf8.RuneCountInString(password) < 8 {
		return "密码至少需要 8 个字符"
	}
	if len([]byte(password)) > 72 {
		return "密码不能超过 72 个字节"
	}
	return ""
}

func hashSessionToken(token string) string {
	sum := sha256.Sum256([]byte(token))
	return hex.EncodeToString(sum[:])
}
