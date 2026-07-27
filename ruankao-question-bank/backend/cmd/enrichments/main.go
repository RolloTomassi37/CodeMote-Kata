package main

import (
	"bytes"
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"io"
	"os"
	"os/signal"
	"path/filepath"
	"sort"
	"strings"
	"sync"
	"syscall"
	"time"

	"ruankao-question-bank/backend/internal/config"
	"ruankao-question-bank/backend/internal/deepseek"
	"ruankao-question-bank/backend/internal/domain"
	"ruankao-question-bank/backend/internal/store/mysqlstore"
)

const (
	manualProvider = "codex"
	manualModel    = "focus-sheet-manual-v1"
)

type options struct {
	mode            string
	limit           int
	workers         int
	retries         int
	refresh         bool
	ids             map[string]bool
	seedDir         string
	exportFile      string
	reportFile      string
	requireComplete bool
}

type generationJob struct {
	question domain.Question
	hash     string
}

type generationResult struct {
	QuestionID string `json:"questionId"`
	Generated  bool   `json:"generated"`
	Error      string `json:"error,omitempty"`
}

type batchReport struct {
	Mode          string             `json:"mode"`
	QuestionCount int                `json:"questionCount"`
	CurrentReady  int                `json:"currentReady"`
	Queued        int                `json:"queued"`
	Generated     int                `json:"generated"`
	Failed        int                `json:"failed"`
	Skipped       int                `json:"skipped"`
	Duration      string             `json:"duration"`
	ExportFile    string             `json:"exportFile,omitempty"`
	MissingIDs    []string           `json:"missingIds,omitempty"`
	Failures      []generationResult `json:"failures,omitempty"`
}

func main() {
	if err := run(); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}

func run() error {
	opts, err := parseFlags()
	if err != nil {
		return err
	}
	started := time.Now()
	cfg, err := config.Load()
	if err != nil {
		return err
	}
	store, err := mysqlstore.Open(cfg.MySQLDSN(false))
	if err != nil {
		return err
	}
	defer store.Close()

	ctx, stop := signal.NotifyContext(
		context.Background(),
		os.Interrupt,
		syscall.SIGTERM,
	)
	defer stop()
	questions, err := store.ListQuestions(
		ctx,
		domain.QuestionFilter{Subject: "综合知识"},
	)
	if err != nil {
		return err
	}
	if len(questions) == 0 {
		return fmt.Errorf("no comprehensive-knowledge questions found")
	}
	questionByID := make(map[string]domain.Question, len(questions))
	hashByID := make(map[string]string, len(questions))
	for _, question := range questions {
		hash, err := domain.QuestionEnrichmentSourceHash(question)
		if err != nil {
			return fmt.Errorf("hash question %s: %w", question.ID, err)
		}
		questionByID[question.ID] = question
		hashByID[question.ID] = hash
	}

	if opts.mode != "status" {
		if err := seedLocalEnrichments(
			ctx,
			store,
			questionByID,
			hashByID,
			opts.seedDir,
		); err != nil {
			return err
		}
	}
	readyRows, err := store.ListReadyQuestionEnrichments(ctx)
	if err != nil {
		return err
	}
	current := currentReadyMap(readyRows, hashByID, cfg.DeepSeekModel)
	report := batchReport{
		Mode: opts.mode, QuestionCount: len(questions), CurrentReady: len(current),
	}

	switch opts.mode {
	case "status":
		report.Skipped = len(questions) - len(current)
	case "export":
		exported, missing, err := exportEnrichments(
			ctx,
			store,
			questions,
			hashByID,
			opts.seedDir,
			opts.exportFile,
			cfg.DeepSeekModel,
			opts.requireComplete,
		)
		report.ExportFile = exported
		report.MissingIDs = missing
		report.CurrentReady = len(questions) - len(missing)
		if err != nil {
			writeReport(opts.reportFile, &report, started)
			return err
		}
	case "generate":
		if strings.TrimSpace(cfg.DeepSeekAPIKey) == "" {
			return fmt.Errorf("DEEPSEEK_API_KEY is not configured")
		}
		jobs := selectJobs(questions, hashByID, current, opts)
		report.Queued = len(jobs)
		report.Skipped = len(questions) - len(jobs)
		client := deepseek.New(
			cfg.DeepSeekBaseURL,
			cfg.DeepSeekAPIKey,
			cfg.DeepSeekModel,
			cfg.DeepSeekTimeout,
		)
		results := generateAll(
			ctx,
			store,
			client,
			cfg.DeepSeekModel,
			jobs,
			opts.workers,
			opts.retries,
		)
		for _, result := range results {
			if result.Generated {
				report.Generated++
			} else {
				report.Failed++
				report.Failures = append(report.Failures, result)
			}
		}
		if report.Failed == 0 && opts.limit == 0 {
			exported, missing, exportErr := exportEnrichments(
				ctx,
				store,
				questions,
				hashByID,
				opts.seedDir,
				opts.exportFile,
				cfg.DeepSeekModel,
				true,
			)
			report.ExportFile = exported
			report.MissingIDs = missing
			report.CurrentReady = len(questions) - len(missing)
			if exportErr != nil {
				writeReport(opts.reportFile, &report, started)
				return exportErr
			}
		}
		if report.Failed > 0 {
			writeReport(opts.reportFile, &report, started)
			return fmt.Errorf("%d enrichments failed; rerun to resume", report.Failed)
		}
	default:
		return fmt.Errorf("unsupported mode %q", opts.mode)
	}

	report.Duration = time.Since(started).Round(time.Second).String()
	if err := writeReport(opts.reportFile, &report, started); err != nil {
		return err
	}
	encoded, _ := json.MarshalIndent(report, "", "  ")
	fmt.Println(string(encoded))
	return nil
}

