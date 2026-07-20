package main

import (
	"context"
	"database/sql"
	"encoding/json"
	"fmt"
	"os"
	"sort"
	"time"

	_ "github.com/go-sql-driver/mysql"
	"ruankao-question-bank/backend/internal/config"
)

func main() {
	cfg, err := config.Load()
	fail(err)
	db, err := sql.Open("mysql", cfg.MySQLDSN(false))
	fail(err)
	defer db.Close()
	ctx, cancel := context.WithTimeout(context.Background(), 15*time.Second)
	defer cancel()
	fail(db.PingContext(ctx))

	rows, err := db.QueryContext(ctx, "SHOW TABLES LIKE 'rq\\_%'")
	fail(err)
	defer rows.Close()
	tables := make([]string, 0)
	for rows.Next() {
		var table string
		fail(rows.Scan(&table))
		tables = append(tables, table)
	}
	fail(rows.Err())
	sort.Strings(tables)
	result := map[string]any{"database": cfg.DBName, "tables": tables, "counts": map[string]int{}, "metrics": map[string]int{}}
	counts := result["counts"].(map[string]int)
	for _, table := range []string{"rq_sources", "rq_question_drafts", "rq_questions", "rq_question_options", "rq_attempts", "rq_favorites", "rq_app_versions"} {
		if !contains(tables, table) {
			continue
		}
		var count int
		fail(db.QueryRowContext(ctx, "SELECT COUNT(*) FROM "+table).Scan(&count))
		counts[table] = count
	}
	metrics := result["metrics"].(map[string]int)
	metricQueries := map[string]string{
		"canonical_sources": "SELECT COUNT(*) FROM rq_sources WHERE canonical=1",
		"drafts_pending":    "SELECT COUNT(*) FROM rq_question_drafts WHERE status='待校验'",
		"drafts_incomplete": "SELECT COUNT(*) FROM rq_question_drafts WHERE status='结构不完整'",
		"ready_recall":      "SELECT COUNT(*) FROM rq_questions WHERE is_recall=1",
		"orphan_drafts":     "SELECT COUNT(*) FROM rq_question_drafts d LEFT JOIN rq_sources s ON s.id=d.source_id WHERE s.id IS NULL",
		"orphan_questions":  "SELECT COUNT(*) FROM rq_questions q LEFT JOIN rq_sources s ON s.id=q.source_id WHERE s.id IS NULL",
	}
	if contains(tables, "rq_sources") && contains(tables, "rq_question_drafts") && contains(tables, "rq_questions") {
		for name, query := range metricQueries {
			var count int
			fail(db.QueryRowContext(ctx, query).Scan(&count))
			metrics[name] = count
		}
	}
	if contains(tables, "rq_app_versions") {
		var latest string
		fail(db.QueryRowContext(ctx, "SELECT version FROM rq_app_versions ORDER BY released_at DESC, id DESC LIMIT 1").Scan(&latest))
		result["latestVersion"] = latest
	}
	output, err := json.MarshalIndent(result, "", "  ")
	fail(err)
	fmt.Println(string(output))
}

func contains(values []string, target string) bool {
	for _, value := range values {
		if value == target {
			return true
		}
	}
	return false
}

func fail(err error) {
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
