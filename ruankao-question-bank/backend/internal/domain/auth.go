package domain

import "time"

type User struct {
	ID        int64     `json:"id"`
	Username  string    `json:"username"`
	CreatedAt time.Time `json:"createdAt"`
}

type UserCredential struct {
	User
	PasswordHash string
}

type Session struct {
	TokenHash string
	UserID    int64
	ExpiresAt time.Time
}
