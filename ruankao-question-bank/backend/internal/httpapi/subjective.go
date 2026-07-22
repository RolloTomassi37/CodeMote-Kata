package httpapi

import (
	"errors"
	"net/http"
	"strconv"
	"strings"

	"ruankao-question-bank/backend/internal/domain"
)

func (a *API) catalog(w http.ResponseWriter, r *http.Request) {
	entries, err := a.store.ListSubjectCatalog(r.Context())
	if err != nil {
		a.internalError(w, r, err)
		return
	}
	writeJSON(w, http.StatusOK, map[string]any{"subjects": entries})
}

func (a *API) listSubjectiveItems(w http.ResponseWriter, r *http.Request) {
	filter := domain.SubjectiveFilter{Subject: strings.TrimSpace(r.URL.Query().Get("subject")), Search: r.URL.Query().Get("q")}
	if filter.Subject != "" && !domain.IsSubjective(filter.Subject) {
		writeError(w, http.StatusBadRequest, "科目格式不正确")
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
	items, err := a.store.ListSubjectiveItems(r.Context(), filter)
	if err != nil {
		a.internalError(w, r, err)
		return
	}
	writeJSON(w, http.StatusOK, map[string]any{"items": items, "total": len(items)})
}

func (a *API) getSubjectiveDraft(w http.ResponseWriter, r *http.Request) {
	if _, err := a.store.GetSubjectiveItem(r.Context(), r.PathValue("id")); err != nil {
		a.subjectiveError(w, r, err)
		return
	}
	draft, err := a.store.GetSubjectiveDraft(r.Context(), r.PathValue("id"))
	if errors.Is(err, domain.ErrNotFound) {
		writeJSON(w, http.StatusOK, map[string]any{"draft": nil})
		return
	}
	if err != nil {
		a.internalError(w, r, err)
		return
	}
	writeJSON(w, http.StatusOK, map[string]any{"draft": draft})
}

func (a *API) saveSubjectiveDraft(w http.ResponseWriter, r *http.Request) {
	var input domain.SubjectiveDraftInput
	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, "请求内容格式不正确")
		return
	}
	input.ItemID = r.PathValue("id")
	draft, err := a.store.SaveSubjectiveDraft(r.Context(), input)
	if err != nil {
		a.subjectiveError(w, r, err)
		return
	}
	writeJSON(w, http.StatusOK, draft)
}

func (a *API) submitSubjectiveAttempt(w http.ResponseWriter, r *http.Request) {
	var input domain.SubjectiveAttemptInput
	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, "请求内容格式不正确")
		return
	}
	input.ItemID = r.PathValue("id")
	attempt, err := a.store.SubmitSubjectiveAttempt(r.Context(), input)
	if err != nil {
		a.subjectiveError(w, r, err)
		return
	}
	writeJSON(w, http.StatusCreated, attempt)
}

func (a *API) listSubjectiveAttempts(w http.ResponseWriter, r *http.Request) {
	attempts, err := a.store.ListSubjectiveAttempts(r.Context(), r.PathValue("id"))
	if err != nil {
		a.subjectiveError(w, r, err)
		return
	}
	writeJSON(w, http.StatusOK, map[string]any{"items": attempts, "total": len(attempts)})
}

func (a *API) updateSubjectiveAttemptRating(w http.ResponseWriter, r *http.Request) {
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
	if err := a.store.UpdateSubjectiveAttemptRating(r.Context(), id, input.Rating); err != nil {
		a.subjectiveError(w, r, err)
		return
	}
	writeJSON(w, http.StatusOK, input)
}

func (a *API) subjectiveError(w http.ResponseWriter, r *http.Request, err error) {
	switch {
	case errors.Is(err, domain.ErrNotFound):
		writeError(w, http.StatusNotFound, "主观题或作答记录不存在")
	case errors.Is(err, domain.ErrInvalidAnswer), strings.HasPrefix(err.Error(), "invalid"):
		writeError(w, http.StatusBadRequest, "主观题作答内容不完整或格式不正确")
	default:
		a.internalError(w, r, err)
	}
}
