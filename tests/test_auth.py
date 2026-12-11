import pytest
from fastapi.testclient import TestClient

from app import security, users
from app.main import app


@pytest.fixture
def client(monkeypatch):
    """Клиент с хранилищем пользователей в памяти вместо базы."""
    store = {}

    def create(email, password_hash):
        if email in store:
            return None
        store[email] = {"id": len(store) + 1, "email": email, "password_hash": password_hash}
        return store[email]["id"]

    monkeypatch.setattr(users, "create", create)
    monkeypatch.setattr(users, "find_by_email", store.get)
    monkeypatch.setattr(
        users, "find_by_id", lambda uid: next((u for u in store.values() if u["id"] == uid), None)
    )
    return TestClient(app)


FORM = {"email": "user@example.com", "password": "secret-password"}


def test_password_is_hashed():
    stored = security.hash_password("secret-password")
    assert "secret-password" not in stored
    assert security.verify_password("secret-password", stored)
    assert not security.verify_password("wrong", stored)


def test_bad_token_is_rejected():
    assert security.read_token("not-a-token") is None


def test_register_signs_in(client):
    response = client.post("/register", data=FORM)
    assert response.status_code == 200
    assert "user@example.com" in response.text


def test_duplicate_email(client):
    client.post("/register", data=FORM)
    assert client.post("/register", data=FORM).status_code == 409


def test_short_password(client):
    response = client.post("/register", data={**FORM, "password": "123"})
    assert response.status_code == 400


def test_login_and_logout(client):
    client.post("/register", data=FORM)
    client.post("/logout")
    assert "user@example.com" not in client.get("/").text
    assert client.post("/login", data={**FORM, "password": "wrong"}).status_code == 401
    assert "user@example.com" in client.post("/login", data=FORM).text
