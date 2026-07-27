CREATE TABLE rq_practice_sessions (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    user_id BIGINT UNSIGNED NOT NULL,
    mode VARCHAR(16) NOT NULL,
    profile VARCHAR(16) NOT NULL,
    exam_year SMALLINT NOT NULL DEFAULT 0,
    topic VARCHAR(128) NOT NULL DEFAULT '',
    recall_only BOOLEAN NOT NULL DEFAULT FALSE,
    favorite_only BOOLEAN NOT NULL DEFAULT FALSE,
    random_seed BIGINT NOT NULL,
    question_count SMALLINT NOT NULL DEFAULT 50,
    fallback_count SMALLINT NOT NULL DEFAULT 0,
    current_index SMALLINT NOT NULL DEFAULT 0,
    status VARCHAR(16) NOT NULL DEFAULT 'active',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    INDEX idx_rq_practice_sessions_user_status (user_id, status, updated_at),
    CONSTRAINT fk_rq_practice_sessions_user
        FOREIGN KEY (user_id) REFERENCES rq_users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE rq_practice_session_items (
    session_id BIGINT UNSIGNED NOT NULL,
    position SMALLINT NOT NULL,
    question_id VARCHAR(191) NOT NULL,
    attempt_id BIGINT UNSIGNED NULL,
    PRIMARY KEY (session_id, position),
    UNIQUE KEY uk_rq_practice_session_question (session_id, question_id),
    INDEX idx_rq_practice_items_question (question_id),
    INDEX idx_rq_practice_items_attempt (attempt_id),
    CONSTRAINT fk_rq_practice_items_session
        FOREIGN KEY (session_id) REFERENCES rq_practice_sessions(id) ON DELETE CASCADE,
    CONSTRAINT fk_rq_practice_items_question
        FOREIGN KEY (question_id) REFERENCES rq_questions(id) ON DELETE CASCADE,
    CONSTRAINT fk_rq_practice_items_attempt
        FOREIGN KEY (attempt_id) REFERENCES rq_attempts(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

ALTER TABLE rq_attempts
    ADD INDEX idx_rq_account_attempts_user_question_id (user_id, question_id, id);

INSERT INTO rq_app_versions (version, title, description, changes, released_at)
VALUES (
    '0.16.0',
    '智能随机组卷',
    '为综合知识建立可恢复的账号级 50 题随机试卷，并记忆已刷题和当前进度。',
    JSON_ARRAY(
        '默认、题型考点、年份和自定义四种组卷规则',
        '未刷题、薄弱题和普通复习按策略配比随机抽取',
        '最近试卷题目降权并固定保存题目顺序',
        '已刷标识、当前题号和答题结果跨页面恢复'
    ),
    '2026-07-24 23:50:00'
)
ON DUPLICATE KEY UPDATE
    title=VALUES(title),
    description=VALUES(description),
    changes=VALUES(changes),
    released_at=VALUES(released_at);
