# MySQL 数据库设计

题库使用 MySQL 5.7+ 或 MySQL 8.x，字符集统一为 `utf8mb4`。所有表使用 `rq_` 前缀，避免与已有业务表冲突。

## 初始化方式

推荐通过 Go 迁移命令初始化，它会在 `rq_schema_migrations` 中记录已经执行的版本：

```powershell
cd backend
go run ./cmd/migrate
go run ./cmd/importer
go run ./cmd/dbstatus
```

默认导入命令包含基础题源、2009-2016 历史题源及其候选题，因此可直接初始化全新数据库；自定义历史题文件时应成对传入 `-extra-sources` 和 `-extra-drafts`。

全新空库也可以直接执行 [full_schema.sql](../backend/schema/full_schema.sql)。快照会登记其已包含的迁移版本，后续可以继续运行 `cmd/migrate` 增量升级。不要修改已经执行过的迁移。

## 数据分层

| 表 | 用途 | 当前数据量 |
| --- | --- | ---: |
| `rq_sources` | PDF/DOCX 来源、年份、科目、上游版本及规范来源标记 | 68 |
| `rq_question_drafts` | OCR 草稿与仍依赖图片的历史候选题 | 147 |
| `rq_questions` | 可以进入刷题 API 的正式题目 | 1003 |
| `rq_question_options` | 正式题的选项 | 4012 |
| `rq_users` | 学习账号与 bcrypt 密码哈希 | 动态 |
| `rq_sessions` | 服务端会话令牌摘要与过期时间 | 动态 |
| `rq_attempts` | 按账号保存综合知识的每次作答、正确性和复习难度 | 动态 |
| `rq_practice_sessions` | 账号当前及历史 50 题随机试卷、规则、种子和当前位置 | 动态 |
| `rq_practice_session_items` | 固定保存每套试卷的题目顺序与本套作答关联 | 动态 |
| `rq_favorites` | 按账号保存的收藏题目 | 动态 |
| `rq_ai_explanations` | DeepSeek 题目解析缓存 | 动态 |
| `rq_question_enrichments` | Focus Sheet 结构化双语解析及历史版本 | 1003 条当前有效 |
| `rq_papers` | 案例分析和论文试卷及来源 | 38 |
| `rq_subjective_items` | 案例与论文题（已发布 37，草稿 53） | 90 |
| `rq_subjective_working_drafts` | 按账号保存每道主观题当前可覆盖的自动保存草稿 | 动态 |
| `rq_subjective_attempts` | 按账号保存主观题每次正式提交的作答原文和自评 | 动态 |
| `rq_app_versions` | 前端版本记录页面的数据来源 | 18 |
| `rq_schema_migrations` | 已执行的迁移文件 | 18 |

草稿不会直接出现在刷题 API。题干、A-D 文本选项、答案和解析完整且不依赖图片的历史题可以标记“待校验”后发布；图表题继续留在草稿层。发布时将题目写入 `rq_questions` 与 `rq_question_options`，来源记录继续保留以便追溯。

主观题的提取草稿保存在 Git 中的 `data/subjective-drafts.json`，导入 MySQL 后以 `status='草稿'` 保留在 `rq_subjective_items`，便于后续修复和重新发布；练习 API 只返回 `status='已发布'` 的 37 道题。工作草稿以账号和题目为单位覆盖保存；正式提交则向 `rq_subjective_attempts` 追加带账号归属的快照，因此每个账号都能独立保留历次作答原文。

`rq_ai_explanations` 服务于页面上的按需中文解析缓存；`rq_question_enrichments` 服务于全题学习资料和 Anki。后者保存固定 JSON 结构、生成状态、重试次数和题目来源哈希。题干、选项、答案、已有解析或知识点变化时，旧哈希记录不会被当作当前解析；失败结果也不能覆盖同版本、同哈希下已经成功的记录。

`rq_users` 仅保存用户名和 bcrypt 哈希；`rq_sessions` 只保存随机会话令牌的 SHA-256 摘要，不保存浏览器中的原始令牌。`rq_attempts`、`rq_subjective_working_drafts`、`rq_subjective_attempts` 和 `rq_favorites` 都带账号归属。从无账号版本升级后，旧记录保存在对应的 `*_legacy` 表供人工审计，不会错误归属给新账号。

