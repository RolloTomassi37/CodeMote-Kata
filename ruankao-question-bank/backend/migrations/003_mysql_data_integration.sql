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

ALTER TABLE rq_questions
    ADD CONSTRAINT fk_rq_questions_source FOREIGN KEY (source_id) REFERENCES rq_sources(id) ON DELETE RESTRICT;

INSERT INTO rq_app_versions (version, title, description, changes, released_at)
VALUES (
    '0.3.0',
    'MySQL 数据整合',
    '将资料来源、待校验草稿和正式题库统一纳入 MySQL 管理。',
    JSON_ARRAY('保存全部 PDF 来源及规范来源标记', '保存待校验与结构不完整草稿', '正式题、草稿和来源保持可追溯关联', '增加数据库状态检查命令'),
    '2026-07-20 00:00:00'
)
ON DUPLICATE KEY UPDATE title=VALUES(title), description=VALUES(description), changes=VALUES(changes);
