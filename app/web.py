"""Общие части веб-интерфейса."""

from pathlib import Path
from typing import Any

from fastapi import Request
from fastapi.templating import Jinja2Templates

from app import security, users

COOKIE_NAME = "session"

templates = Jinja2Templates(directory=Path(__file__).with_name("templates"))


def current_user(request: Request) -> dict[str, Any] | None:
    user_id = security.read_token(request.cookies.get(COOKIE_NAME, ""))
    return users.find_by_id(user_id) if user_id else None
