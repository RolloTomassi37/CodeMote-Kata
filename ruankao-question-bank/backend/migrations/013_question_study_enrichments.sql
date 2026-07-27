CREATE TABLE IF NOT EXISTS rq_question_enrichments (
    question_id VARCHAR(191) NOT NULL,
    provider VARCHAR(32) NOT NULL,
    model VARCHAR(64) NOT NULL,
    prompt_version SMALLINT UNSIGNED NOT NULL,
    schema_version SMALLINT UNSIGNED NOT NULL,
    source_hash CHAR(64) NOT NULL,
    content JSON NULL,
    status VARCHAR(16) NOT NULL,
    error_message TEXT NULL,
    attempt_count INT UNSIGNED NOT NULL DEFAULT 1,
    generated_at DATETIME NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (question_id, provider, model, prompt_version),
    INDEX idx_rq_question_enrichments_status (status, generated_at),
    INDEX idx_rq_question_enrichments_question (question_id, source_hash, status),
    CONSTRAINT fk_rq_question_enrichments_question
        FOREIGN KEY (question_id) REFERENCES rq_questions(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

INSERT INTO rq_app_versions (version, title, description, changes, released_at)
VALUES (
    '0.13.0',
    'Focus Sheet 全题双语富化',
    '为正式选择题建立可断点续跑的结构化中文深度解析与英文技术说明数据层。',
    JSON_ARRAY(
        '新增题目富化版本表与题目内容哈希',
        '支持生成成功、失败和重试状态记录',
        '支持从 MySQL 导出 Focus Sheet 卡组数据',
        '题目校订后自动识别并重新生成过期解析'
    ),
    '2026-07-23 21:00:00'
)
ON DUPLICATE KEY UPDATE
    title=VALUES(title),
    description=VALUES(description),
    changes=VALUES(changes),
    released_at=VALUES(released_at);
