INSERT INTO rq_app_versions (version, title, description, changes, released_at)
VALUES (
    '0.14.1',
    '本地来源兼容修复',
    '修复本地代理、127.0.0.1 或局域网地址访问时被严格来源校验误拦截的问题。',
    JSON_ARRAY(
        '未知 Origin 不再被 API 主动返回 403',
        'CORS 响应头仍只授予 FRONTEND_ORIGIN 白名单',
        '保留 HttpOnly Cookie 与 SameSite 会话保护'
    ),
    '2026-07-24 22:00:00'
)
ON DUPLICATE KEY UPDATE
    title=VALUES(title),
    description=VALUES(description),
    changes=VALUES(changes),
    released_at=VALUES(released_at);
