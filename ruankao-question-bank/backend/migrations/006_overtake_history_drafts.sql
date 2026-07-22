ALTER TABLE rq_sources
    ADD COLUMN paragraph_count INT NOT NULL DEFAULT 0 AFTER size_bytes,
    ADD COLUMN source_repository VARCHAR(1024) NOT NULL DEFAULT '' AFTER paragraph_count,
    ADD COLUMN source_revision VARCHAR(64) NOT NULL DEFAULT '' AFTER source_repository,
    ADD COLUMN source_license VARCHAR(64) NOT NULL DEFAULT '' AFTER source_revision;

ALTER TABLE rq_question_drafts
    ADD COLUMN question_media JSON NULL AFTER options,
    ADD COLUMN option_media JSON NULL AFTER question_media,
    ADD COLUMN analysis_media JSON NULL AFTER option_media,
    ADD COLUMN source_repository VARCHAR(1024) NOT NULL DEFAULT '' AFTER raw_block,
    ADD COLUMN source_revision VARCHAR(64) NOT NULL DEFAULT '' AFTER source_repository,
    ADD COLUMN source_path VARCHAR(1024) NOT NULL DEFAULT '' AFTER source_revision,
    ADD COLUMN source_paragraph_start INT NOT NULL DEFAULT 0 AFTER source_path,
    ADD COLUMN source_paragraph_end INT NOT NULL DEFAULT 0 AFTER source_paragraph_start,
    ADD COLUMN corrections JSON NULL AFTER source_paragraph_end,
    ADD COLUMN transcription VARCHAR(64) NOT NULL DEFAULT '' AFTER corrections,
    ADD COLUMN source_license VARCHAR(64) NOT NULL DEFAULT '' AFTER transcription,
    ADD COLUMN duplicate_of VARCHAR(191) NOT NULL DEFAULT '' AFTER source_license,
    ADD INDEX idx_rq_drafts_revision (source_revision),
    ADD INDEX idx_rq_drafts_duplicate (duplicate_of);

INSERT INTO rq_app_versions (version, title, description, changes, released_at) VALUES
('0.6.0', '2009-2016 历史题候选库', '导入开源 DOCX 历史题，并保留图片与逐段来源信息。',
 JSON_ARRAY('新增 600 道历史候选题', '保存题干、选项和解析图片', '记录上游仓库版本与 DOCX 段落范围', '人工修正内容保持独立审计记录'),
 '2026-07-21 18:00:00')
ON DUPLICATE KEY UPDATE title=VALUES(title), description=VALUES(description), changes=VALUES(changes);
