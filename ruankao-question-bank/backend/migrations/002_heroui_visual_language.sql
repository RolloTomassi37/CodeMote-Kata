INSERT INTO rq_app_versions (version, title, description, changes, released_at)
VALUES (
    '0.2.0',
    'HeroUI 视觉规范',
    '以 HeroUI 的语义层级与可访问交互原则优化 React 刷题界面。',
    JSON_ARRAY('统一语义化按钮与状态标签', '优化深色表面层次与焦点反馈', '增加移动端版本入口', '保持题库沉浸式主面板'),
    '2026-07-20 00:00:00'
)
ON DUPLICATE KEY UPDATE title=VALUES(title), description=VALUES(description), changes=VALUES(changes);
