# 系统架构设计师题库

一个面向个人学习与长期维护的软考高级题库。应用采用 React + TypeScript 前端、Go REST API 与 MySQL 数据库；原始 PDF/OCR 提取工具继续作为独立的数据生产流程保留。

## 技术结构

```text
frontend/                  React 19 + TypeScript + Vite
backend/cmd/server/        Go API 服务
backend/cmd/migrate/       MySQL 数据库迁移命令
backend/cmd/importer/      标准 JSON 题库导入命令
backend/cmd/dbstatus/      MySQL 题库状态只读检查
backend/internal/          领域模型、API、内存/MySQL 存储实现
backend/migrations/        按版本排列的数据库迁移
backend/schema/            新数据库完整建表快照
backend/seed/              1003 道可刷题目的标准 JSON 种子
data/                      OCR、文本语料、待校验题目与人工校订清单
scripts/                   PDF 提取、校订应用与 Anki 构建脚本
web/                       旧版单文件 UI 原型，仅作设计对照
CHANGELOG.md               面向人的版本变化摘要
docs/VERSIONING.md         版本发布与记录流程
```

## 本地开发

要求：Go 1.23+、Node.js 18.17+。推荐 Node.js 20 LTS。

后端默认读取 `backend/.env`。首次联调建议使用内存题库，不访问 MySQL：

```powershell
cd backend
$env:STORE_DRIVER="memory"
go run ./cmd/server
```

另开一个终端启动 React：

```powershell
cd frontend
npm install
npm run dev
```

浏览器访问 `http://127.0.0.1:5173`。Vite 会把 `/api` 转发到 `http://127.0.0.1:8080`。

## MySQL 初始化

真实连接配置只放在被 Git 忽略的 `backend/.env`。仓库中的 `backend/.env.example` 不包含密码。

确认目标库后，显式执行迁移和题库导入：

```powershell
cd backend
go run ./cmd/migrate
go run ./cmd/importer
go run ./cmd/server
```

所有业务表使用 `rq_` 前缀。迁移命令会通过 `rq_schema_migrations` 记录已执行文件，不会重复执行。

完整表结构与 ER 图见 [MySQL 数据库设计](docs/database.md)。首次创建空库也可以直接执行 [full_schema.sql](backend/schema/full_schema.sql)，已有环境升级仍应使用迁移命令。

导入完成后可以核对来源、草稿、正式题和学习记录数量：

```powershell
go run ./cmd/dbstatus
```

## 可选本地 MySQL

安装 Docker 后，可以只启动本地数据库：

```powershell
docker compose up -d mysql
```

将 `backend/.env.example` 复制为本地 `backend/.env`，并使用示例中的本地连接参数。

## 验证

```powershell
cd backend
go test ./...

cd ../frontend
npm run build
```

## 题目校订与 Anki

正式题的修订记录保存在 `data/question-curation-v1.json`，OCR 复原批次保存在 `data/question-recovery-batch-1.json`，原始 OCR 内容继续保留在每题的 `rawBlock` 中。修改清单后，在仓库根目录执行：

```powershell
python scripts/apply_question_curation.py --check
python scripts/apply_question_curation.py
python scripts/apply_question_recovery.py --check
python scripts/apply_question_recovery.py
python scripts/classify_draft_questions.py
python scripts/audit_source_coverage.py
python -m pip install -r scripts/requirements-anki.txt
python scripts/build_personal_anki.py
```

2017-2022 年题目的自动恢复与人工校正规则集中在 `scripts/recover_modern_questions.py`。脚本默认只生成审计结果，确认后使用 `--apply` 合并到正式题库和草稿层：

```powershell
python scripts/recover_modern_questions.py
python scripts/recover_modern_questions.py --apply
python scripts/audit_modern_history.py
```

完整题干、A-D 选项和答案均通过校验后才会进入正式题库；依赖图表或结构残缺的题继续留在 `data/questions-draft.json`。

## 2009-2016 DOCX 历史候选题

`overtake/soft_examination` 的 2009-2016 年综合知识题先进入独立候选层；结构完整且不依赖图片的题目再通过发布脚本进入正式题库：

```powershell
git clone https://gitee.com/overtake/soft_examination.git tmp/open-source-research/overtake
python -m pip install -r scripts/requirements-history.txt
python scripts/import_overtake_history.py
python scripts/validate_overtake_history.py
python scripts/classify_overtake_history.py
python scripts/promote_overtake_history.py
python -m pip install -r scripts/requirements-anki.txt
python scripts/build_overtake_anki.py
python scripts/validate_overtake_anki.py
```

导入结果为 `data/overtake-history-drafts.json`、`data/overtake-history-sources.json` 和配套媒体文件；分类后生成 19 个知识领域子牌组。发布脚本将 `550` 道纯文本完整题合并到正式种子，并把 `50` 道依赖图片的题继续留在草稿层。质量说明见 [历史题导入报告](docs/overtake-history-import.md)，卡组与预览页面输出至 `output/anki/overtake-classified/`。

校验通过后，将基础语料与历史候选题增量写入 MySQL：

```powershell
cd backend
go run ./cmd/migrate
go run ./cmd/importer
go run ./cmd/dbstatus
```

`cmd/importer` 默认同时读取基础题源和 2009-2016 历史题源；只有导入自定义文件时才需要覆盖 `-extra-sources` 与 `-extra-drafts`。

脚本会检查题目 ID、A-D 选项、答案以及中英文知识点是否完整，再生成 `backend/seed/questions.json`。剩余草稿的分类报告写入 `docs/draft-recovery-plan.md`，Anki 构建结果写入 `output/anki/`。

## 数据原则

- 视频解析不进入题库。
- 回忆版按真实考试题收录，并单独标记“回忆真题”。
- API 列出题目时不返回答案；提交选项后才返回答案、解析与中英文知识点。
- 原始 OCR 保留来源文件、页码与原文，便于后续校对。
- 已整理题目进入 `rq_questions`，待校验草稿进入 `rq_question_drafts`，两者不会混入同一个刷题列表。
- 2024 年目前只有回忆考点和原始 OCR 页，年份筛选会显示“资料待恢复”，不会用虚构题目填补断层。
