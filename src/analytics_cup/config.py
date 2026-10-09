"""Конфигурация проекта: источник данных, пути и константы.

Источник данных переключается переменной окружения ``SKC_DATA_ROOT``:

``local``
    Читать из локального клона ``SkillCorner/opendata`` (папка ``opendata/``).
    Режим разработки. Обязателен в песочнице, где у процессов нет доступа в сеть.

``remote``
    Читать напрямую с GitHub SkillCorner. Режим сдачи: данные не коммитятся
    в репозиторий и не занимают место на диске.

Пример
------
>>> import os
>>> os.environ["SKC_DATA_ROOT"] = "remote"
>>> from analytics_cup.config import tracking_url
>>> tracking_url(1874553).startswith("https://media.githubusercontent.com")
True
"""

from __future__ import annotations

import os
from pathlib import Path

# --------------------------------------------------------------------------
# Пути
# --------------------------------------------------------------------------

PROJECT_ROOT: Path = Path(__file__).resolve().parents[2]
"""Корень репозитория: ``.../analytics_cup2026``."""

LOCAL_DATA_DIR: Path = PROJECT_ROOT / "opendata" / "data"
"""Локальный клон данных SkillCorner (может отсутствовать)."""

PROCESSED_DIR: Path = PROJECT_ROOT / "data" / "processed"
"""Промежуточные артефакты (.parquet). В git не попадают."""

FIGURES_DIR: Path = PROJECT_ROOT / "figures"
"""Генерируемые фигуры и анимации."""

# --------------------------------------------------------------------------
# Источник данных
# --------------------------------------------------------------------------

DATA_SOURCE: str = os.environ.get("SKC_DATA_ROOT", "local").strip().lower()
"""Активный источник данных: ``"local"`` или ``"remote"``."""

if DATA_SOURCE not in {"local", "remote"}:
    raise ValueError(
        f"SKC_DATA_ROOT должен быть 'local' или 'remote', получено: {DATA_SOURCE!r}. "
        "Задайте переменную окружения или уберите её, чтобы использовать 'local'."
    )

_REPO_RAW = "https://raw.githubusercontent.com/SkillCorner/opendata/master/data"
_REPO_MEDIA = "https://media.githubusercontent.com/media/SkillCorner/opendata/master/data"

# --------------------------------------------------------------------------
# Константы предметной области
# --------------------------------------------------------------------------

TRACKING_FPS: int = 10
"""Частота tracking-данных SkillCorner: 10 кадров = 1 секунда."""

SECOND: int = TRACKING_FPS
"""Число кадров в одной секунде."""

TURNOVER_LOOKAHEAD_FRAMES: int = 25
"""Окно анализа после потери мяча, кадров (2.5 с). См. docs/work_plan.md, P2."""

MIN_POSSESSION_FRAMES: int = 3
"""Минимальная длительность владения, чтобы считать его устойчивым.

Отсекает шумовые мерцания ``team_possession`` длиной 1-2 кадра.
"""

FIELD_PLAYERS: tuple[str, ...] = ("defender", "midfielder", "forward", "unspecified")
"""Группы позиций, которые считаются полевыми игроками (вратарь исключён)."""

GOALKEEPER_GROUP: str = "goalkeeper"

OBE_EVENT_TYPE_ID: int = 9
"""``event_type_id`` для On-Ball Engagement."""

OBE_SUBTYPES: tuple[str, ...] = ("counter_press", "recovery_press")
"""Подтипы OBE, относящиеся к давлению после потери мяча."""

# --------------------------------------------------------------------------
# Построение путей к данным
# --------------------------------------------------------------------------


def _local(match_id: int, filename: str) -> Path:
    return LOCAL_DATA_DIR / "matches" / str(match_id) / filename


def matches_index_url() -> str:
    """Индекс всех матчей датасета (``data/matches.json``)."""
    if DATA_SOURCE == "local":
        return str(LOCAL_DATA_DIR / "matches.json")
    return f"{_REPO_RAW}/matches.json"


def meta_url(match_id: int) -> str:
    """Метаданные матча: составы, счёт, направление атаки по таймам."""
    if DATA_SOURCE == "local":
        return str(_local(match_id, f"{match_id}_match.json"))
    return f"{_REPO_RAW}/matches/{match_id}/{match_id}_match.json"


def tracking_url(match_id: int) -> str:
    """XY tracking в широком формате (jsonl, хранится в Git LFS)."""
    if DATA_SOURCE == "local":
        return str(_local(match_id, f"{match_id}_tracking_extrapolated.jsonl"))
    # Внимание: tracking лежит в Git LFS -> нужен media.githubusercontent.com,
    # а не raw.githubusercontent.com.
    return f"{_REPO_MEDIA}/matches/{match_id}/{match_id}_tracking_extrapolated.jsonl"


def events_url(match_id: int) -> str:
    """Game Intelligence Dynamic Events (CSV)."""
    if DATA_SOURCE == "local":
        return str(_local(match_id, f"{match_id}_dynamic_events.csv"))
    return f"{_REPO_RAW}/matches/{match_id}/{match_id}_dynamic_events.csv"


def phases_url(match_id: int) -> str:
    """Phases of Play (CSV)."""
    if DATA_SOURCE == "local":
        return str(_local(match_id, f"{match_id}_phases_of_play.csv"))
    return f"{_REPO_RAW}/matches/{match_id}/{match_id}_phases_of_play.csv"


def ensure_dirs() -> None:
    """Создать каталоги для промежуточных и выходных артефактов."""
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
