CREATE TABLE IF NOT EXISTS rq_users (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    username VARCHAR(64) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_rq_users_username (username)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS rq_sessions (
    token_hash CHAR(64) NOT NULL,
    user_id BIGINT UNSIGNED NOT NULL,
    expires_at DATETIME NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (token_hash),
    INDEX idx_rq_sessions_user (user_id),
    INDEX idx_rq_sessions_expires (expires_at),
    CONSTRAINT fk_rq_sessions_user
        FOREIGN KEY (user_id) REFERENCES rq_users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

RENAME TABLE rq_favorites TO rq_favorites_legacy;

CREATE TABLE rq_favorites (
    user_id BIGINT UNSIGNED NOT NULL,
    question_id VARCHAR(191) NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id, question_id),
    INDEX idx_rq_favorites_question (question_id),
    CONSTRAINT fk_rq_account_favorites_user
        FOREIGN KEY (user_id) REFERENCES rq_users(id) ON DELETE CASCADE,
    CONSTRAINT fk_rq_account_favorites_question
        FOREIGN KEY (question_id) REFERENCES rq_questions(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

INSERT INTO rq_app_versions (version, title, description, changes, released_at)
VALUES (
    '0.14.0',
    '账号与收藏隔离',
    '新增注册、登录和服务端会话，收藏记录按账号独立保存。',
    JSON_ARRAY(
        '新增账号注册、登录、退出和当前账号接口',
        '密码使用 bcrypt 哈希，会话仅保存令牌摘要',
        '收藏使用用户与题目的联合主键',
        '保留升级前的全局收藏为历史表，避免错误归属'
    ),
    '2026-07-24 21:00:00'
)
ON DUPLICATE KEY UPDATE
    title=VALUES(title),
    description=VALUES(description),
    changes=VALUES(changes),
    released_at=VALUES(released_at);
