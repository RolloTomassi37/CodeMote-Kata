INSERT INTO rq_app_versions (version, title, description, changes, released_at)
VALUES (
    '0.8.0',
    '2017-2022 真题恢复',
    '恢复现代年份选择题，并将不完整题继续隔离在草稿层。',
    JSON_ARRAY(
        '恢复 2017-2022 年 409 道完整选择题候选',
        '修正重复选项、组合填空题干和 OCR 错字',
        '为恢复题补充中英文知识点',
        '保留 41 道图表或结构残缺题供后续复原'
    ),
    '2026-07-21 22:00:00'
)
ON DUPLICATE KEY UPDATE
    title = VALUES(title),
    description = VALUES(description),
    changes = VALUES(changes),
    released_at = VALUES(released_at);
