CREATE TABLE IF NOT EXISTS users (
    id            BIGSERIAL PRIMARY KEY,
    email         VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS prompts (
    id         BIGSERIAL PRIMARY KEY,
    author_id  BIGINT       NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    title      VARCHAR(200) NOT NULL,
    is_public  BOOLEAN      NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ  NOT NULL DEFAULT now()
);

-- Текст промпта хранится в версиях: текущая версия имеет наибольший номер
CREATE TABLE IF NOT EXISTS prompt_versions (
    id         BIGSERIAL PRIMARY KEY,
    prompt_id  BIGINT      NOT NULL REFERENCES prompts (id) ON DELETE CASCADE,
    number     INTEGER     NOT NULL CHECK (number > 0),
    body       TEXT        NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (prompt_id, number)
);

CREATE TABLE IF NOT EXISTS tags (
    id   BIGSERIAL PRIMARY KEY,
    name VARCHAR(50) NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS prompt_tags (
    prompt_id BIGINT NOT NULL REFERENCES prompts (id) ON DELETE CASCADE,
    tag_id    BIGINT NOT NULL REFERENCES tags (id) ON DELETE CASCADE,
    PRIMARY KEY (prompt_id, tag_id)
);

CREATE TABLE IF NOT EXISTS ratings (
    user_id   BIGINT   NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    prompt_id BIGINT   NOT NULL REFERENCES prompts (id) ON DELETE CASCADE,
    score     SMALLINT NOT NULL CHECK (score BETWEEN 1 AND 5),
    PRIMARY KEY (user_id, prompt_id)
);

CREATE INDEX IF NOT EXISTS idx_prompts_author ON prompts (author_id);
