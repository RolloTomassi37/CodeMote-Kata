package httpapi

import (
	"errors"
	"net/http"
	"strconv"
	"strings"

	"ruankao-question-bank/backend/internal/domain"
)

func (a *API) practiceMeta(w http.ResponseWriter, r *http.Request) {
	var userID int64
	if user, ok := currentUser(r.Context()); ok {
		userID = user.ID
	}
	meta, err := a.store.GetPracticeMeta(r.Context(), userID)
	if err != nil {
		a.internalError(w, r, err)
		return
	}
	writeJSON(w, http.StatusOK, meta)
}

func (a *API) activePracticeSession(w http.ResponseWriter, r *http.Request) {
	user, ok := requireUser(w, r, "请先登录后读取练习试卷")
	if !ok {
		return
	}
	session, err := a.store.GetActivePracticeSession(r.Context(), user.ID)
	if errors.Is(err, domain.ErrNotFound) {
		writeJSON(w, http.StatusOK, map[string]any{"session": nil})
		return
	}
	if err != nil {
		a.internalError(w, r, err)
		return
	}
	writeJSON(w, http.StatusOK, map[string]any{"session": session})
}

func (a *API) createPracticeSession(w http.ResponseWriter, r *http.Request) {
	user, ok := requireUser(w, r, "请先登录后生成练习试卷")
	if !ok {
		return
	}
	var criteria domain.PracticeCriteria
	if err := decodeJSON(r, &criteria); err != nil {
		writeError(w, http.StatusBadRequest, "组卷条件格式不正确")
		return
	}
	session, err := a.store.CreatePracticeSession(r.Context(), user.ID, criteria)
	if err != nil {
		if strings.HasPrefix(err.Error(), "invalid") || strings.Contains(err.Error(), "required") || strings.Contains(err.Error(), "not enough") {
			writeError(w, http.StatusBadRequest, "组卷条件无效或可用题目不足")
			return
		}
		a.internalError(w, r, err)
		return
	}
	writeJSON(w, http.StatusCreated, session)
}

func (a *API) updatePracticeSession(w http.ResponseWriter, r *http.Request) {
	user, ok := requireUser(w, r, "请先登录后更新练习进度")
	if !ok {
		return
	}
	sessionID, err := strconv.ParseInt(r.PathValue("id"), 10, 64)
	if err != nil || sessionID < 1 {
		writeError(w, http.StatusBadRequest, "试卷标识格式不正确")
		return
	}
	var input struct {
		CurrentIndex int `json:"currentIndex"`
	}
	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, "练习进度格式不正确")
		return
	}
	if err := a.store.UpdatePracticeSessionIndex(r.Context(), user.ID, sessionID, input.CurrentIndex); err != nil {
		if errors.Is(err, domain.ErrNotFound) {
			writeError(w, http.StatusNotFound, "当前试卷不存在")
			return
		}
		if strings.HasPrefix(err.Error(), "invalid") {
			writeError(w, http.StatusBadRequest, "练习进度超出试卷范围")
			return
		}
		a.internalError(w, r, err)
		return
	}
	writeJSON(w, http.StatusOK, input)
}
