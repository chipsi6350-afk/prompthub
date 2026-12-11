"""Конструктор промпта: цель, среда, стек, ограничения, формат."""

SECTIONS = (
    ("task", "Задача"),
    ("goal", "Цель"),
    ("environment", "Среда"),
    ("stack", "Стек"),
    ("constraints", "Ограничения"),
    ("output", "Формат ответа"),
)


def build_prompt(fields: dict[str, str]) -> str:
    """Собирает промпт из заполненных полей, пустые пропускает."""
    parts = []
    for key, title in SECTIONS:
        value = fields.get(key, "").strip()
        if value:
            parts.append(f"{title}:\n{value}")
    return "\n\n".join(parts)
