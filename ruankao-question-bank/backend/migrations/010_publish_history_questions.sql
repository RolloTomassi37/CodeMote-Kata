INSERT INTO rq_app_versions (version, title, description, changes, released_at)
VALUES (
    '0.10.0',
    '历史真题连续年份发布',
    '将 2009-2016 年结构完整且不依赖图片的历史真题发布到可刷题库，并明确展示尚待恢复的年份。',
    JSON_ARRAY(
        '发布 550 道 2009-2016 年纯文本历史真题',
        '保留 50 道图表或图片选项题在草稿层继续修复',
        '年份筛选连续展示 2009-2025 年覆盖状态',
        '将 2024 年标记为资料待恢复而非假装已有完整题目'
    ),
    '2026-07-22 12:00:00'
)
ON DUPLICATE KEY UPDATE
    title = VALUES(title),
    description = VALUES(description),
    changes = VALUES(changes),
    released_at = VALUES(released_at);
