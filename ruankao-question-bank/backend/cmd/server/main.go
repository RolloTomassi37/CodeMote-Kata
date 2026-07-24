package main

import (
	"context"
	"log/slog"
	"net/http"
	"os"
	"os/signal"
	"syscall"
	"time"

	"ruankao-question-bank/backend/internal/config"
	"ruankao-question-bank/backend/internal/deepseek"
	"ruankao-question-bank/backend/internal/domain"
	"ruankao-question-bank/backend/internal/httpapi"
	"ruankao-question-bank/backend/internal/store/memory"
	"ruankao-question-bank/backend/internal/store/mysqlstore"
)

func main() {
	logger := slog.New(slog.NewTextHandler(os.Stdout, nil))
	cfg, err := config.Load()
	if err != nil {
		logger.Error("load configuration", "error", err)
		os.Exit(1)
	}

	var store domain.Store
	if cfg.StoreDriver == "mysql" {
		store, err = mysqlstore.Open(cfg.MySQLDSN(false))
	} else {
		store, err = memory.LoadCorpus(cfg.SeedFile, cfg.PapersSeedFile, cfg.SubjectiveSeedFile)
	}
	if err != nil {
		logger.Error("open store", "driver", cfg.StoreDriver, "error", err)
		os.Exit(1)
	}
	defer store.Close()

	var explainer domain.AIExplainer
	if cfg.DeepSeekAPIKey != "" {
		explainer = deepseek.New(cfg.DeepSeekBaseURL, cfg.DeepSeekAPIKey, cfg.DeepSeekModel, cfg.DeepSeekTimeout)
		logger.Info("AI explanation enabled", "provider", domain.AIProviderDeepSeek, "model", cfg.DeepSeekModel)
	} else {
		logger.Info("AI explanation disabled", "reason", "DEEPSEEK_API_KEY is not configured")
	}

	server := &http.Server{
		Addr: cfg.HTTPAddr,
		Handler: httpapi.NewWithOptions(store, explainer, logger, cfg.FrontendOrigin, httpapi.AuthOptions{
			SessionTTL:   cfg.SessionTTL,
			CookieSecure: cfg.SessionCookieSecure,
		}),
		ReadHeaderTimeout: 5 * time.Second, ReadTimeout: 10 * time.Second,
		WriteTimeout: 75 * time.Second, IdleTimeout: 60 * time.Second,
	}
	go func() {
		logger.Info("API listening", "address", cfg.HTTPAddr, "store", cfg.StoreDriver)
		if err := server.ListenAndServe(); err != nil && err != http.ErrServerClosed {
			logger.Error("serve API", "error", err)
			os.Exit(1)
		}
	}()

	stop := make(chan os.Signal, 1)
	signal.Notify(stop, syscall.SIGINT, syscall.SIGTERM)
	<-stop
	ctx, cancel := context.WithTimeout(context.Background(), 8*time.Second)
	defer cancel()
	if err := server.Shutdown(ctx); err != nil {
		logger.Error("shutdown API", "error", err)
	}
}