func parseFlags() (options, error) {
	var opts options
	var idList string
	flag.StringVar(&opts.mode, "mode", "generate", "generate, export, or status")
	flag.IntVar(&opts.limit, "limit", 0, "maximum pending questions; 0 means all")
	flag.IntVar(&opts.workers, "workers", 3, "concurrent DeepSeek requests")
	flag.IntVar(&opts.retries, "retries", 3, "attempts per question")
	flag.BoolVar(&opts.refresh, "refresh", false, "regenerate current enrichments")
	flag.StringVar(&idList, "ids", "", "comma-separated question ids")
	flag.StringVar(&opts.seedDir, "seed-dir", "../data/anki", "manual enrichment directory")
	flag.StringVar(
		&opts.exportFile,
		"export",
		"../output/anki/focus-sheet-db/focus-sheet-db-export.json",
		"database export JSON",
	)
	flag.StringVar(
		&opts.reportFile,
		"report",
		"../output/anki/focus-sheet-db/enrichment-batch-report.json",
		"batch report JSON",
	)
	flag.BoolVar(
		&opts.requireComplete,
		"require-complete",
		true,
		"fail export unless every formal question has a current enrichment",
	)
	flag.Parse()
	opts.mode = strings.ToLower(strings.TrimSpace(opts.mode))
	if opts.limit < 0 || opts.workers < 1 || opts.workers > 8 || opts.retries < 1 {
		return options{}, fmt.Errorf("invalid limit, workers, or retries")
	}
	opts.ids = map[string]bool{}
	for _, id := range strings.Split(idList, ",") {
		if id = strings.TrimSpace(id); id != "" {
			opts.ids[id] = true
		}
	}
	return opts, nil
}

func currentReadyMap(
	rows []domain.QuestionEnrichment,
	hashByID map[string]string,
	deepSeekModel string,
) map[string]domain.QuestionEnrichment {
	current := make(map[string]domain.QuestionEnrichment)
	for _, row := range rows {
		if row.SourceHash != hashByID[row.QuestionID] ||
			row.SchemaVersion != domain.EnrichmentSchemaVersion {
			continue
		}
		isManual := row.Provider == manualProvider && row.Model == manualModel
		isCurrentDeepSeek := row.Provider == domain.AIProviderDeepSeek &&
			row.Model == deepSeekModel &&
			row.PromptVersion == domain.EnrichmentPromptVersion
		if !isManual && !isCurrentDeepSeek {
			continue
		}
		if _, exists := current[row.QuestionID]; !exists {
			current[row.QuestionID] = row
		}
	}
	return current
}

