from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from app import prompt_routes, prompts
from app.builder import build_prompt
from app.main import app

client = TestClient(app, follow_redirects=False)

AUTHOR = {"id": 1, "email": "author@example.com"}
STRANGER = {"id": 2, "email": "other@example.com"}


def make_prompt(is_public):
    version = {"number": 1, "body": "<b>text</b>", "created_at": datetime(2026, 12, 8)}
    return {
        "id": 5,
        "author_id": 1,
        "title": "Title",
        "is_public": is_public,
        "tags": "python",
        "versions": [version],
    }


def sign_in(monkeypatch, user):
    monkeypatch.setattr(prompt_routes, "current_user", lambda request: user)


def test_parse_tags():
    assert prompts.parse_tags(" Python, api ,python,, ") == ["python", "api"]


def test_like_pattern_escapes_wildcards():
    assert prompts.like_pattern("50%_a") == "%50\\%\\_a%"


def test_builder_skips_empty_fields():
    assert build_prompt({"task": "Сделай API", "goal": "  "}) == "Задача:\nСделай API"


def test_anonymous_cannot_create(monkeypatch):
    sign_in(monkeypatch, None)
    response = client.post("/prompts", data={"title": "t", "body": "b"})
    assert response.status_code == 303
    assert response.headers["location"] == "/login"


@pytest.mark.parametrize("user, status", [(AUTHOR, 200), (STRANGER, 404), (None, 404)])
def test_private_prompt_visibility(monkeypatch, user, status):
    sign_in(monkeypatch, user)
    monkeypatch.setattr(prompts, "get", lambda prompt_id: make_prompt(False))
    assert client.get("/prompts/5").status_code == status


def test_body_is_escaped(monkeypatch):
    sign_in(monkeypatch, None)
    monkeypatch.setattr(prompts, "get", lambda prompt_id: make_prompt(True))
    assert "&lt;b&gt;text&lt;/b&gt;" in client.get("/prompts/5").text


def test_stranger_cannot_delete(monkeypatch):
    deleted = []
    sign_in(monkeypatch, STRANGER)
    monkeypatch.setattr(prompts, "get", lambda prompt_id: make_prompt(True))
    monkeypatch.setattr(prompts, "delete", deleted.append)
    assert client.post("/prompts/5/delete").status_code == 404
    assert deleted == []


def test_empty_title_is_rejected(monkeypatch):
    sign_in(monkeypatch, AUTHOR)
    assert client.post("/prompts", data={"title": " ", "body": "b"}).status_code == 400
