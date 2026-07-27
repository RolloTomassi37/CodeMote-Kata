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
	for _, table := range []string{
		"rq_sources", "rq_question_drafts", "rq_questions", "rq_question_options", "rq_users", "rq_sessions",
		"rq_attempts", "rq_attempts_legacy", "rq_favorites", "rq_favorites_legacy",
		"rq_practice_sessions", "rq_practice_session_items",
		"rq_papers", "rq_subjective_items", "rq_subjective_working_drafts", "rq_subjective_working_drafts_legacy",
		"rq_subjective_attempts", "rq_subjective_attempts_legacy", "rq_app_versions",
		"rq_ai_explanations", "rq_question_enrichments",
	} {
		if !contains(tables, table) {
			continue
		}
		var count int
		fail(db.QueryRowContext(ctx, "SELECT COUNT(*) FROM "+table).Scan(&count))
		counts[table] = count
	}
	metrics := result["metrics"].(map[string]int)
	metricQueries := map[string]string{
		"canonical_sources":        "SELECT COUNT(*) FROM rq_sources WHERE canonical=1",
		"drafts_pending":           "SELECT COUNT(*) FROM rq_question_drafts WHERE status='待校验'",
		"drafts_incomplete":        "SELECT COUNT(*) FROM rq_question_drafts WHERE status='结构不完整'",
		"history_sources":          "SELECT COUNT(*) FROM rq_sources WHERE id LIKE 'overtake-%'",
		"history_drafts":           "SELECT COUNT(*) FROM rq_question_drafts WHERE id LIKE 'overtake-%'",
		"ready_recall":             "SELECT COUNT(*) FROM rq_questions WHERE is_recall=1",
		"ready_verified":           "SELECT COUNT(*) FROM rq_questions WHERE verified=1",
		"ready_bilingual":          "SELECT COUNT(*) FROM rq_questions WHERE TRIM(knowledge_zh)<>'' AND TRIM(knowledge_en)<>''",
		"orphan_drafts":            "SELECT COUNT(*) FROM rq_question_drafts d LEFT JOIN rq_sources s ON s.id=d.source_id WHERE s.id IS NULL",
		"orphan_questions":         "SELECT COUNT(*) FROM rq_questions q LEFT JOIN rq_sources s ON s.id=q.source_id WHERE s.id IS NULL",
		"promoted_draft_conflicts": "SELECT COUNT(*) FROM rq_question_drafts d INNER JOIN rq_questions q ON q.id=d.id",
	}
	if contains(tables, "rq_subjective_items") {
		metricQueries["subjective_published"] = "SELECT COUNT(*) FROM rq_subjective_items WHERE status='已发布'"
		metricQueries["subjective_drafts"] = "SELECT COUNT(*) FROM rq_subjective_items WHERE status='草稿'"
		metricQueries["case_published"] = "SELECT COUNT(*) FROM rq_subjective_items WHERE subject='案例分析' AND status='已发布'"
		metricQueries["essay_published"] = "SELECT COUNT(*) FROM rq_subjective_items WHERE subject='论文' AND status='已发布'"
	}
	if contains(tables, "rq_question_enrichments") {
		metricQueries["enrichments_ready"] = "SELECT COUNT(*) FROM rq_question_enrichments WHERE status='ready'"
		metricQueries["enrichments_failed"] = "SELECT COUNT(*) FROM rq_question_enrichments WHERE status='failed'"
		metricQueries["enrichments_current_questions"] = "SELECT COUNT(DISTINCT question_id) FROM rq_question_enrichments WHERE status='ready'"
	}
	if hasColumn(ctx, db, "rq_question_drafts", "question_media") && hasColumn(ctx, db, "rq_question_drafts", "corrections") {
		metricQueries["history_with_media"] = "SELECT COUNT(*) FROM rq_question_drafts WHERE id LIKE 'overtake-%' AND (COALESCE(JSON_LENGTH(question_media), 0)>0 OR COALESCE(JSON_LENGTH(analysis_media), 0)>0)"
		metricQueries["history_corrected"] = "SELECT COUNT(*) FROM rq_question_drafts WHERE id LIKE 'overtake-%' AND COALESCE(JSON_LENGTH(corrections), 0)>0"
	}
	if hasColumn(ctx, db, "rq_question_drafts", "question_type") {
		metricQueries["history_classified"] = "SELECT COUNT(*) FROM rq_question_drafts WHERE id LIKE 'overtake-%' AND primary_category<>'' AND question_type<>'' AND COALESCE(JSON_LENGTH(categories), 0)>0"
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

func hasColumn(ctx context.Context, db *sql.DB, table, column string) bool {
	var count int
	err := db.QueryRowContext(ctx, `SELECT COUNT(*) FROM information_schema.columns
WHERE table_schema=DATABASE() AND table_name=? AND column_name=?`, table, column).Scan(&count)
	return err == nil && count > 0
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