func seedLocalEnrichments(
	ctx context.Context,
	store *mysqlstore.Store,
	questions map[string]domain.Question,
	hashes map[string]string,
	seedDir string,
) error {
	paths, err := filepath.Glob(filepath.Join(seedDir, "focus-sheet-*.json"))
	if err != nil {
		return err
	}
	sort.Strings(paths)
	for _, path := range paths {
		encoded, err := os.ReadFile(path)
		if err != nil {
			return err
		}
		encoded = bytes.TrimSpace(encoded)
		var envelopes []json.RawMessage
		if len(encoded) > 0 && encoded[0] == '[' {
			if err := json.Unmarshal(encoded, &envelopes); err != nil {
				return fmt.Errorf("decode %s: %w", path, err)
			}
		} else {
			envelopes = []json.RawMessage{encoded}
		}
		for _, raw := range envelopes {
			var identity struct {
				UID string `json:"uid"`
			}
			var content domain.QuestionEnrichmentContent
			if err := json.Unmarshal(raw, &identity); err != nil {
				return fmt.Errorf("decode seed identity %s: %w", path, err)
			}
			if err := json.Unmarshal(raw, &content); err != nil {
				return fmt.Errorf("decode seed content %s: %w", path, err)
			}
			question, exists := questions[identity.UID]
			if !exists {
				return fmt.Errorf("manual enrichment has unknown uid: %s", identity.UID)
			}
			if err := deepseek.NormalizeAndValidateEnrichment(
				question,
				&content,
			); err != nil {
				return fmt.Errorf("validate manual enrichment %s: %w", identity.UID, err)
			}
			ready, err := store.HasReadyQuestionEnrichment(
				ctx,
				identity.UID,
				hashes[identity.UID],
			)
			if err != nil {
				return err
			}
			if ready {
				continue
			}
			if err := store.SaveQuestionEnrichment(ctx, domain.QuestionEnrichment{
				QuestionID: identity.UID, Provider: manualProvider, Model: manualModel,
				PromptVersion: domain.EnrichmentPromptVersion,
				SchemaVersion: domain.EnrichmentSchemaVersion,
				SourceHash:    hashes[identity.UID], Content: content,
				Status: domain.EnrichmentStatusReady, GeneratedAt: time.Now(),
			}); err != nil {
				return err
			}
		}
	}
	return nil
}

func selectJobs(
	questions []domain.Question,
	hashes map[string]string,
	current map[string]domain.QuestionEnrichment,
	opts options,
) []generationJob {
	jobs := make([]generationJob, 0, len(questions))
	for _, question := range questions {
		if len(opts.ids) > 0 && !opts.ids[question.ID] {
			continue
		}
		if !opts.refresh {
			if _, exists := current[question.ID]; exists {
				continue
			}
		}
		jobs = append(jobs, generationJob{
			question: question,
			hash:     hashes[question.ID],
		})
		if opts.limit > 0 && len(jobs) >= opts.limit {
			break
		}
	}
	return jobs
}

type enrichmentClient interface {
	Enrich(
		context.Context,
		domain.Question,
	) (domain.QuestionEnrichmentContent, error)
}

func generateAll(
	ctx context.Context,
	store *mysqlstore.Store,
	client enrichmentClient,
	model string,
	jobs []generationJob,
	workers, retries int,
) []generationResult {
	jobChannel := make(chan generationJob)
	resultChannel := make(chan generationResult)
	var wait sync.WaitGroup
	for worker := 0; worker < workers; worker++ {
		wait.Add(1)
		go func() {
			defer wait.Done()
			for job := range jobChannel {
				resultChannel <- generateOne(
					ctx,
					store,
					client,
					model,
					job,
					retries,
				)
			}
		}()
	}
	go func() {
		defer close(jobChannel)
		for _, job := range jobs {
			select {
			case jobChannel <- job:
			case <-ctx.Done():
				return
			}
		}
	}()
	go func() {
		wait.Wait()
		close(resultChannel)
	}()

	results := make([]generationResult, 0, len(jobs))
	for result := range resultChannel {
		results = append(results, result)
		if len(results)%10 == 0 || len(results) == len(jobs) {
			fmt.Printf(
				"progress %d/%d generated=%d\n",
				len(results),
				len(jobs),
				countGenerated(results),
			)
		}
	}
	sort.Slice(results, func(i, j int) bool {
		return results[i].QuestionID < results[j].QuestionID
	})
	return results
}

func generateOne(
	ctx context.Context,
	store *mysqlstore.Store,
	client enrichmentClient,
	model string,
	job generationJob,
	retries int,
) generationResult {
	var lastErr error
	for attempt := 1; attempt <= retries; attempt++ {
		content, err := client.Enrich(ctx, job.question)
		if err == nil {
			record := domain.QuestionEnrichment{
				QuestionID:    job.question.ID,
				Provider:      domain.AIProviderDeepSeek,
				Model:         model,
				PromptVersion: domain.EnrichmentPromptVersion,
				SchemaVersion: domain.EnrichmentSchemaVersion,
				SourceHash:    job.hash,
				Content:       content,
				Status:        domain.EnrichmentStatusReady,
				GeneratedAt:   time.Now(),
			}
			if saveErr := store.SaveQuestionEnrichment(ctx, record); saveErr != nil {
				lastErr = saveErr
			} else {
				return generationResult{
					QuestionID: job.question.ID,
					Generated:  true,
				}
			}
		} else {
			lastErr = err
		}
		if attempt < retries && waitContext(
			ctx,
			time.Duration(attempt*attempt)*2*time.Second,
		) != nil {
			break
		}
	}
	message := truncateError(lastErr)
	_ = store.SaveQuestionEnrichmentFailure(ctx, domain.QuestionEnrichment{
		QuestionID:    job.question.ID,
		Provider:      domain.AIProviderDeepSeek,
		Model:         model,
		PromptVersion: domain.EnrichmentPromptVersion,
		SchemaVersion: domain.EnrichmentSchemaVersion,
		SourceHash:    job.hash,
		Status:        domain.EnrichmentStatusFailed,
		ErrorMessage:  message,
	})
	return generationResult{
		QuestionID: job.question.ID,
		Error:      message,
	}
}

