INSERT INTO rq_app_versions (version, title, description, changes, released_at)
VALUES (
    '0.15.1',
    '局域网开发访问',
    '前端与 API 开发服务监听全部网卡，支持同一局域网设备访问。',
    JSON_ARRAY(
        'Vite 开发服务器监听 0.0.0.0:5173',
        'Go API 监听 0.0.0.0:8080',
        '保留前端到本机 API 的代理访问',
        '补充局域网访问配置说明'
    ),
    '2026-07-24 23:30:00'
)
ON DUPLICATE KEY UPDATE
    title=VALUES(title),
    description=VALUES(description),
    changes=VALUES(changes),
    released_at=VALUES(released_at);
