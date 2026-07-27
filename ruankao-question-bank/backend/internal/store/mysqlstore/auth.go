package mysqlstore

import (
	"context"
	"database/sql"
	"errors"
	"strings"
	"time"

	mysqlDriver "github.com/go-sql-driver/mysql"
	"ruankao-question-bank/backend/internal/domain"
)

func (s *Store) CreateUser(ctx context.Context, username, passwordHash string) (domain.User, error) {
	createdAt := time.Now()
	result, err := s.db.ExecContext(ctx, `
INSERT INTO rq_users (username, password_hash, created_at, updated_at)
VALUES (?, ?, ?, ?)`, username, passwordHash, createdAt, createdAt)
	if err != nil {
		var mysqlErr *mysqlDriver.MySQLError
		if errors.As(err, &mysqlErr) && mysqlErr.Number == 1062 {
			return domain.User{}, domain.ErrConflict
		}
		return domain.User{}, err
	}
	id, err := result.LastInsertId()
	if err != nil {
		return domain.User{}, err
	}
	return domain.User{ID: id, Username: username, CreatedAt: createdAt}, nil
}

func (s *Store) GetUserByUsername(ctx context.Context, username string) (domain.UserCredential, error) {
	var credential domain.UserCredential
	err := s.db.QueryRowContext(ctx, `
SELECT id, username, password_hash, created_at
FROM rq_users
WHERE username=?`, strings.TrimSpace(username)).Scan(
		&credential.ID,
		&credential.Username,
		&credential.PasswordHash,
		&credential.CreatedAt,
	)
	if errors.Is(err, sql.ErrNoRows) {
		return domain.UserCredential{}, domain.ErrNotFound
	}
	return credential, err
}

func (s *Store) CreateSession(ctx context.Context, session domain.Session) error {
	_, err := s.db.ExecContext(ctx, `
INSERT INTO rq_sessions (token_hash, user_id, expires_at)
VALUES (?, ?, ?)`, session.TokenHash, session.UserID, session.ExpiresAt)
	return err
}

func (s *Store) GetUserBySession(ctx context.Context, tokenHash string, now time.Time) (domain.User, error) {
	var user domain.User
	err := s.db.QueryRowContext(ctx, `
SELECT u.id, u.username, u.created_at
FROM rq_sessions s
JOIN rq_users u ON u.id=s.user_id
WHERE s.token_hash=? AND s.expires_at>?`, tokenHash, now).Scan(
		&user.ID,
		&user.Username,
		&user.CreatedAt,
	)
	if errors.Is(err, sql.ErrNoRows) {
		return domain.User{}, domain.ErrNotFound
	}
	return user, err
}

func (s *Store) DeleteSession(ctx context.Context, tokenHash string) error {
	_, err := s.db.ExecContext(ctx, "DELETE FROM rq_sessions WHERE token_hash=?", tokenHash)
	return err
}
