package domain

import (
	"fmt"
	"testing"
	"time"
)

func practiceCandidates(total int) []PracticeCandidate {
	candidates := make([]PracticeCandidate, total)
	for index := range candidates {
		candidates[index] = PracticeCandidate{Question: Question{
			ID: fmt.Sprintf("q-%03d", index), Year: 2009 + index%16,
			Topic: fmt.Sprintf("topic-%d", index%8),
		}}
	}
	return candidates
}

func TestGeneratePracticeSelectionIsStableAndUnique(t *testing.T) {
	candidates := practiceCandidates(120)
	first, err := GeneratePracticeSelection(candidates, PracticeCriteria{}, 42)
	if err != nil {
		t.Fatal(err)
	}
	second, err := GeneratePracticeSelection(candidates, PracticeCriteria{}, 42)
	if err != nil {
		t.Fatal(err)
	}
	if len(first.Candidates) != PracticeQuestionCount {
		t.Fatalf("got %d questions", len(first.Candidates))
	}
	seen := make(map[string]bool)
	for index := range first.Candidates {
		if first.Candidates[index].Question.ID != second.Candidates[index].Question.ID {
			t.Fatal("same seed must produce the same order")
		}
		if seen[first.Candidates[index].Question.ID] {
			t.Fatalf("duplicate question %s", first.Candidates[index].Question.ID)
		}
		seen[first.Candidates[index].Question.ID] = true
	}
}

func TestBalancedProfilePrefersUnseenAndWeakQuestions(t *testing.T) {
	candidates := practiceCandidates(100)
	for index := 40; index < 70; index++ {
		candidates[index].AttemptCount = 2
		candidates[index].WrongCount = 1
		candidates[index].HasLastAttempt = true
		candidates[index].LastCorrect = false
		candidates[index].LastRating = "hard"
		candidates[index].LastAnsweredAt = time.Now().Add(-24 * time.Hour)
	}
	for index := 70; index < 100; index++ {
		candidates[index].AttemptCount = 1
		candidates[index].HasLastAttempt = true
		candidates[index].LastCorrect = true
		candidates[index].LastRating = "easy"
	}
	selection, err := GeneratePracticeSelection(candidates, PracticeCriteria{Profile: PracticeProfileBalanced}, 7)
	if err != nil {
		t.Fatal(err)
	}
	var unseen, weak int
	for _, candidate := range selection.Candidates {
		if candidate.AttemptCount == 0 {
			unseen++
		}
		if candidate.Weak() {
			weak++
		}
	}
	if unseen != 35 || weak != 10 {
		t.Fatalf("got unseen=%d weak=%d, want 35 and 10", unseen, weak)
	}
}

func TestTopicSelectionFallsBackToFullPool(t *testing.T) {
	candidates := practiceCandidates(80)
	selection, err := GeneratePracticeSelection(candidates, PracticeCriteria{
		Mode: PracticeModeTopic, Topic: "topic-0",
	}, 99)
	if err != nil {
		t.Fatal(err)
	}
	if len(selection.Candidates) != PracticeQuestionCount {
		t.Fatalf("got %d questions", len(selection.Candidates))
	}
	if selection.FallbackCount != 40 {
		t.Fatalf("fallback count = %d, want 40", selection.FallbackCount)
	}
}

func TestRecentSessionQuestionsAreDeprioritized(t *testing.T) {
	candidates := practiceCandidates(100)
	for index := 0; index < 50; index++ {
		candidates[index].RecentSessionHits = 2
	}
	selection, err := GeneratePracticeSelection(candidates, PracticeCriteria{}, 23)
	if err != nil {
		t.Fatal(err)
	}
	for _, candidate := range selection.Candidates {
		if candidate.RecentSessionHits > 0 {
			t.Fatalf("recent question selected while enough alternatives exist: %s", candidate.Question.ID)
		}
	}
}