## 关系图

```mermaid
erDiagram
    rq_sources ||--o{ rq_question_drafts : contains
    rq_sources ||--o{ rq_questions : verifies
    rq_questions ||--|{ rq_question_options : has
    rq_questions ||--o{ rq_attempts : answered
    rq_users ||--o{ rq_sessions : owns
    rq_users ||--o{ rq_attempts : owns
    rq_users ||--o{ rq_practice_sessions : owns
    rq_practice_sessions ||--|{ rq_practice_session_items : contains
    rq_questions ||--o{ rq_practice_session_items : selected
    rq_attempts ||--o| rq_practice_session_items : answers
    rq_users ||--o{ rq_favorites : owns
    rq_questions ||--o{ rq_favorites : favorited
    rq_questions ||--o{ rq_ai_explanations : explained
    rq_questions ||--o{ rq_question_enrichments : enriched
    rq_sources ||--o{ rq_papers : supplies
    rq_papers ||--o{ rq_subjective_items : contains
    rq_subjective_items ||--o| rq_subjective_working_drafts : autosaves
    rq_subjective_items ||--o{ rq_subjective_attempts : submits
    rq_users ||--o{ rq_subjective_working_drafts : owns
    rq_users ||--o{ rq_subjective_attempts : owns

    rq_sources {
        varchar id PK
        smallint exam_year
        varchar subject
        boolean canonical
        boolean is_recall
        varchar source_revision
        varchar source_license
    }
    rq_question_drafts {
        varchar id PK
        varchar source_id FK
        varchar status
        varchar primary_category
        json categories
        varchar question_type
        json options
        json question_media
        json option_media
        json analysis_media
        varchar source_revision
        json corrections
    }
    rq_questions {
        varchar id PK
        varchar source_id FK
        text stem
        varchar answer
        longtext knowledge_zh
        longtext knowledge_en
    }
    rq_question_options {
        varchar question_id PK,FK
        varchar option_key PK
        text content
    }
    rq_attempts {
        bigint id PK
        bigint user_id FK
        varchar question_id FK
        boolean is_correct
        varchar rating
    }
    rq_users {
        bigint id PK
        varchar username UK
        varchar password_hash
    }
    rq_sessions {
        char token_hash PK
        bigint user_id FK
        datetime expires_at
    }
    rq_favorites {
        bigint user_id PK,FK
        varchar question_id PK,FK
    }
    rq_practice_sessions {
        bigint id PK
        bigint user_id FK
        varchar mode
        varchar profile
        bigint random_seed
        smallint current_index
        varchar status
    }
    rq_practice_session_items {
        bigint session_id PK,FK
        smallint position PK
        varchar question_id FK
        bigint attempt_id FK
    }
    rq_ai_explanations {
        varchar question_id PK,FK
        varchar provider PK
        varchar model PK
        smallint prompt_version PK
        longtext content
        datetime generated_at
    }
    rq_question_enrichments {
        varchar question_id PK,FK
        varchar provider PK
        varchar model PK
        smallint prompt_version PK
        smallint schema_version
        char source_hash
        json content
        varchar status
        int attempt_count
        datetime generated_at
    }
    rq_papers {
        varchar id PK
        varchar source_id FK
        smallint exam_year
        varchar subject
        varchar status
    }
    rq_subjective_items {
        varchar id PK
        varchar paper_id FK
        varchar item_type
        longtext prompt
        json requirements
        json reference_answer
        json scoring_points
    }
    rq_subjective_working_drafts {
        bigint user_id PK,FK
        varchar item_id PK,FK
        json answer
        int elapsed_seconds
    }
    rq_subjective_attempts {
        bigint id PK
        bigint user_id FK
        varchar item_id FK
        json answer
        int elapsed_seconds
        varchar rating
    }
```

## 配置与安全

真实连接参数只放在 `backend/.env`，该文件已加入 `.gitignore`。提交到 Git 的 `backend/.env.example` 只能保留占位值。生产环境必须通过 HTTPS 提供服务，并设置 `SESSION_COOKIE_SECURE=true`；`FRONTEND_ORIGIN` 应只列出可信前端地址。

部署时应创建专用 MySQL 用户，并仅授予题库数据库或 `rq_` 表所需权限，不要让应用长期使用 `root`。
