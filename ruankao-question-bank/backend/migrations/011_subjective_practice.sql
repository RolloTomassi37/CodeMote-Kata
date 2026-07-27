CREATE TABLE IF NOT EXISTS rq_papers (
    id VARCHAR(191) NOT NULL,
    source_id VARCHAR(191) NOT NULL,
    exam_year SMALLINT NOT NULL,
    season VARCHAR(32) NOT NULL,
    subject VARCHAR(32) NOT NULL,
    title VARCHAR(512) NOT NULL,
    instructions LONGTEXT NOT NULL,
    is_recall BOOLEAN NOT NULL DEFAULT FALSE,
    verified BOOLEAN NOT NULL DEFAULT FALSE,
    status VARCHAR(32) NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    INDEX idx_rq_papers_filter (subject, exam_year, status),
    CONSTRAINT fk_rq_papers_source FOREIGN KEY (source_id) REFERENCES rq_sources(id) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS rq_subjective_items (
    id VARCHAR(191) NOT NULL,
    paper_id VARCHAR(191) NOT NULL,
    exam_year SMALLINT NOT NULL,
    season VARCHAR(32) NOT NULL,
    subject VARCHAR(32) NOT NULL,
    item_number VARCHAR(32) NOT NULL,
    item_type VARCHAR(16) NOT NULL,
    title VARCHAR(512) NOT NULL,
    topic VARCHAR(128) NOT NULL,
    prompt LONGTEXT NOT NULL,
    requirements JSON NOT NULL,
    reference_answer JSON NOT NULL,
    scoring_points JSON NOT NULL,
    is_recall BOOLEAN NOT NULL DEFAULT FALSE,
    verified BOOLEAN NOT NULL DEFAULT FALSE,
    status VARCHAR(32) NOT NULL,
    source VARCHAR(512) NOT NULL,
    source_page_start INT NOT NULL DEFAULT 0,
    source_page_end INT NOT NULL DEFAULT 0,
    raw_block LONGTEXT NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_rq_subjective_item_number (paper_id, item_number),
    INDEX idx_rq_subjective_items_filter (subject, exam_year, status),
    CONSTRAINT fk_rq_subjective_items_paper FOREIGN KEY (paper_id) REFERENCES rq_papers(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS rq_subjective_working_drafts (
    item_id VARCHAR(191) NOT NULL,
    answer JSON NOT NULL,
    elapsed_seconds INT NOT NULL DEFAULT 0,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (item_id),
    CONSTRAINT fk_rq_subjective_drafts_item FOREIGN KEY (item_id) REFERENCES rq_subjective_items(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS rq_subjective_attempts (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    item_id VARCHAR(191) NOT NULL,
    answer JSON NOT NULL,
    elapsed_seconds INT NOT NULL DEFAULT 0,
    rating VARCHAR(16) NULL,
    submitted_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    INDEX idx_rq_subjective_attempts_item_time (item_id, submitted_at),
    CONSTRAINT fk_rq_subjective_attempts_item FOREIGN KEY (item_id) REFERENCES rq_subjective_items(id) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

INSERT INTO rq_app_versions (version, title, description, changes, released_at)
VALUES (
    '0.11.0',
    '三科练习与主观题作答',
    '按综合知识、案例分析和论文组织题库，并保存主观题草稿与历次作答。',
    JSON_ARRAY('三科独立练习入口', '案例按小问作答', '论文结构化写作', '服务端草稿与历史记录'),
    '2026-07-22 18:00:00'
)
ON DUPLICATE KEY UPDATE title=VALUES(title), description=VALUES(description), changes=VALUES(changes), released_at=VALUES(released_at);
