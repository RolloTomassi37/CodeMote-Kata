INSERT INTO rq_app_versions (version, title, description, changes, released_at)
VALUES (
    '0.9.0',
    '专注刷题工作台',
    '参考学习平台原型重构刷题界面，提升题目阅读、进度感知与移动端操作体验。',
    JSON_ARRAY(
        '新增学习导航、顶部路径与专注模式状态',
        '重构题目卡、筛选工具栏和提交反馈流程',
        '新增计时器、分页答题卡与学习表现面板',
        '适配桌面、平板、手机及明暗主题'
    ),
    '2026-07-21 23:00:00'
)
ON DUPLICATE KEY UPDATE
    title = VALUES(title),
    description = VALUES(description),
    changes = VALUES(changes),
    released_at = VALUES(released_at);
