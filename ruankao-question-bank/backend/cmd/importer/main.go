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

type importOptions struct {
	sourcesFile          string
	draftsFile           string
	questionsFile        string
	extraSourcesFile     string
	extraDraftsFile      string
	papersFile           string
	subjectiveItemsFile  string
	subjectiveDraftsFile string
	timeout              time.Duration
}

func main() {
	options, err := parseOptions(os.Args[1:])
	fail(err)
	cfg, err := config.Load()
	fail(err)
	var sources []domain.Source
	var drafts, questions []domain.Question
	var papers []domain.Paper
	var subjectiveItems, subjectiveDrafts []domain.SubjectiveItem
	fail(readJSON(options.sourcesFile, &sources))
	fail(readJSON(options.draftsFile, &drafts))
	fail(readJSON(options.questionsFile, &questions))
	fail(readJSON(options.papersFile, &papers))
	fail(readJSON(options.subjectiveItemsFile, &subjectiveItems))
	fail(readJSON(options.subjectiveDraftsFile, &subjectiveDrafts))
	if (options.extraSourcesFile == "") != (options.extraDraftsFile == "") {
		fail(fmt.Errorf("extra-sources and extra-drafts must be provided together"))
	}
	if options.extraSourcesFile != "" {
		var extraSources []domain.Source
		var extraDrafts []domain.Question
		fail(readJSON(options.extraSourcesFile, &extraSources))
		fail(readJSON(options.extraDraftsFile, &extraDrafts))
		sources = append(sources, extraSources...)
		drafts = append(drafts, extraDrafts...)
	}
	if len(sources) == 0 || len(questions) == 0 {
		fail(fmt.Errorf("source and ready question files must not be empty"))
	}
	store, err := mysqlstore.Open(cfg.MySQLDSN(false))
	fail(err)
	defer store.Close()
	ctx, cancel := context.WithTimeout(context.Background(), options.timeout)
	defer cancel()
	fail(store.ImportCorpus(ctx, sources, drafts, questions))
	fail(store.ImportSubjectiveCorpus(ctx, papers, append(subjectiveItems, subjectiveDrafts...)))
	fmt.Printf("imported %d sources, %d drafts, %d ready questions, %d papers, %d subjective items, %d subjective drafts\n",
		len(sources), len(drafts), len(questions), len(papers), len(subjectiveItems), len(subjectiveDrafts))
}

func parseOptions(args []string) (importOptions, error) {
	options := importOptions{}
	flags := flag.NewFlagSet("importer", flag.ContinueOnError)
	flags.StringVar(&options.sourcesFile, "sources", "../data/sources.json", "source JSON file")
	flags.StringVar(&options.draftsFile, "drafts", "../data/questions-draft.json", "draft question JSON file")
	flags.StringVar(&options.questionsFile, "questions", "seed/questions.json", "ready question JSON file")
	flags.StringVar(&options.extraSourcesFile, "extra-sources", "../data/overtake-history-sources.json", "additional source JSON file")
	flags.StringVar(&options.extraDraftsFile, "extra-drafts", "../data/overtake-history-classified.json", "additional draft question JSON file")
	flags.StringVar(&options.papersFile, "papers", "seed/papers.json", "subjective paper JSON file")
	flags.StringVar(&options.subjectiveItemsFile, "subjective-items", "seed/subjective-items.json", "published subjective item JSON file")
	flags.StringVar(&options.subjectiveDraftsFile, "subjective-drafts", "../data/subjective-drafts.json", "draft subjective item JSON file")
	flags.DurationVar(&options.timeout, "timeout", 10*time.Minute, "maximum import duration")
	if err := flags.Parse(args); err != nil {
		return importOptions{}, err
	}
	return options, nil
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
