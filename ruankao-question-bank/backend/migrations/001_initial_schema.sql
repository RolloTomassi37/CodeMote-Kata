CREATE TABLE IF NOT EXISTS rq_questions (
    id VARCHAR(191) NOT NULL,
    exam_year SMALLINT NOT NULL,
    season VARCHAR(32) NOT NULL,
    subject VARCHAR(64) NOT NULL,
    question_number VARCHAR(32) NOT NULL,
    topic VARCHAR(128) NOT NULL,
    is_recall BOOLEAN NOT NULL DEFAULT FALSE,
    verified BOOLEAN NOT NULL DEFAULT FALSE,
    status VARCHAR(32) NOT NULL DEFAULT '待校验',
    stem TEXT NOT NULL,
    answer VARCHAR(16) NOT NULL,
    analysis LONGTEXT NOT NULL,
    source VARCHAR(512) NOT NULL,
    source_id VARCHAR(191) NOT NULL DEFAULT '',
    source_page INT NOT NULL DEFAULT 0,
    raw_block LONGTEXT NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    INDEX idx_rq_questions_filter (exam_year, subject, is_recall),
    INDEX idx_rq_questions_topic (topic)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS rq_question_options (
    question_id VARCHAR(191) NOT NULL,
    option_key VARCHAR(8) NOT NULL,
    content TEXT NOT NULL,
    display_order SMALLINT NOT NULL DEFAULT 0,
    PRIMARY KEY (question_id, option_key),
    CONSTRAINT fk_rq_options_question FOREIGN KEY (question_id) REFERENCES rq_questions(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS rq_attempts (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    question_id VARCHAR(191) NOT NULL,
    selected_answer VARCHAR(16) NOT NULL,
    is_correct BOOLEAN NOT NULL,
    rating VARCHAR(16) NULL,
    answered_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    INDEX idx_rq_attempts_question_time (question_id, answered_at),
    INDEX idx_rq_attempts_answered_at (answered_at),
    CONSTRAINT fk_rq_attempts_question FOREIGN KEY (question_id) REFERENCES rq_questions(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS rq_favorites (
    question_id VARCHAR(191) NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (question_id),
    CONSTRAINT fk_rq_favorites_question FOREIGN KEY (question_id) REFERENCES rq_questions(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS rq_app_versions (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    version VARCHAR(32) NOT NULL,
    title VARCHAR(128) NOT NULL,
    description TEXT NOT NULL,
    changes JSON NOT NULL,
    released_at DATETIME NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_rq_app_versions_version (version)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

INSERT INTO rq_app_versions (version, title, description, changes, released_at)
VALUES (
    '0.1.0',
    '全栈基础版',
    '将本地单页原型迁移为 React、Go 与 MySQL 架构。',
    JSON_ARRAY('React 19 响应式刷题界面', 'Go REST API', 'MySQL 题库与学习记录', '应用版本记录'),
    '2026-07-19 00:00:00'
)
ON DUPLICATE KEY UPDATE title=VALUES(title);
