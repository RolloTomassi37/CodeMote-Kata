INSERT INTO rq_app_versions (version, title, description, changes, released_at)
VALUES (
    '0.5.0',
    'OCR 复原第一批',
    '分类 103 个 OCR 草稿块，并对照原 PDF 复原第一批题目。',
    JSON_ARRAY(
        '新增 OCR 草稿分类与复原报告',
        '复原 29 道题，正式题增至 69 道',
        '新增题目补齐中英文知识点',
        '生成 Anki V4 OCR 复原版'
    ),
    '2026-07-21 12:00:00'
)
ON DUPLICATE KEY UPDATE
    title = VALUES(title),
    description = VALUES(description),
    changes = VALUES(changes),
    released_at = VALUES(released_at);
