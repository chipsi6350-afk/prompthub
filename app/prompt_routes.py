"""Страницы промптов и конструктора."""

from typing import Annotated, Any

from fastapi import APIRouter, Form, HTTPException, Path, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from app import builder, llm, prompts
from app.web import current_user, templates

router = APIRouter()

PromptId = Annotated[int, Path(ge=1, le=2**62)]
Field = Annotated[str, Form()]
MAX_BODY = 20_000


def _login_redirect() -> RedirectResponse:
    return RedirectResponse("/login", status_code=303)


def _visible(prompt_id: int, user: dict | None) -> dict[str, Any]:
    prompt = prompts.get(prompt_id)
    is_author = bool(prompt and user and prompt["author_id"] == user["id"])
    if prompt is None or not (prompt["is_public"] or is_author):
        raise HTTPException(status_code=404, detail="Prompt not found")
    return prompt


def _owned(prompt_id: int, user: dict) -> dict[str, Any]:
    prompt = prompts.get(prompt_id)
    # Чужой промпт неотличим от несуществующего
    if prompt is None or prompt["author_id"] != user["id"]:
        raise HTTPException(status_code=404, detail="Prompt not found")
    return prompt


def _editor(
    request: Request,
    form: dict,
    action: str = "/prompts",
    error: str = "",
    status: int = 200,
    changes: list[str] | None = None,
    original: str = "",
) -> HTMLResponse:
    context = {
        "form": form,
        "action": action,
        "error": error,
        "changes": changes,
        "original": original,
        "user": current_user(request),
    }
    return templates.TemplateResponse(request, "editor.html", context, status_code=status)


def _clean(title: str, body: str, tags: str, is_public: str) -> tuple[dict, str]:
    form = {
        "title": title.strip(),
        "body": body.replace("\r\n", "\n").strip(),
        "tags": tags,
        "is_public": bool(is_public),
    }
    if not 1 <= len(form["title"]) <= 200:
        return form, "Название: от 1 до 200 символов"
    if not 1 <= len(form["body"]) <= MAX_BODY:
        return form, f"Текст промпта: от 1 до {MAX_BODY} символов"
    return form, ""


@router.get("/prompts", response_class=HTMLResponse)
def catalog(request: Request, q: str = "", tag: str = "", mine: bool = False) -> HTMLResponse:
    user = current_user(request)
    items = prompts.search(user["id"] if user else 0, q.strip()[:200], tag[:50], mine)
    context = {"user": user, "items": items, "q": q, "tag": tag, "mine": mine}
    return templates.TemplateResponse(request, "catalog.html", context)


@router.get("/prompts/new")
def new_prompt(request: Request) -> Response:
    if current_user(request) is None:
        return _login_redirect()
    return _editor(request, {"title": "", "body": "", "tags": "", "is_public": False})


@router.post("/prompts")
def create_prompt(
    request: Request,
    title: Field = "",
    body: Field = "",
    tags: Field = "",
    is_public: Field = "",
) -> Response:
    user = current_user(request)
    if user is None:
        return _login_redirect()
    form, error = _clean(title, body, tags, is_public)
    if error:
        return _editor(request, form, error=error, status=400)
    prompt_id = prompts.create(
        user["id"], form["title"], form["body"], prompts.parse_tags(tags), form["is_public"]
    )
    return RedirectResponse(f"/prompts/{prompt_id}", status_code=303)


@router.post("/improve")
def improve_prompt(
    request: Request,
    title: Field = "",
    body: Field = "",
    tags: Field = "",
    is_public: Field = "",
    prompt_id: Field = "",
) -> Response:
    """Показывает вариант от модели в редакторе. Сохраняет только кнопка «Сохранить»."""
    user = current_user(request)
    if user is None:
        return _login_redirect()
    action = "/prompts"
    # isascii отсекает символы вроде "²", которые isdigit считает цифрами
    if prompt_id.isascii() and prompt_id.isdigit() and len(prompt_id) < 19:
        _owned(int(prompt_id), user)
        action = f"/prompts/{int(prompt_id)}"
    form = {
        "title": title.strip(),
        "body": body.replace("\r\n", "\n").strip(),
        "tags": tags,
        "is_public": bool(is_public),
    }
    if not 1 <= len(form["body"]) <= llm.MAX_INPUT:
        error = f"Для улучшения нужен текст от 1 до {llm.MAX_INPUT} символов"
        return _editor(request, form, action, error, 400)
    try:
        improved, changes = llm.improve(form["body"])
    except llm.LLMError as error:
        return _editor(request, form, action, str(error), 503)
    original = form["body"]
    form["body"] = improved[:MAX_BODY]
    return _editor(request, form, action, changes=changes, original=original)


@router.get("/prompts/{prompt_id}", response_class=HTMLResponse)
def show_prompt(request: Request, prompt_id: PromptId, v: int | None = None) -> HTMLResponse:
    user = current_user(request)
    prompt = _visible(prompt_id, user)
    version = next((x for x in prompt["versions"] if x["number"] == v), prompt["versions"][0])
    is_author = bool(user and prompt["author_id"] == user["id"])
    context = {"prompt": prompt, "version": version, "is_author": is_author, "user": user}
    return templates.TemplateResponse(request, "detail.html", context)


@router.get("/prompts/{prompt_id}/edit")
def edit_prompt(request: Request, prompt_id: PromptId) -> Response:
    user = current_user(request)
    if user is None:
        return _login_redirect()
    prompt = _owned(prompt_id, user)
    form = {**prompt, "body": prompt["versions"][0]["body"]}
    return _editor(request, form, action=f"/prompts/{prompt_id}")


@router.post("/prompts/{prompt_id}")
def update_prompt(
    request: Request,
    prompt_id: PromptId,
    title: Field = "",
    body: Field = "",
    tags: Field = "",
    is_public: Field = "",
) -> Response:
    user = current_user(request)
    if user is None:
        return _login_redirect()
    _owned(prompt_id, user)
    form, error = _clean(title, body, tags, is_public)
    if error:
        return _editor(request, form, f"/prompts/{prompt_id}", error, 400)
    prompts.update(
        prompt_id, form["title"], form["body"], prompts.parse_tags(tags), form["is_public"]
    )
    return RedirectResponse(f"/prompts/{prompt_id}", status_code=303)


@router.post("/prompts/{prompt_id}/delete")
def delete_prompt(request: Request, prompt_id: PromptId) -> Response:
    user = current_user(request)
    if user is None:
        return _login_redirect()
    _owned(prompt_id, user)
    prompts.delete(prompt_id)
    return RedirectResponse("/prompts?mine=true", status_code=303)


@router.get("/builder", response_class=HTMLResponse)
def builder_page(request: Request) -> HTMLResponse:
    context = {"sections": builder.SECTIONS, "user": current_user(request)}
    return templates.TemplateResponse(request, "builder.html", context)


@router.post("/builder")
def build(
    request: Request,
    task: Field = "",
    goal: Field = "",
    environment: Field = "",
    stack: Field = "",
    constraints: Field = "",
    output: Field = "",
) -> Response:
    if current_user(request) is None:
        return _login_redirect()
    body = builder.build_prompt(
        {
            "task": task,
            "goal": goal,
            "environment": environment,
            "stack": stack,
            "constraints": constraints,
            "output": output,
        }
    ).replace("\r\n", "\n")
    return _editor(request, {"title": "", "body": body, "tags": "", "is_public": False})
