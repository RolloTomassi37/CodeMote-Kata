SET @add_knowledge_zh = IF(
    (SELECT COUNT(*) FROM information_schema.columns
     WHERE table_schema = DATABASE() AND table_name = 'rq_questions' AND column_name = 'knowledge_zh') = 0,
    'ALTER TABLE rq_questions ADD COLUMN knowledge_zh LONGTEXT NULL AFTER analysis',
    'SELECT 1'
);
PREPARE rq_stmt FROM @add_knowledge_zh;
EXECUTE rq_stmt;
DEALLOCATE PREPARE rq_stmt;

SET @add_knowledge_en = IF(
    (SELECT COUNT(*) FROM information_schema.columns
     WHERE table_schema = DATABASE() AND table_name = 'rq_questions' AND column_name = 'knowledge_en') = 0,
    'ALTER TABLE rq_questions ADD COLUMN knowledge_en LONGTEXT NULL AFTER knowledge_zh',
    'SELECT 1'
);
PREPARE rq_stmt FROM @add_knowledge_en;
EXECUTE rq_stmt;
DEALLOCATE PREPARE rq_stmt;

UPDATE rq_questions SET knowledge_zh = '' WHERE knowledge_zh IS NULL;
UPDATE rq_questions SET knowledge_en = '' WHERE knowledge_en IS NULL;

ALTER TABLE rq_questions
    MODIFY COLUMN knowledge_zh LONGTEXT NOT NULL,
    MODIFY COLUMN knowledge_en LONGTEXT NOT NULL;

-- Replace the old OCR block that merged questions 16 and 17. The importer
-- overwrites these temporary clones with the reviewed content immediately
-- after migration. Existing attempts are retained as question 16 attempts.
INSERT INTO rq_questions
(id, exam_year, season, subject, question_number, topic, is_recall, verified, status,
 stem, answer, analysis, knowledge_zh, knowledge_en, source, source_id, source_page, raw_block)
SELECT '2021-下半年-综合资料-38c4e4341e-p0006-q16', exam_year, season, subject, '第 16 题', topic,
       is_recall, verified, status, stem, 'A', analysis, knowledge_zh, knowledge_en,
       source, source_id, source_page, raw_block
FROM rq_questions WHERE id = '2021-下半年-综合资料-38c4e4341e-p0006-q16&17'
ON DUPLICATE KEY UPDATE id = VALUES(id);

INSERT INTO rq_questions
(id, exam_year, season, subject, question_number, topic, is_recall, verified, status,
 stem, answer, analysis, knowledge_zh, knowledge_en, source, source_id, source_page, raw_block)
SELECT '2021-下半年-综合资料-38c4e4341e-p0006-q17', exam_year, season, subject, '第 17 题', topic,
       is_recall, verified, status, stem, 'D', analysis, knowledge_zh, knowledge_en,
       source, source_id, source_page, raw_block
FROM rq_questions WHERE id = '2021-下半年-综合资料-38c4e4341e-p0006-q16&17'
ON DUPLICATE KEY UPDATE id = VALUES(id);

INSERT INTO rq_question_options (question_id, option_key, content, display_order)
SELECT '2021-下半年-综合资料-38c4e4341e-p0006-q16', option_key, content, display_order
FROM rq_question_options WHERE question_id = '2021-下半年-综合资料-38c4e4341e-p0006-q16&17'
ON DUPLICATE KEY UPDATE content = VALUES(content), display_order = VALUES(display_order);

INSERT INTO rq_question_options (question_id, option_key, content, display_order)
SELECT '2021-下半年-综合资料-38c4e4341e-p0006-q17', option_key, content, display_order
FROM rq_question_options WHERE question_id = '2021-下半年-综合资料-38c4e4341e-p0006-q16&17'
ON DUPLICATE KEY UPDATE content = VALUES(content), display_order = VALUES(display_order);

UPDATE rq_attempts
SET question_id = '2021-下半年-综合资料-38c4e4341e-p0006-q16'
WHERE question_id = '2021-下半年-综合资料-38c4e4341e-p0006-q16&17';

INSERT INTO rq_favorites (question_id, created_at)
SELECT '2021-下半年-综合资料-38c4e4341e-p0006-q16', f.created_at
FROM rq_favorites f WHERE f.question_id = '2021-下半年-综合资料-38c4e4341e-p0006-q16&17'
ON DUPLICATE KEY UPDATE question_id = VALUES(question_id);

DELETE FROM rq_questions WHERE id = '2021-下半年-综合资料-38c4e4341e-p0006-q16&17';

INSERT INTO rq_app_versions (version, title, description, changes, released_at)
VALUES (
    '0.4.0',
    '题目校订与双语知识点',
    '逐页核对正式题并补充中英文知识点。',
    JSON_ARRAY(
        '修正题干、选项、答案与解析中的 OCR 错误',
        '将 2021 年第 16、17 题拆分为两道独立题',
        '答题后展示中文与英文知识点',
        'Anki 卡组同步双语内容'
    ),
    '2026-07-20 12:00:00'
)
ON DUPLICATE KEY UPDATE title=VALUES(title), description=VALUES(description), changes=VALUES(changes);
