-- System Architect question bank schema snapshot.
-- For a fresh database only. Existing installations should use cmd/migrate.
-- All application tables use the rq_ prefix to avoid collisions.

CREATE TABLE IF NOT EXISTS rq_sources (
    id VARCHAR(191) NOT NULL,
    exam_year SMALLINT NOT NULL,
    season VARCHAR(32) NOT NULL,
    subject VARCHAR(64) NOT NULL,
    is_recall BOOLEAN NOT NULL DEFAULT FALSE,
    is_authentic_exam BOOLEAN NOT NULL DEFAULT TRUE,
    source_label VARCHAR(64) NOT NULL,
    verification_note VARCHAR(512) NOT NULL,
    canonical BOOLEAN NOT NULL DEFAULT FALSE,
    relative_path VARCHAR(1024) NOT NULL,
    absolute_path VARCHAR(2048) NOT NULL,
    file_name VARCHAR(512) NOT NULL,
    page_count INT NOT NULL DEFAULT 0,
    size_bytes BIGINT NOT NULL DEFAULT 0,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    INDEX idx_rq_sources_filter (exam_year, subject, canonical),
    INDEX idx_rq_sources_recall (is_recall)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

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
    source_id VARCHAR(191) NOT NULL,
    source_page INT NOT NULL DEFAULT 0,
    raw_block LONGTEXT NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    INDEX idx_rq_questions_filter (exam_year, subject, is_recall),
    INDEX idx_rq_questions_topic (topic),
    INDEX idx_rq_questions_source (source_id),
    CONSTRAINT fk_rq_questions_source FOREIGN KEY (source_id) REFERENCES rq_sources(id) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS rq_question_options (
    question_id VARCHAR(191) NOT NULL,
    option_key VARCHAR(8) NOT NULL,
    content TEXT NOT NULL,
    display_order SMALLINT NOT NULL DEFAULT 0,
    PRIMARY KEY (question_id, option_key),
    CONSTRAINT fk_rq_options_question FOREIGN KEY (question_id) REFERENCES rq_questions(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS rq_question_drafts (
    id VARCHAR(191) NOT NULL,
    source_id VARCHAR(191) NOT NULL,
    exam_year SMALLINT NOT NULL,
    season VARCHAR(32) NOT NULL,
    subject VARCHAR(64) NOT NULL,
    question_number VARCHAR(32) NOT NULL,
    topic VARCHAR(128) NOT NULL,
    is_recall BOOLEAN NOT NULL DEFAULT FALSE,
    verified BOOLEAN NOT NULL DEFAULT FALSE,
    status VARCHAR(32) NOT NULL,
    stem TEXT NOT NULL,
    options JSON NOT NULL,
    answer VARCHAR(32) NOT NULL,
    analysis LONGTEXT NOT NULL,
    source VARCHAR(512) NOT NULL,
    source_page INT NOT NULL DEFAULT 0,
    raw_block LONGTEXT NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    INDEX idx_rq_drafts_review (status, verified, exam_year),
    INDEX idx_rq_drafts_source (source_id),
    CONSTRAINT fk_rq_drafts_source FOREIGN KEY (source_id) REFERENCES rq_sources(id) ON DELETE RESTRICT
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

CREATE TABLE IF NOT EXISTS rq_schema_migrations (
    version VARCHAR(191) NOT NULL,
    applied_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (version)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

INSERT INTO rq_app_versions (version, title, description, changes, released_at) VALUES
('0.1.0', '全栈基础版', '将本地单页原型迁移为 React、Go 与 MySQL 架构。', JSON_ARRAY('React 19 响应式刷题界面', 'Go REST API', 'MySQL 题库与学习记录', '应用版本记录'), '2026-07-19 00:00:00'),
('0.2.0', 'HeroUI 视觉规范', '以 HeroUI 的语义层级与可访问交互原则优化 React 刷题界面。', JSON_ARRAY('统一语义化按钮与状态标签', '优化深色表面层次与焦点反馈', '增加移动端版本入口', '保持题库沉浸式主面板'), '2026-07-20 00:00:00'),
('0.3.0', 'MySQL 数据整合', '将资料来源、待校验草稿和正式题库统一纳入 MySQL 管理。', JSON_ARRAY('保存全部 PDF 来源及规范来源标记', '保存待校验与结构不完整草稿', '正式题、草稿和来源保持可追溯关联', '增加数据库状态检查命令'), '2026-07-20 01:00:00')
ON DUPLICATE KEY UPDATE title=VALUES(title), description=VALUES(description), changes=VALUES(changes);

INSERT IGNORE INTO rq_schema_migrations (version) VALUES
('001_initial_schema.sql'),
('002_heroui_visual_language.sql'),
('003_mysql_data_integration.sql');
