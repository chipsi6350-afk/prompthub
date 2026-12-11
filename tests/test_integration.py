"""Полный сценарий на настоящем PostgreSQL. Запускается, если задан TEST_DATABASE_URL."""

import os
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from app import db
from app.main import app

URL = os.getenv("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not URL, reason="TEST_DATABASE_URL is not set")


@pytest.fixture
def clients(monkeypatch):
    monkeypatch.setattr(db, "engine", create_engine(URL))
    db.init_db()
    result = []
    for _ in range(2):
        client = TestClient(app)
        data = {"email": f"{uuid.uuid4().hex}@example.com", "password": "password123"}
        assert client.post("/register", data=data).status_code == 200
        result.append(client)
    return result


def test_prompt_lifecycle(clients):
    author, stranger = clients
    mark = uuid.uuid4().hex
    data = {"title": mark, "body": "первая", "tags": "python, api"}
    url = author.post("/prompts", data=data, follow_redirects=False)
    url = url.headers["location"]
    assert stranger.get(url).status_code == 404
    author.post(url, data={**data, "body": "вторая", "is_public": "on"})
    page = stranger.get(url).text
    assert "Версия 2" in page and "вторая" in page
    assert mark in stranger.get("/prompts", params={"q": mark}).text
    assert stranger.post(f"{url}/delete").status_code == 404
    author.post(f"{url}/delete")
    assert author.get(url).status_code == 404
