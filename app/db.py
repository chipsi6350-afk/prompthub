"""Подключение к базе данных."""

import os
from pathlib import Path

from sqlalchemy import create_engine, text

DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql+psycopg://prompthub:prompthub@localhost:5432/prompthub"
)
SCHEMA_PATH = Path(__file__).with_name("schema.sql")

engine = create_engine(DATABASE_URL, pool_pre_ping=True)


def init_db() -> None:
    """Создаёт таблицы, если их ещё нет."""
    with engine.begin() as connection:
        # no_parameters: файл с несколькими командами передаётся драйверу как есть
        connection.execution_options(no_parameters=True).exec_driver_sql(
            SCHEMA_PATH.read_text(encoding="utf-8")
        )


def check_db() -> None:
    """Выбрасывает исключение, если база недоступна."""
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
