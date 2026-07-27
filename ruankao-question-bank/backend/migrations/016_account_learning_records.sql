RENAME TABLE
    rq_attempts TO rq_attempts_legacy,
    rq_subjective_working_drafts TO rq_subjective_working_drafts_legacy,
    rq_subjective_attempts TO rq_subjective_attempts_legacy;

CREATE TABLE rq_attempts (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    user_id BIGINT UNSIGNED NOT NULL,
    question_id VARCHAR(191) NOT NULL,
    selected_answer VARCHAR(16) NOT NULL,
    is_correct BOOLEAN NOT NULL,
    rating VARCHAR(16) NULL,
    answered_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    INDEX idx_rq_account_attempts_user_time (user_id, answered_at),
    INDEX idx_rq_account_attempts_question_time (question_id, answered_at),
    CONSTRAINT fk_rq_account_attempts_user
        FOREIGN KEY (user_id) REFERENCES rq_users(id) ON DELETE CASCADE,
    CONSTRAINT fk_rq_account_attempts_question
        FOREIGN KEY (question_id) REFERENCES rq_questions(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE rq_subjective_working_drafts (
    user_id BIGINT UNSIGNED NOT NULL,
    item_id VARCHAR(191) NOT NULL,
    answer JSON NOT NULL,
    elapsed_seconds INT NOT NULL DEFAULT 0,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id, item_id),
    CONSTRAINT fk_rq_account_subjective_drafts_user
        FOREIGN KEY (user_id) REFERENCES rq_users(id) ON DELETE CASCADE,
    CONSTRAINT fk_rq_account_subjective_drafts_item
        FOREIGN KEY (item_id) REFERENCES rq_subjective_items(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE rq_subjective_attempts (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    user_id BIGINT UNSIGNED NOT NULL,
    item_id VARCHAR(191) NOT NULL,
    answer JSON NOT NULL,
    elapsed_seconds INT NOT NULL DEFAULT 0,
    rating VARCHAR(16) NULL,
    submitted_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    INDEX idx_rq_account_subjective_attempts_user_time (user_id, submitted_at),
    INDEX idx_rq_account_subjective_attempts_item_time (item_id, submitted_at),
    CONSTRAINT fk_rq_account_subjective_attempts_user
        FOREIGN KEY (user_id) REFERENCES rq_users(id) ON DELETE CASCADE,
    CONSTRAINT fk_rq_account_subjective_attempts_item
        FOREIGN KEY (item_id) REFERENCES rq_subjective_items(id) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

INSERT INTO rq_app_versions (version, title, description, changes, released_at)
VALUES (
    '0.15.0',
    '账号学习记录隔离',
    '将客观题作答、学习统计、主观题草稿和提交历史完整归属到学习账号。',
    JSON_ARRAY(
        '综合知识作答、正确率与复习难度按账号统计',
        '案例分析和论文草稿按账号独立自动保存',
        '主观题提交历史与自评禁止跨账号读取或修改',
        '旧的无归属学习记录保留在 legacy 表中'
    ),
    '2026-07-24 23:00:00'
)
ON DUPLICATE KEY UPDATE
    title=VALUES(title),
    description=VALUES(description),
    changes=VALUES(changes),
    released_at=VALUES(released_at);
