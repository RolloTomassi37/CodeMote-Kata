package config

import (
	"bufio"
	"fmt"
	"os"
	"strings"
	"time"

	"github.com/go-sql-driver/mysql"
)

type Config struct {
	Environment        string
	HTTPAddr           string
	StoreDriver        string
	FrontendOrigin     string
	SeedFile           string
	PapersSeedFile     string
	SubjectiveSeedFile string
	DBHost             string
	DBPort             string
	DBName             string
	DBUser             string
	DBPassword         string
}

func Load() (Config, error) {
	if err := loadDotEnv(env("ENV_FILE", ".env")); err != nil && !os.IsNotExist(err) {
		return Config{}, fmt.Errorf("load env file: %w", err)
	}

	cfg := Config{
		Environment: env("APP_ENV", "development"), HTTPAddr: env("HTTP_ADDR", "127.0.0.1:8080"),
		StoreDriver: env("STORE_DRIVER", "memory"), FrontendOrigin: env("FRONTEND_ORIGIN", "http://localhost:5173"),
		SeedFile:           env("SEED_FILE", "seed/questions.json"),
		PapersSeedFile:     env("PAPERS_SEED_FILE", "seed/papers.json"),
		SubjectiveSeedFile: env("SUBJECTIVE_SEED_FILE", "seed/subjective-items.json"),
		DBHost:             env("DB_HOST", "127.0.0.1"),
		DBPort:             env("DB_PORT", "3306"), DBName: env("DB_NAME", "ruankao"), DBUser: env("DB_USER", "ruankao"),
		DBPassword: os.Getenv("DB_PASSWORD"),
	}
	if cfg.StoreDriver != "memory" && cfg.StoreDriver != "mysql" {
		return Config{}, fmt.Errorf("unsupported STORE_DRIVER %q", cfg.StoreDriver)
	}
	return cfg, nil
}

func (c Config) MySQLDSN(multiStatements bool) string {
	mysqlCfg := mysql.NewConfig()
	mysqlCfg.User = c.DBUser
	mysqlCfg.Passwd = c.DBPassword
	mysqlCfg.Net = "tcp"
	mysqlCfg.Addr = c.DBHost + ":" + c.DBPort
	mysqlCfg.DBName = c.DBName
	mysqlCfg.ParseTime = true
	mysqlCfg.Loc = time.FixedZone("Asia/Shanghai", 8*60*60)
	mysqlCfg.Collation = "utf8mb4_unicode_ci"
	mysqlCfg.MultiStatements = multiStatements
	return mysqlCfg.FormatDSN()
}

func env(key, fallback string) string {
	if value := strings.TrimSpace(os.Getenv(key)); value != "" {
		return value
	}
	return fallback
}

func loadDotEnv(path string) error {
	file, err := os.Open(path)
	if err != nil {
		return err
	}
	defer file.Close()

	scanner := bufio.NewScanner(file)
	for scanner.Scan() {
		line := strings.TrimSpace(scanner.Text())
		if line == "" || strings.HasPrefix(line, "#") {
			continue
		}
		key, value, ok := strings.Cut(line, "=")
		if !ok {
			continue
		}
		key = strings.TrimSpace(key)
		value = strings.Trim(strings.TrimSpace(value), `"'`)
		if _, exists := os.LookupEnv(key); !exists {
			_ = os.Setenv(key, value)
		}
	}
	return scanner.Err()
}
