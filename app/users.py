"""Запросы к таблице users."""

from typing import Any

from sqlalchemy import text

from app import db

FIND_BY_EMAIL = "SELECT id, email, password_hash FROM users WHERE email = :email"
FIND_BY_ID = "SELECT id, email FROM users WHERE id = :id"
CREATE = (
    "INSERT INTO users (email, password_hash) VALUES (:email, :password_hash) "
    "ON CONFLICT (email) DO NOTHING RETURNING id"
)


def find_by_email(email: str) -> dict[str, Any] | None:
    with db.engine.connect() as connection:
        row = connection.execute(text(FIND_BY_EMAIL), {"email": email}).mappings().first()
    return dict(row) if row else None


def find_by_id(user_id: int) -> dict[str, Any] | None:
    with db.engine.connect() as connection:
        row = connection.execute(text(FIND_BY_ID), {"id": user_id}).mappings().first()
    return dict(row) if row else None


def create(email: str, password_hash: str) -> int | None:
    """Возвращает id нового пользователя или None, если email занят."""
    with db.engine.begin() as connection:
        params = {"email": email, "password_hash": password_hash}
        return connection.execute(text(CREATE), params).scalar()
