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
| `rq_attempts` | 综合知识的每次作答、正确性和复习难度 | 动态 |
| `rq_favorites` | 收藏题目 | 动态 |
| `rq_papers` | 案例分析和论文试卷及来源 | 38 |
| `rq_subjective_items` | 案例与论文题（已发布 37，草稿 53） | 90 |
| `rq_subjective_working_drafts` | 每道主观题当前可覆盖的自动保存草稿 | 动态 |
| `rq_subjective_attempts` | 主观题每次正式提交的作答原文和自评 | 动态 |
| `rq_app_versions` | 前端版本记录页面的数据来源 | 11 |
| `rq_schema_migrations` | 已执行的迁移文件 | 11 |

草稿不会直接出现在刷题 API。题干、A-D 文本选项、答案和解析完整且不依赖图片的历史题可以标记“待校验”后发布；图表题继续留在草稿层。发布时将题目写入 `rq_questions` 与 `rq_question_options`，来源记录继续保留以便追溯。

主观题的提取草稿保存在 Git 中的 `data/subjective-drafts.json`，导入 MySQL 后以 `status='草稿'` 保留在 `rq_subjective_items`，便于后续修复和重新发布；练习 API 只返回 `status='已发布'` 的 37 道题。工作草稿以题目为单位覆盖保存；正式提交则向 `rq_subjective_attempts` 追加快照，因此能保留每次作答原文。

## 关系图

```mermaid
erDiagram
    rq_sources ||--o{ rq_question_drafts : contains
    rq_sources ||--o{ rq_questions : verifies
    rq_questions ||--|{ rq_question_options : has
    rq_questions ||--o{ rq_attempts : answered
    rq_questions ||--o| rq_favorites : favorited
    rq_sources ||--o{ rq_papers : supplies
    rq_papers ||--o{ rq_subjective_items : contains
    rq_subjective_items ||--o| rq_subjective_working_drafts : autosaves
    rq_subjective_items ||--o{ rq_subjective_attempts : submits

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
        varchar question_id FK
        boolean is_correct
        varchar rating
    }
    rq_favorites {
        varchar question_id PK,FK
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
        varchar item_id PK,FK
        json answer
        int elapsed_seconds
    }
    rq_subjective_attempts {
        bigint id PK
        varchar item_id FK
        json answer
        int elapsed_seconds
        varchar rating
    }
```

## 配置与安全

真实连接参数只放在 `backend/.env`，该文件已加入 `.gitignore`。提交到 Git 的 `backend/.env.example` 只能保留占位值。

部署时应创建专用 MySQL 用户，并仅授予题库数据库或 `rq_` 表所需权限，不要让应用长期使用 `root`。
