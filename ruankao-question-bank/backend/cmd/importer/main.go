package main

import (
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"os"
	"time"

	"ruankao-question-bank/backend/internal/config"
	"ruankao-question-bank/backend/internal/domain"
	"ruankao-question-bank/backend/internal/store/mysqlstore"
)

func main() {
	sourcesFile := flag.String("sources", "../data/sources.json", "source JSON file")
	draftsFile := flag.String("drafts", "../data/questions-draft.json", "draft question JSON file")
	questionsFile := flag.String("questions", "seed/questions.json", "ready question JSON file")
	extraSourcesFile := flag.String("extra-sources", "", "optional additional source JSON file")
	extraDraftsFile := flag.String("extra-drafts", "", "optional additional draft question JSON file")
	flag.Parse()
	cfg, err := config.Load()
	fail(err)
	var sources []domain.Source
	var drafts, questions []domain.Question
	fail(readJSON(*sourcesFile, &sources))
	fail(readJSON(*draftsFile, &drafts))
	fail(readJSON(*questionsFile, &questions))
	if (*extraSourcesFile == "") != (*extraDraftsFile == "") {
		fail(fmt.Errorf("extra-sources and extra-drafts must be provided together"))
	}
	if *extraSourcesFile != "" {
		var extraSources []domain.Source
		var extraDrafts []domain.Question
		fail(readJSON(*extraSourcesFile, &extraSources))
		fail(readJSON(*extraDraftsFile, &extraDrafts))
		sources = append(sources, extraSources...)
		drafts = append(drafts, extraDrafts...)
	}
	if len(sources) == 0 || len(questions) == 0 {
		fail(fmt.Errorf("source and ready question files must not be empty"))
	}
	store, err := mysqlstore.Open(cfg.MySQLDSN(false))
	fail(err)
	defer store.Close()
	ctx, cancel := context.WithTimeout(context.Background(), 2*time.Minute)
	defer cancel()
	fail(store.ImportCorpus(ctx, sources, drafts, questions))
	fmt.Printf("imported %d sources, %d drafts, %d ready questions\n", len(sources), len(drafts), len(questions))
}

func readJSON(path string, target any) error {
	data, err := os.ReadFile(path)
	if err != nil {
		return fmt.Errorf("read %s: %w", path, err)
	}
	if err := json.Unmarshal(data, target); err != nil {
		return fmt.Errorf("decode %s: %w", path, err)
	}
	return nil
}

func fail(err error) {
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
