"""Точка входа приложения PromptHub."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import SQLAlchemyError

from app import auth, db, prompt_routes
from app.web import current_user, templates

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("prompthub")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    db.init_db()
    logger.info("Database schema is ready")
    yield


app = FastAPI(title="PromptHub", version="0.6.0", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=Path(__file__).with_name("static")), name="static")
app.include_router(auth.router)
app.include_router(prompt_routes.router)


@app.get("/", response_class=HTMLResponse)
def index(request: Request) -> HTMLResponse:
    context = {"user": current_user(request)}
    return templates.TemplateResponse(request, "index.html", context)


@app.get("/health")
def health() -> dict[str, str]:
    try:
        db.check_db()
    except SQLAlchemyError as error:
        logger.error("Database is unavailable: %s", error)
        raise HTTPException(status_code=503, detail="Database is unavailable") from error
    return {"status": "ok"}
