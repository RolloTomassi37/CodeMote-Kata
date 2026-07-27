ALTER TABLE rq_question_drafts
    ADD COLUMN primary_category VARCHAR(128) NOT NULL DEFAULT '' AFTER topic,
    ADD COLUMN categories JSON NULL AFTER primary_category,
    ADD COLUMN category_en VARCHAR(128) NOT NULL DEFAULT '' AFTER categories,
    ADD COLUMN question_type VARCHAR(64) NOT NULL DEFAULT '' AFTER category_en,
    ADD COLUMN question_type_en VARCHAR(128) NOT NULL DEFAULT '' AFTER question_type,
    ADD COLUMN classification JSON NULL AFTER question_type_en,
    ADD COLUMN topic_heuristic VARCHAR(128) NOT NULL DEFAULT '' AFTER classification,
    ADD INDEX idx_rq_drafts_category (primary_category),
    ADD INDEX idx_rq_drafts_question_type (question_type);

INSERT INTO rq_app_versions (version, title, description, changes, released_at) VALUES
('0.7.0', '历史题分类与 Anki', '按知识领域和题目形式整理 2009-2016 历史候选题。',
 JSON_ARRAY('分类表映射 600 道历史题', '补全卷尾专业英语分类', '新增知识领域与题目形式筛选字段', '生成按知识领域分层的 Anki 卡组'),
 '2026-07-21 20:00:00')
ON DUPLICATE KEY UPDATE title=VALUES(title), description=VALUES(description), changes=VALUES(changes);
