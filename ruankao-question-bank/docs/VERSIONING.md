# 版本记录流程

版本变化同时保存在三个位置：

1. `CHANGELOG.md`：给开发者和自己阅读的完整变化说明。
2. `backend/migrations/*_app_version_*.sql`：写入 `rq_app_versions`，供前端“版本记录”页面展示。
3. `frontend/package.json`：当前前端应用版本号。

## 发布步骤

1. 确定版本号。修复使用补丁版本，兼容的新功能使用次版本，不兼容变化使用主版本。
2. 在 `CHANGELOG.md` 顶部增加日期、Added、Changed、Fixed 或 Removed 条目。
3. 新建一个只追加版本记录的 SQL 迁移，不修改已经执行过的迁移文件。
4. 更新 `frontend/package.json` 的 `version`。
5. 运行 `go test ./...` 和 `npm run build`。
6. 使用 Git 提交该版本；项目建立远程仓库后再创建同名标签，例如 `v0.2.0`。

## SQL 模板

```sql
INSERT INTO rq_app_versions (version, title, description, changes, released_at)
VALUES (
    '0.3.0',
    '版本标题',
    '一句话说明本版本目标。',
    JSON_ARRAY('变化一', '变化二'),
    '2026-08-01 00:00:00'
)
ON DUPLICATE KEY UPDATE title=VALUES(title);
```

已经应用到数据库的迁移文件视为不可变。若说明写错，应新增修正迁移，保证不同环境拥有相同的升级轨迹。
