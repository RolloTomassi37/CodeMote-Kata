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

全新空库也可以直接执行 [full_schema.sql](../backend/schema/full_schema.sql)。快照会登记其已包含的迁移版本，后续可以继续运行 `cmd/migrate` 增量升级。不要修改已经执行过的迁移。

## 数据分层

| 表 | 用途 | 当前数据量 |
| --- | --- | ---: |
| `rq_sources` | PDF 来源、年份、科目、回忆版及规范来源标记 | 60 |
| `rq_question_drafts` | OCR 自动切分后等待人工整理的题目 | 103 |
| `rq_questions` | 可以进入刷题 API 的正式题目 | 39 |
| `rq_question_options` | 正式题的选项 | 156 |
| `rq_attempts` | 每次作答、正确性和复习难度 | 动态 |
| `rq_favorites` | 收藏题目 | 动态 |
| `rq_app_versions` | 前端版本记录页面的数据来源 | 3 |
| `rq_schema_migrations` | 已执行的迁移文件 | 3 |

草稿不会直接出现在刷题 API。人工校验后应将题目写入 `rq_questions` 与 `rq_question_options`，保留原草稿和来源记录以便追溯。

## 关系图

```mermaid
erDiagram
    rq_sources ||--o{ rq_question_drafts : contains
    rq_sources ||--o{ rq_questions : verifies
    rq_questions ||--|{ rq_question_options : has
    rq_questions ||--o{ rq_attempts : answered
    rq_questions ||--o| rq_favorites : favorited

    rq_sources {
        varchar id PK
        smallint exam_year
        varchar subject
        boolean canonical
        boolean is_recall
    }
    rq_question_drafts {
        varchar id PK
        varchar source_id FK
        varchar status
        json options
    }
    rq_questions {
        varchar id PK
        varchar source_id FK
        text stem
        varchar answer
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
```

## 配置与安全

真实连接参数只放在 `backend/.env`，该文件已加入 `.gitignore`。提交到 Git 的 `backend/.env.example` 只能保留占位值。

部署时应创建专用 MySQL 用户，并仅授予题库数据库或 `rq_` 表所需权限，不要让应用长期使用 `root`。
