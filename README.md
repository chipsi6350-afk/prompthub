# PromptHub

Библиотека промптов для разработчиков. FastAPI + PostgreSQL 16.

## Запуск (Windows, macOS, Linux)

Нужен только Docker: Docker Desktop на Windows и macOS,
Docker Engine с плагином Compose на Linux. Python ставить не нужно.

    docker compose up --build

- Приложение: http://localhost:8000
- Документация API: http://localhost:8000/docs
- Проверка состояния: http://localhost:8000/health

Остановить: `docker compose down`. Удалить вместе с данными: `docker compose down -v`.

Если порт 8000 занят, скопируйте `.env.example` в `.env` и измените `APP_PORT`.
Пароль базы меняйте до первого запуска (или после `docker compose down -v`).

## Локальная модель (кнопка «Улучшить моделью»)

1. Установите Ollama: https://ollama.com/download
2. Загрузите модель: `ollama pull qwen2.5:3b` (около 2 ГБ)
3. Запустите приложение как обычно.

Без Ollama всё остальное работает, а кнопка показывает сообщение об ошибке.
На Linux Ollama должна слушать не только 127.0.0.1 (`OLLAMA_HOST=0.0.0.0`); в этом случае
закройте порт 11434 от внешней сети.

## Тесты

    docker compose run --rm --no-deps --user root -v "${PWD}:/srv" app \
      sh -c "pip install -q -r requirements-dev.txt && ruff check . && pytest"

Команда записана для macOS, Linux (в Windows — в PowerShell одной строкой, без `\`).

## Схема базы данных

Описана в `app/schema.sql`: users, prompts, prompt_versions, tags, prompt_tags, ratings.
