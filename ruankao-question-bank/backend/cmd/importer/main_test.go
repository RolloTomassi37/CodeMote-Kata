package main

import (
	"path/filepath"
	"testing"
	"time"

	"ruankao-question-bank/backend/internal/domain"
)

func TestParseOptionsUsesBatchSafeTimeout(t *testing.T) {
	options, err := parseOptions(nil)
	if err != nil {
		t.Fatal(err)
	}
	if options.timeout != 10*time.Minute {
		t.Fatalf("expected 10 minute default timeout, got %s", options.timeout)
	}
	if options.extraSourcesFile != "../data/overtake-history-sources.json" {
		t.Fatalf("extraSourcesFile = %q, want default history sources", options.extraSourcesFile)
	}
	if options.extraDraftsFile != "../data/overtake-history-classified.json" {
		t.Fatalf("extraDraftsFile = %q, want default history drafts", options.extraDraftsFile)
	}
	if options.papersFile != "seed/papers.json" {
		t.Fatalf("papersFile = %q, want default paper seed", options.papersFile)
	}
	if options.subjectiveItemsFile != "seed/subjective-items.json" {
		t.Fatalf("subjectiveItemsFile = %q, want default subjective item seed", options.subjectiveItemsFile)
	}
	if options.subjectiveDraftsFile != "../data/subjective-drafts.json" {
		t.Fatalf("subjectiveDraftsFile = %q, want default subjective drafts", options.subjectiveDraftsFile)
	}
}

func TestParseOptionsAllowsTimeoutOverride(t *testing.T) {
	options, err := parseOptions([]string{"-timeout", "15m"})
	if err != nil {
		t.Fatal(err)
	}
	if options.timeout != 15*time.Minute {
		t.Fatalf("expected 15 minute timeout, got %s", options.timeout)
	}
}

func TestDefaultSeedSourcesCoverEveryReadyQuestion(t *testing.T) {
	root := filepath.Join("..", "..", "..")
	var baseSources, historySources []domain.Source
	var questions []domain.Question
	if err := readJSON(filepath.Join(root, "data", "sources.json"), &baseSources); err != nil {
		t.Fatal(err)
	}
	if err := readJSON(filepath.Join(root, "data", "overtake-history-sources.json"), &historySources); err != nil {
		t.Fatal(err)
	}
	if err := readJSON(filepath.Join(root, "backend", "seed", "questions.json"), &questions); err != nil {
		t.Fatal(err)
	}

	sourceIDs := make(map[string]bool, len(baseSources)+len(historySources))
	for _, source := range append(baseSources, historySources...) {
		sourceIDs[source.ID] = true
	}
	for _, question := range questions {
		if !sourceIDs[question.SourceID] {
			t.Errorf("question %s references missing source %s", question.ID, question.SourceID)
		}
	}
}
