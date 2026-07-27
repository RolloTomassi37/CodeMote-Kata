package memory

import (
	"context"
	"encoding/json"
	"errors"
	"os"
	"path/filepath"
	"strings"
	"testing"

	"ruankao-question-bank/backend/internal/domain"
)

func subjectiveFixture() ([]domain.Paper, []domain.SubjectiveItem) {
	papers := []domain.Paper{{
		ID: "paper-2022-case", SourceID: "source-2022", Year: 2022, Season: "下半年",
		Subject: domain.SubjectCase, Title: "2022 案例分析", Status: domain.StatusPublished,
	}}
	items := []domain.SubjectiveItem{{
		ID: "case-1", PaperID: "paper-2022-case", Year: 2022, Season: "下半年",
		Subject: domain.SubjectCase, ItemNumber: "试题一", ItemType: domain.ItemTypeCase,
		Title: "架构评估", Prompt: "阅读材料并回答问题。", Status: domain.StatusPublished,
		Requirements: []domain.SubjectiveRequirement{
			{ID: "q1", Label: "问题 1", Prompt: "指出架构风格。", MaxScore: 10},
			{ID: "q2", Label: "问题 2", Prompt: "说明理由。", MaxScore: 15},
		},
		ReferenceAnswer: domain.SubjectiveAnswer{Kind: domain.ItemTypeCase, Responses: map[string]string{
			"q1": "仓库风格", "q2": "数据集中并便于共享。",
		}},
		ScoringPoints: []domain.ScoringPoint{{RequirementID: "q1", Text: "正确指出架构风格", Score: 10}},
	}}
	return papers, items
}

func TestLoadCorpusIncludesSubjectiveSeeds(t *testing.T) {
	papers, items := subjectiveFixture()
	directory := t.TempDir()
	questionFile := filepath.Join(directory, "questions.json")
	paperFile := filepath.Join(directory, "papers.json")
	subjectiveFile := filepath.Join(directory, "subjective-items.json")
	for path, value := range map[string]any{questionFile: []domain.Question{}, paperFile: papers, subjectiveFile: items} {
		payload, err := json.Marshal(value)
		if err != nil {
			t.Fatal(err)
		}
		if err := os.WriteFile(path, payload, 0o600); err != nil {
			t.Fatal(err)
		}
	}

	store, err := LoadCorpus(questionFile, paperFile, subjectiveFile)
	if err != nil {
		t.Fatal(err)
	}
	entries, err := store.ListSubjectCatalog(context.Background())
	if err != nil {
		t.Fatal(err)
	}
	if entries[1].Subject != domain.SubjectCase || entries[1].PublishedCount != 1 {
		t.Fatalf("unexpected case catalog entry: %+v", entries[1])
	}
}

func TestSubjectiveListHidesReferenceAnswer(t *testing.T) {
	papers, items := subjectiveFixture()
	store := NewWithSubjective(nil, papers, items)

	listed, err := store.ListSubjectiveItems(context.Background(), domain.SubjectiveFilter{Subject: domain.SubjectCase})
	if err != nil {
		t.Fatal(err)
	}
	if len(listed) != 1 {
		t.Fatalf("got %d items, want 1", len(listed))
	}
	payload, err := json.Marshal(listed[0])
	if err != nil {
		t.Fatal(err)
	}
	if strings.Contains(string(payload), "referenceAnswer") || strings.Contains(string(payload), "scoringPoints") {
		t.Fatalf("public subjective item exposed comparison data: %s", payload)
	}
}

func TestSubjectiveDraftRoundTripAcceptsPartialAnswer(t *testing.T) {
	papers, items := subjectiveFixture()
	store := NewWithSubjective(nil, papers, items)
	input := domain.SubjectiveDraftInput{
		ItemID: "case-1", Answer: domain.SubjectiveAnswer{Kind: domain.ItemTypeCase, Responses: map[string]string{"q1": "仓库风格"}},
		ElapsedSeconds: 45,
	}

	saved, err := store.SaveSubjectiveDraft(context.Background(), 1, input)
	if err != nil {
		t.Fatal(err)
	}
	loaded, err := store.GetSubjectiveDraft(context.Background(), 1, "case-1")
	if err != nil {
		t.Fatal(err)
	}
	if loaded.Answer.Responses["q1"] != "仓库风格" || loaded.ElapsedSeconds != saved.ElapsedSeconds {
		t.Fatalf("unexpected draft: %#v", loaded)
	}
}

func TestSubjectiveSubmissionRequiresEveryCaseResponse(t *testing.T) {
	papers, items := subjectiveFixture()
	store := NewWithSubjective(nil, papers, items)
	_, err := store.SubmitSubjectiveAttempt(context.Background(), 1, domain.SubjectiveAttemptInput{
		ItemID: "case-1", Answer: domain.SubjectiveAnswer{Kind: domain.ItemTypeCase, Responses: map[string]string{"q1": "仓库风格"}},
	})
	if !errors.Is(err, domain.ErrInvalidAnswer) {
		t.Fatalf("got %v, want ErrInvalidAnswer", err)
	}
}

func TestSubjectiveSubmissionAppendsHistoryAndClearsDraft(t *testing.T) {
	papers, items := subjectiveFixture()
	store := NewWithSubjective(nil, papers, items)
	answer := domain.SubjectiveAnswer{Kind: domain.ItemTypeCase, Responses: map[string]string{
		"q1": "仓库风格", "q2": "数据集中并便于共享。",
	}}
	if _, err := store.SaveSubjectiveDraft(context.Background(), 1, domain.SubjectiveDraftInput{ItemID: "case-1", Answer: answer}); err != nil {
		t.Fatal(err)
	}
	attempt, err := store.SubmitSubjectiveAttempt(context.Background(), 1, domain.SubjectiveAttemptInput{
		ItemID: "case-1", Answer: answer, ElapsedSeconds: 120,
	})
	if err != nil {
		t.Fatal(err)
	}
	if attempt.ID == 0 || attempt.ReferenceAnswer.Responses["q1"] != "仓库风格" {
		t.Fatalf("submission must return reference data: %#v", attempt)
	}
	if _, err := store.GetSubjectiveDraft(context.Background(), 1, "case-1"); !errors.Is(err, domain.ErrNotFound) {
		t.Fatalf("draft should be cleared, got %v", err)
	}
	history, err := store.ListSubjectiveAttempts(context.Background(), 1, "case-1")
	if err != nil {
		t.Fatal(err)
	}
	if len(history) != 1 || history[0].Answer.Responses["q2"] == "" {
		t.Fatalf("unexpected history: %#v", history)
	}
}
