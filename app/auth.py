"""Регистрация, вход и выход."""

import logging
import os
import re
from typing import Annotated

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from app import security, users
from app.web import COOKIE_NAME, templates

logger = logging.getLogger("prompthub.auth")
router = APIRouter()

EMAIL_PATTERN = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").lower() == "true"
# Нужен, чтобы вход с несуществующим email занимал столько же времени
DUMMY_HASH = security.hash_password("dummy-password")

Field = Annotated[str, Form()]


def _form(request: Request, mode: str, error: str = "", status: int = 200) -> HTMLResponse:
    context = {"mode": mode, "error": error}
    return templates.TemplateResponse(request, "auth.html", context, status_code=status)


def _sign_in(user_id: int) -> RedirectResponse:
    response = RedirectResponse("/", status_code=303)
    response.set_cookie(
        COOKIE_NAME,
        security.create_token(user_id),
        max_age=int(security.TOKEN_TTL.total_seconds()),
        httponly=True,
        samesite="lax",
        secure=COOKIE_SECURE,
    )
    return response


@router.get("/register", response_class=HTMLResponse)
def register_page(request: Request) -> HTMLResponse:
    return _form(request, "register")


@router.post("/register")
def register(request: Request, email: Field = "", password: Field = "") -> Response:
    email = email.strip().lower()
    if len(email) > 255 or not EMAIL_PATTERN.fullmatch(email):
        return _form(request, "register", "Введите корректный email", 400)
    if not 8 <= len(password) <= 128:
        return _form(request, "register", "Пароль: от 8 до 128 символов", 400)
    user_id = users.create(email, security.hash_password(password))
    if user_id is None:
        return _form(request, "register", "Этот email уже зарегистрирован", 409)
    logger.info("User %s registered", user_id)
    return _sign_in(user_id)


@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request) -> HTMLResponse:
    return _form(request, "login")


@router.post("/login")
def login(request: Request, email: Field = "", password: Field = "") -> Response:
    user = users.find_by_email(email.strip().lower())
    stored = user["password_hash"] if user else DUMMY_HASH
    if not security.verify_password(password[:128], stored) or user is None:
        return _form(request, "login", "Неверный email или пароль", 401)
    return _sign_in(user["id"])


@router.post("/logout")
def logout() -> RedirectResponse:
    response = RedirectResponse("/", status_code=303)
    response.delete_cookie(COOKIE_NAME)
    return response
