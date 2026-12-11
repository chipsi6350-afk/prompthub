"""Запросы к промптам, версиям и тегам."""

from typing import Any

from sqlalchemy import Connection, text

from app import db

MAX_TAGS = 10

SEARCH = """
SELECT p.id, p.title, p.is_public,
       COALESCE(string_agg(t.name, ',' ORDER BY t.name), '') AS tags
FROM prompts p
JOIN LATERAL (
    SELECT body FROM prompt_versions WHERE prompt_id = p.id ORDER BY number DESC LIMIT 1
) cur ON TRUE
LEFT JOIN prompt_tags pt ON pt.prompt_id = p.id
LEFT JOIN tags t ON t.id = pt.tag_id
WHERE (p.is_public OR p.author_id = CAST(:user_id AS bigint))
  AND (NOT CAST(:mine AS boolean) OR p.author_id = CAST(:user_id AS bigint))
  AND (p.title ILIKE :pattern OR cur.body ILIKE :pattern OR EXISTS (
        SELECT 1 FROM prompt_tags a JOIN tags b ON b.id = a.tag_id
        WHERE a.prompt_id = p.id AND b.name ILIKE :pattern))
  AND (CAST(:tag AS text) = '' OR EXISTS (
        SELECT 1 FROM prompt_tags a JOIN tags b ON b.id = a.tag_id
        WHERE a.prompt_id = p.id AND b.name = CAST(:tag AS text)))
GROUP BY p.id
ORDER BY p.created_at DESC, p.id DESC
LIMIT 100
"""
GET = """
SELECT p.id, p.author_id, p.title, p.is_public,
       COALESCE((SELECT string_agg(t.name, ',' ORDER BY t.name)
                 FROM prompt_tags pt JOIN tags t ON t.id = pt.tag_id
                 WHERE pt.prompt_id = p.id), '') AS tags
FROM prompts p WHERE p.id = :id
"""
VERSIONS = """
SELECT number, body, created_at FROM prompt_versions
WHERE prompt_id = :id ORDER BY number DESC
"""
INSERT_PROMPT = """
INSERT INTO prompts (author_id, title, is_public)
VALUES (:author_id, :title, :is_public) RETURNING id
"""
INSERT_VERSION = """
INSERT INTO prompt_versions (prompt_id, number, body) VALUES (:id, :number, :body)
"""
LOCK_PROMPT = "SELECT id FROM prompts WHERE id = :id FOR UPDATE"
LATEST = """
SELECT number, body FROM prompt_versions WHERE prompt_id = :id ORDER BY number DESC LIMIT 1
"""
UPDATE_PROMPT = "UPDATE prompts SET title = :title, is_public = :is_public WHERE id = :id"
DELETE_PROMPT = "DELETE FROM prompts WHERE id = :id"
CLEAR_TAGS = "DELETE FROM prompt_tags WHERE prompt_id = :id"
INSERT_TAG = "INSERT INTO tags (name) VALUES (:name) ON CONFLICT (name) DO NOTHING"
LINK_TAG = """
INSERT INTO prompt_tags (prompt_id, tag_id)
SELECT :id, id FROM tags WHERE name = :name
"""


def parse_tags(raw: str) -> list[str]:
    """Превращает строку "Python, API" в список без повторов."""
    names = (part.strip().lower()[:50].strip() for part in raw.split(","))
    return list(dict.fromkeys(name for name in names if name))[:MAX_TAGS]


def like_pattern(query: str) -> str:
    """Экранирует служебные символы LIKE, чтобы искать их буквально."""
    escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def search(user_id: int, query: str = "", tag: str = "", mine: bool = False) -> list[dict]:
    params = {"user_id": user_id, "pattern": like_pattern(query), "tag": tag, "mine": mine}
    with db.engine.connect() as connection:
        return [dict(row) for row in connection.execute(text(SEARCH), params).mappings()]


def get(prompt_id: int) -> dict[str, Any] | None:
    """Возвращает промпт со всеми версиями, новые идут первыми."""
    with db.engine.connect() as connection:
        row = connection.execute(text(GET), {"id": prompt_id}).mappings().first()
        if row is None:
            return None
        versions = connection.execute(text(VERSIONS), {"id": prompt_id}).mappings()
        return {**row, "versions": [dict(version) for version in versions]}


def _set_tags(connection: Connection, prompt_id: int, tags: list[str]) -> None:
    connection.execute(text(CLEAR_TAGS), {"id": prompt_id})
    # Сортировка не даёт двум транзакциям заблокировать друг друга на тегах
    for name in sorted(tags):
        connection.execute(text(INSERT_TAG), {"name": name})
        connection.execute(text(LINK_TAG), {"id": prompt_id, "name": name})


def create(author_id: int, title: str, body: str, tags: list[str], is_public: bool) -> int:
    with db.engine.begin() as connection:
        params = {"author_id": author_id, "title": title, "is_public": is_public}
        prompt_id = connection.execute(text(INSERT_PROMPT), params).scalar_one()
        connection.execute(text(INSERT_VERSION), {"id": prompt_id, "number": 1, "body": body})
        _set_tags(connection, prompt_id, tags)
    return prompt_id


def update(prompt_id: int, title: str, body: str, tags: list[str], is_public: bool) -> None:
    """Обновляет промпт. Новая версия появляется, только если изменился текст."""
    with db.engine.begin() as connection:
        connection.execute(text(LOCK_PROMPT), {"id": prompt_id})
        params = {"id": prompt_id, "title": title, "is_public": is_public}
        connection.execute(text(UPDATE_PROMPT), params)
        latest = connection.execute(text(LATEST), {"id": prompt_id}).mappings().one()
        if latest["body"] != body:
            version = {"id": prompt_id, "number": latest["number"] + 1, "body": body}
            connection.execute(text(INSERT_VERSION), version)
        _set_tags(connection, prompt_id, tags)


def delete(prompt_id: int) -> None:
    with db.engine.begin() as connection:
        connection.execute(text(DELETE_PROMPT), {"id": prompt_id})
