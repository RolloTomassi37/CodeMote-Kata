package main

import (
	"context"
	"database/sql"
	"flag"
	"fmt"
	"os"
	"path/filepath"
	"sort"
	"time"

	_ "github.com/go-sql-driver/mysql"
	"ruankao-question-bank/backend/internal/config"
)

func main() {
	dir := flag.String("dir", "migrations", "migration directory")
	flag.Parse()
	cfg, err := config.Load()
	fail(err)
	db, err := sql.Open("mysql", cfg.MySQLDSN(true))
	fail(err)
	defer db.Close()
	ctx, cancel := context.WithTimeout(context.Background(), 2*time.Minute)
	defer cancel()
	fail(db.PingContext(ctx))
	_, err = db.ExecContext(ctx, `CREATE TABLE IF NOT EXISTS rq_schema_migrations (
version VARCHAR(191) PRIMARY KEY, applied_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci`)
	fail(err)
	files, err := filepath.Glob(filepath.Join(*dir, "*.sql"))
	fail(err)
	sort.Strings(files)
	for _, file := range files {
		version := filepath.Base(file)
		var count int
		fail(db.QueryRowContext(ctx, "SELECT COUNT(*) FROM rq_schema_migrations WHERE version=?", version).Scan(&count))
		if count > 0 {
			continue
		}
		sqlText, err := os.ReadFile(file)
		fail(err)
		tx, err := db.BeginTx(ctx, nil)
		fail(err)
		if _, err = tx.ExecContext(ctx, string(sqlText)); err == nil {
			_, err = tx.ExecContext(ctx, "INSERT INTO rq_schema_migrations(version) VALUES (?)", version)
		}
		if err != nil {
			tx.Rollback()
			fail(fmt.Errorf("apply %s: %w", version, err))
		}
		fail(tx.Commit())
		fmt.Println("applied", version)
	}
}

func fail(err error) {
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
