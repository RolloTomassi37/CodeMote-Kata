# CodeMote Kata

个人代码练习与可维护应用集合。当前仓库的第一个完整项目是一个面向软考高级“系统架构设计师”的本地题库。

## 当前项目

### 系统架构设计师题库

题库采用 React + TypeScript、Go REST API 和 MySQL，支持真题筛选、作答解析、收藏、学习统计、复习难度和版本记录。

- 60 条 PDF 来源记录，其中 26 条为规范来源
- 103 道待校验草稿
- 39 道可直接练习的正式题
- 正式题、草稿和来源均通过 `source_id` 保持可追溯关系

[进入项目文档](./ruankao-question-bank/README.md) · [数据库设计](./ruankao-question-bank/docs/database.md) · [版本记录](./ruankao-question-bank/CHANGELOG.md)

![题库桌面端](./ruankao-question-bank/docs/assets/question-bank-desktop.png)

## 仓库结构

```text
ruankao-question-bank/
├── frontend/          React 19 + TypeScript + Vite
├── backend/           Go API、MySQL 迁移和数据导入命令
├── data/              可提交的来源清单与待校验草稿
├── scripts/           PDF/OCR 数据构建工具
├── docs/              数据库与版本维护说明
└── CHANGELOG.md       用户可感知的版本变化
```

## 快速验证

```powershell
cd ruankao-question-bank/backend
go test ./...

cd ../frontend
npm ci
npm run build
```

真实数据库密码只允许写在被忽略的 `backend/.env` 中。仓库只提供脱敏的 `.env.example`。
