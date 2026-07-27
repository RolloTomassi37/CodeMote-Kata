CREATE TABLE IF NOT EXISTS rq_ai_explanations (
    question_id VARCHAR(191) NOT NULL,
    provider VARCHAR(32) NOT NULL,
    model VARCHAR(64) NOT NULL,
    prompt_version SMALLINT UNSIGNED NOT NULL,
    content LONGTEXT NOT NULL,
    generated_at DATETIME NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (question_id, provider, model, prompt_version),
    INDEX idx_rq_ai_explanations_generated_at (generated_at),
    CONSTRAINT fk_rq_ai_explanations_question
        FOREIGN KEY (question_id) REFERENCES rq_questions(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

INSERT INTO rq_app_versions (version, title, description, changes, released_at)
VALUES (
    '0.12.0',
    'DeepSeek AI 题目解析',
    '答题后可按需生成结构化 AI 深度解析，并将结果缓存到 MySQL。',
    JSON_ARRAY(
        '服务端安全调用 DeepSeek API',
        '按题目、模型和提示词版本缓存解析',
        '新增考点、选项判断、解题思路与易错点面板',
        '支持手动重新生成'
    ),
    '2026-07-23 20:00:00'
)
ON DUPLICATE KEY UPDATE
    title=VALUES(title),
    description=VALUES(description),
    changes=VALUES(changes),
    released_at=VALUES(released_at);