func exportEnrichments(
	ctx context.Context,
	store *mysqlstore.Store,
	questions []domain.Question,
	hashes map[string]string,
	seedDir, output string,
	deepSeekModel string,
	requireComplete bool,
) (string, []string, error) {
	rows, err := store.ListReadyQuestionEnrichments(ctx)
	if err != nil {
		return "", nil, err
	}
	current := currentReadyMap(rows, hashes, deepSeekModel)
	items := make([]map[string]any, 0, len(questions))
	missing := make([]string, 0)
	for _, question := range questions {
		enrichment, exists := current[question.ID]
		if !exists {
			missing = append(missing, question.ID)
			continue
		}
		encoded, err := json.Marshal(enrichment.Content)
		if err != nil {
			return "", nil, err
		}
		var item map[string]any
		if err := json.Unmarshal(encoded, &item); err != nil {
			return "", nil, err
		}
		item["uid"] = question.ID
		items = append(items, item)
	}
	if len(missing) > 0 && requireComplete {
		return "", missing, fmt.Errorf(
			"%d questions do not have a current ready enrichment",
			len(missing),
		)
	}
	sort.Slice(items, func(i, j int) bool {
		return items[i]["uid"].(string) < items[j]["uid"].(string)
	})
	if err := os.MkdirAll(filepath.Dir(output), 0o755); err != nil {
		return "", nil, err
	}
	encoded, err := json.MarshalIndent(items, "", "  ")
	if err != nil {
		return "", nil, err
	}
	if err := os.WriteFile(output, append(encoded, '\n'), 0o644); err != nil {
		return "", nil, err
	}
	if err := exportMedia(items, seedDir, filepath.Dir(output)); err != nil {
		return "", nil, err
	}
	absolute, _ := filepath.Abs(output)
	return absolute, missing, nil
}

func exportMedia(items []map[string]any, seedDir, outputDir string) error {
	seedRoot, err := filepath.Abs(seedDir)
	if err != nil {
		return err
	}
	for _, item := range items {
		relative, _ := item["diagramPath"].(string)
		relative = strings.TrimSpace(relative)
		if relative == "" {
			continue
		}
		source, err := filepath.Abs(filepath.Join(seedRoot, filepath.FromSlash(relative)))
		if err != nil {
			return err
		}
		within, err := filepath.Rel(seedRoot, source)
		if err != nil || within == ".." ||
			strings.HasPrefix(within, ".."+string(filepath.Separator)) {
			return fmt.Errorf("diagram escapes seed directory: %s", relative)
		}
		target := filepath.Join(outputDir, filepath.FromSlash(relative))
		if err := os.MkdirAll(filepath.Dir(target), 0o755); err != nil {
			return err
		}
		if err := copyFile(source, target); err != nil {
			return err
		}
	}
	return nil
}

func copyFile(source, target string) error {
	input, err := os.Open(source)
	if err != nil {
		return err
	}
	defer input.Close()
	output, err := os.Create(target)
	if err != nil {
		return err
	}
	if _, err := io.Copy(output, input); err != nil {
		output.Close()
		return err
	}
	return output.Close()
}

func writeReport(path string, report *batchReport, started time.Time) error {
	report.Duration = time.Since(started).Round(time.Second).String()
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		return err
	}
	encoded, err := json.MarshalIndent(report, "", "  ")
	if err != nil {
		return err
	}
	return os.WriteFile(path, append(encoded, '\n'), 0o644)
}

func countGenerated(results []generationResult) int {
	count := 0
	for _, result := range results {
		if result.Generated {
			count++
		}
	}
	return count
}

func waitContext(ctx context.Context, duration time.Duration) error {
	timer := time.NewTimer(duration)
	defer timer.Stop()
	select {
	case <-timer.C:
		return nil
	case <-ctx.Done():
		return ctx.Err()
	}
}

func truncateError(err error) string {
	if err == nil {
		return "unknown enrichment failure"
	}
	value := err.Error()
	const limit = 4000
	if len(value) > limit {
		value = value[:limit]
	}
	return value
}
