package memory

import (
	"context"
	"strings"
	"time"

	"ruankao-question-bank/backend/internal/domain"
)

func (s *Store) CreateUser(_ context.Context, username, passwordHash string) (domain.User, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	key := strings.ToLower(strings.TrimSpace(username))
	if _, exists := s.users[key]; exists {
		return domain.User{}, domain.ErrConflict
	}
	user := domain.User{ID: s.nextUserID, Username: strings.TrimSpace(username), CreatedAt: time.Now()}
	s.nextUserID++
	s.users[key] = domain.UserCredential{User: user, PasswordHash: passwordHash}
	return user, nil
}

func (s *Store) GetUserByUsername(_ context.Context, username string) (domain.UserCredential, error) {
	s.mu.RLock()
	defer s.mu.RUnlock()
	credential, exists := s.users[strings.ToLower(strings.TrimSpace(username))]
	if !exists {
		return domain.UserCredential{}, domain.ErrNotFound
	}
	return credential, nil
}

func (s *Store) CreateSession(_ context.Context, session domain.Session) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	found := false
	for _, credential := range s.users {
		if credential.ID == session.UserID {
			found = true
			break
		}
	}
	if !found {
		return domain.ErrNotFound
	}
	s.sessions[session.TokenHash] = session
	return nil
}

func (s *Store) GetUserBySession(_ context.Context, tokenHash string, now time.Time) (domain.User, error) {
	s.mu.RLock()
	defer s.mu.RUnlock()
	session, exists := s.sessions[tokenHash]
	if !exists || !session.ExpiresAt.After(now) {
		return domain.User{}, domain.ErrNotFound
	}
	for _, credential := range s.users {
		if credential.ID == session.UserID {
			return credential.User, nil
		}
	}
	return domain.User{}, domain.ErrNotFound
}

func (s *Store) DeleteSession(_ context.Context, tokenHash string) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	delete(s.sessions, tokenHash)
	return nil
}
