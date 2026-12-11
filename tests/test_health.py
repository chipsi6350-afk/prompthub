from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

from app import db
from app.main import app

# TestClient без "with" не запускает lifespan, поэтому реальная база не нужна
client = TestClient(app)


def test_health_ok(monkeypatch):
    monkeypatch.setattr(db, "check_db", lambda: None)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_database_down(monkeypatch):
    def fail():
        raise SQLAlchemyError("down")

    monkeypatch.setattr(db, "check_db", fail)
    assert client.get("/health").status_code == 503
