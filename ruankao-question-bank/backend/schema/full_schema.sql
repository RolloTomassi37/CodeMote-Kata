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
    paragraph_count INT NOT NULL DEFAULT 0,
    source_repository VARCHAR(1024) NOT NULL DEFAULT '',
    source_revision VARCHAR(64) NOT NULL DEFAULT '',
    source_license VARCHAR(64) NOT NULL DEFAULT '',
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
    primary_category VARCHAR(128) NOT NULL DEFAULT '',
    categories JSON NULL,
    category_en VARCHAR(128) NOT NULL DEFAULT '',
    question_type VARCHAR(64) NOT NULL DEFAULT '',
    question_type_en VARCHAR(128) NOT NULL DEFAULT '',
    classification JSON NULL,
    topic_heuristic VARCHAR(128) NOT NULL DEFAULT '',
    is_recall BOOLEAN NOT NULL DEFAULT FALSE,
    verified BOOLEAN NOT NULL DEFAULT FALSE,
    status VARCHAR(32) NOT NULL DEFAULT '待校验',
    stem TEXT NOT NULL,
    answer VARCHAR(16) NOT NULL,
    analysis LONGTEXT NOT NULL,
    knowledge_zh LONGTEXT NOT NULL,
    knowledge_en LONGTEXT NOT NULL,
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
    question_media JSON NULL,
    option_media JSON NULL,
    analysis_media JSON NULL,
    answer VARCHAR(32) NOT NULL,
    analysis LONGTEXT NOT NULL,
    source VARCHAR(512) NOT NULL,
    source_page INT NOT NULL DEFAULT 0,
    raw_block LONGTEXT NOT NULL,
    source_repository VARCHAR(1024) NOT NULL DEFAULT '',
    source_revision VARCHAR(64) NOT NULL DEFAULT '',
    source_path VARCHAR(1024) NOT NULL DEFAULT '',
    source_paragraph_start INT NOT NULL DEFAULT 0,
    source_paragraph_end INT NOT NULL DEFAULT 0,
    corrections JSON NULL,
    transcription VARCHAR(64) NOT NULL DEFAULT '',
    source_license VARCHAR(64) NOT NULL DEFAULT '',
    duplicate_of VARCHAR(191) NOT NULL DEFAULT '',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    INDEX idx_rq_drafts_review (status, verified, exam_year),
    INDEX idx_rq_drafts_source (source_id),
    INDEX idx_rq_drafts_category (primary_category),
    INDEX idx_rq_drafts_question_type (question_type),
    INDEX idx_rq_drafts_revision (source_revision),
    INDEX idx_rq_drafts_duplicate (duplicate_of),
    CONSTRAINT fk_rq_drafts_source FOREIGN KEY (source_id) REFERENCES rq_sources(id) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS rq_users (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    username VARCHAR(64) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_rq_users_username (username)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS rq_sessions (
    token_hash CHAR(64) NOT NULL,
    user_id BIGINT UNSIGNED NOT NULL,
    expires_at DATETIME NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (token_hash),
    INDEX idx_rq_sessions_user (user_id),
    INDEX idx_rq_sessions_expires (expires_at),
    CONSTRAINT fk_rq_sessions_user FOREIGN KEY (user_id) REFERENCES rq_users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS rq_attempts (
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
    INDEX idx_rq_account_attempts_user_question_id (user_id, question_id, id),
    CONSTRAINT fk_rq_attempts_user FOREIGN KEY (user_id) REFERENCES rq_users(id) ON DELETE CASCADE,
    CONSTRAINT fk_rq_attempts_question FOREIGN KEY (question_id) REFERENCES rq_questions(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS rq_favorites (
    user_id BIGINT UNSIGNED NOT NULL,
    question_id VARCHAR(191) NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id, question_id),
    INDEX idx_rq_favorites_question (question_id),
    CONSTRAINT fk_rq_favorites_user FOREIGN KEY (user_id) REFERENCES rq_users(id) ON DELETE CASCADE,
    CONSTRAINT fk_rq_favorites_question FOREIGN KEY (question_id) REFERENCES rq_questions(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS rq_practice_sessions (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    user_id BIGINT UNSIGNED NOT NULL,
    mode VARCHAR(16) NOT NULL,
    profile VARCHAR(16) NOT NULL,
    exam_year SMALLINT NOT NULL DEFAULT 0,
    topic VARCHAR(128) NOT NULL DEFAULT '',
    recall_only BOOLEAN NOT NULL DEFAULT FALSE,
    favorite_only BOOLEAN NOT NULL DEFAULT FALSE,
    random_seed BIGINT NOT NULL,
    question_count SMALLINT NOT NULL DEFAULT 50,
    fallback_count SMALLINT NOT NULL DEFAULT 0,
    current_index SMALLINT NOT NULL DEFAULT 0,
    status VARCHAR(16) NOT NULL DEFAULT 'active',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    INDEX idx_rq_practice_sessions_user_status (user_id, status, updated_at),
    CONSTRAINT fk_rq_practice_sessions_user FOREIGN KEY (user_id) REFERENCES rq_users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS rq_practice_session_items (
    session_id BIGINT UNSIGNED NOT NULL,
    position SMALLINT NOT NULL,
    question_id VARCHAR(191) NOT NULL,
    attempt_id BIGINT UNSIGNED NULL,
    PRIMARY KEY (session_id, position),
    UNIQUE KEY uk_rq_practice_session_question (session_id, question_id),
    INDEX idx_rq_practice_items_question (question_id),
    INDEX idx_rq_practice_items_attempt (attempt_id),
    CONSTRAINT fk_rq_practice_items_session FOREIGN KEY (session_id) REFERENCES rq_practice_sessions(id) ON DELETE CASCADE,
    CONSTRAINT fk_rq_practice_items_question FOREIGN KEY (question_id) REFERENCES rq_questions(id) ON DELETE CASCADE,
    CONSTRAINT fk_rq_practice_items_attempt FOREIGN KEY (attempt_id) REFERENCES rq_attempts(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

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
    user_id BIGINT UNSIGNED NOT NULL,
    item_id VARCHAR(191) NOT NULL,
    answer JSON NOT NULL,
    elapsed_seconds INT NOT NULL DEFAULT 0,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id, item_id),
    CONSTRAINT fk_rq_subjective_drafts_user FOREIGN KEY (user_id) REFERENCES rq_users(id) ON DELETE CASCADE,
    CONSTRAINT fk_rq_subjective_drafts_item FOREIGN KEY (item_id) REFERENCES rq_subjective_items(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS rq_subjective_attempts (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    user_id BIGINT UNSIGNED NOT NULL,
    item_id VARCHAR(191) NOT NULL,
    answer JSON NOT NULL,
    elapsed_seconds INT NOT NULL DEFAULT 0,
    rating VARCHAR(16) NULL,
    submitted_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    INDEX idx_rq_subjective_attempts_user_time (user_id, submitted_at),
    INDEX idx_rq_subjective_attempts_item_time (item_id, submitted_at),
    CONSTRAINT fk_rq_subjective_attempts_user FOREIGN KEY (user_id) REFERENCES rq_users(id) ON DELETE CASCADE,
    CONSTRAINT fk_rq_subjective_attempts_item FOREIGN KEY (item_id) REFERENCES rq_subjective_items(id) ON DELETE RESTRICT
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
('0.3.0', 'MySQL 数据整合', '将资料来源、待校验草稿和正式题库统一纳入 MySQL 管理。', JSON_ARRAY('保存全部 PDF 来源及规范来源标记', '保存待校验与结构不完整草稿', '正式题、草稿和来源保持可追溯关联', '增加数据库状态检查命令'), '2026-07-20 01:00:00'),
('0.4.0', '题目校订与双语知识点', '逐页核对正式题并补充中英文知识点。', JSON_ARRAY('修正题干、选项、答案与解析中的 OCR 错误', '将 2021 年第 16、17 题拆分为两道独立题', '答题后展示中文与英文知识点', 'Anki 卡组同步双语内容'), '2026-07-20 12:00:00'),
('0.5.0', 'OCR 复原第一批', '分类 103 个 OCR 草稿块，并对照原 PDF 复原第一批题目。', JSON_ARRAY('新增 OCR 草稿分类与复原报告', '复原 29 道题，正式题增至 69 道', '新增题目补齐中英文知识点', '生成 Anki V4 OCR 复原版'), '2026-07-21 12:00:00'),
('0.6.0', '2009-2016 历史题候选库', '导入开源 DOCX 历史题，并保留图片与逐段来源信息。', JSON_ARRAY('新增 600 道历史候选题', '保存题干、选项和解析图片', '记录上游仓库版本与 DOCX 段落范围', '人工修正内容保持独立审计记录'), '2026-07-21 18:00:00'),
('0.7.0', '历史题分类与 Anki', '按知识领域和题目形式整理 2009-2016 历史候选题。', JSON_ARRAY('分类表映射 600 道历史题', '补全卷尾专业英语分类', '新增知识领域与题目形式筛选字段', '生成按知识领域分层的 Anki 卡组'), '2026-07-21 20:00:00'),
('0.8.0', '2017-2022 真题恢复', '恢复现代年份选择题，并将不完整题继续隔离在草稿层。', JSON_ARRAY('恢复 2017-2022 年 409 道完整选择题候选', '修正重复选项、组合填空题干和 OCR 错字', '为恢复题补充中英文知识点', '保留 41 道图表或结构残缺题供后续复原'), '2026-07-21 22:00:00'),
('0.9.0', '专注刷题工作台', '参考学习平台原型重构刷题界面，提升题目阅读、进度感知与移动端操作体验。', JSON_ARRAY('新增学习导航、顶部路径与专注模式状态', '重构题目卡、筛选工具栏和提交反馈流程', '新增计时器、分页答题卡与学习表现面板', '适配桌面、平板、手机及明暗主题'), '2026-07-21 23:00:00'),
('0.10.0', '历史真题连续年份发布', '将 2009-2016 年结构完整且不依赖图片的历史真题发布到可刷题库，并明确展示尚待恢复的年份。', JSON_ARRAY('发布 550 道 2009-2016 年纯文本历史真题', '保留 50 道图表或图片选项题在草稿层继续修复', '年份筛选连续展示 2009-2025 年覆盖状态', '将 2024 年标记为资料待恢复而非假装已有完整题目'), '2026-07-22 12:00:00'),
('0.11.0', '三科练习与主观题作答', '按综合知识、案例分析和论文组织题库，并保存主观题草稿与历次作答。', JSON_ARRAY('三科独立练习入口', '案例按小问作答', '论文结构化写作', '服务端草稿与历史记录'), '2026-07-22 18:00:00'),
('0.12.0', 'DeepSeek AI 题目解析', '答题后可按需生成结构化 AI 深度解析，并将结果缓存到 MySQL。', JSON_ARRAY('服务端安全调用 DeepSeek API', '按题目、模型和提示词版本缓存解析', '新增考点、选项判断、解题思路与易错点面板', '支持手动重新生成'), '2026-07-23 20:00:00'),
('0.13.0', 'Focus Sheet 全题双语富化', '为正式选择题建立结构化中文深度解析与英文技术说明数据层。', JSON_ARRAY('新增题目富化版本表', '支持断点续跑与失败重试', '从 MySQL 导出 Focus Sheet 数据', '题目变化后自动识别过期解析'), '2026-07-23 21:00:00'),
('0.14.0', '账号与收藏隔离', '新增注册、登录和服务端会话，收藏记录按账号独立保存。', JSON_ARRAY('新增账号注册、登录、退出和当前账号接口', '密码使用 bcrypt 哈希，会话仅保存令牌摘要', '收藏使用用户与题目的联合主键', '保留升级前的全局收藏为历史表'), '2026-07-24 21:00:00'),
('0.14.1', '本地来源兼容修复', '修复本地代理或局域网地址访问时被严格来源校验误拦截的问题。', JSON_ARRAY('未知 Origin 不再主动返回 403', 'CORS 权限仍由白名单控制', '保留会话 Cookie 保护'), '2026-07-24 22:00:00'),
('0.15.0', '账号学习记录隔离', '将客观题作答、学习统计、主观题草稿和提交历史完整归属到学习账号。', JSON_ARRAY('综合知识作答与统计按账号归属', '主观题草稿按账号自动保存', '提交历史与自评防止跨账号访问', '旧记录保留在 legacy 表'), '2026-07-24 23:00:00'),
('0.15.1', '局域网开发访问', '前端与 API 开发服务监听全部网卡，支持同一局域网设备访问。', JSON_ARRAY('Vite 监听 0.0.0.0:5173', 'Go API 监听 0.0.0.0:8080', '保留本机 API 代理', '补充局域网配置说明'), '2026-07-24 23:30:00'),
('0.16.0', '智能随机组卷', '为综合知识建立可恢复的账号级 50 题随机试卷，并记忆已刷题和当前进度。', JSON_ARRAY('默认、题型考点、年份和自定义四种组卷规则', '按学习历史配比随机抽题', '最近试卷题目降权并固定顺序', '跨页面恢复答题进度'), '2026-07-24 23:50:00')
ON DUPLICATE KEY UPDATE title=VALUES(title), description=VALUES(description), changes=VALUES(changes);

INSERT IGNORE INTO rq_schema_migrations (version) VALUES
('001_initial_schema.sql'),
('002_heroui_visual_language.sql'),
('003_mysql_data_integration.sql'),
('004_bilingual_question_knowledge.sql'),
('005_ocr_recovery_batch_1.sql'),
('006_overtake_history_drafts.sql'),
('007_history_question_classification.sql'),
('008_modern_history_recovery.sql'),
('009_focused_practice_workspace.sql'),
('010_publish_history_questions.sql'),
('011_subjective_practice.sql'),
('012_deepseek_ai_explanations.sql'),
('013_question_study_enrichments.sql'),
('014_account_authentication.sql'),
('015_local_origin_compatibility.sql'),
('016_account_learning_records.sql'),
('017_lan_development_access.sql'),
('018_practice_sessions.sql');
