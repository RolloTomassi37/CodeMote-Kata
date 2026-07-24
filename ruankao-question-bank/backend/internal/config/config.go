package config

import (
	"bufio"
	"fmt"
	"os"
	"strconv"
	"strings"
	"time"

	"github.com/go-sql-driver/mysql"
)

type Config struct {
	Environment         string
	HTTPAddr            string
	StoreDriver         string
	FrontendOrigin      string
	SeedFile            string
	PapersSeedFile      string
	SubjectiveSeedFile  string
	DBHost              string
	DBPort              string
	DBName              string
	DBUser              string
	DBPassword          string
	DeepSeekAPIKey      string
	DeepSeekBaseURL     string
	DeepSeekModel       string
	DeepSeekTimeout     time.Duration
	SessionTTL          time.Duration
	SessionCookieSecure bool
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
		DBPassword:      os.Getenv("DB_PASSWORD"),
		DeepSeekAPIKey:  os.Getenv("DEEPSEEK_API_KEY"),
		DeepSeekBaseURL: env("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
		DeepSeekModel:   env("DEEPSEEK_MODEL", "deepseek-v4-flash"),
	}
	timeout, err := time.ParseDuration(env("DEEPSEEK_TIMEOUT", "60s"))
	if err != nil || timeout <= 0 {
		return Config{}, fmt.Errorf("invalid DEEPSEEK_TIMEOUT")
	}
	cfg.DeepSeekTimeout = timeout
	sessionTTL, err := time.ParseDuration(env("SESSION_TTL", "720h"))
	if err != nil || sessionTTL <= 0 {
		return Config{}, fmt.Errorf("invalid SESSION_TTL")
	}
	cfg.SessionTTL = sessionTTL
	cookieSecureDefault := strconv.FormatBool(cfg.Environment == "production")
	cookieSecure, err := strconv.ParseBool(env("SESSION_COOKIE_SECURE", cookieSecureDefault))
	if err != nil {
		return Config{}, fmt.Errorf("invalid SESSION_COOKIE_SECURE")
	}
	cfg.SessionCookieSecure = cookieSecure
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
