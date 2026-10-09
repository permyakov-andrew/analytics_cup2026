---
name: data-loading
description: Use when you need to load SkillCorner tracking, dynamic events, phases of play or match metadata for any A-League match — in the sandbox or for the final submission.
---

# Загрузка данных SkillCorner

## Когда использовать

Любая задача, где нужны сырые данные: новый матч, проверка гипотезы, отладка фич,
сборка финального пайплайна.

## Главное правило

Данные **никогда не коммитятся** в репозиторий. Поэтому все загрузчики принимают
источник через переменную окружения:

```python
# src/analytics_cup/config.py
import os
from pathlib import Path

SKC_DATA_ROOT = os.environ.get("SKC_DATA_ROOT", "local")  # "local" | "remote"

REPO_RAW  = "https://raw.githubusercontent.com/SkillCorner/opendata/master/data"
REPO_MEDIA = "https://media.githubusercontent.com/media/SkillCorner/opendata/master/data"
LOCAL_DATA = Path(__file__).resolve().parents[2] / "opendata" / "data"


def tracking_url(match_id: int) -> str:
    if SKC_DATA_ROOT == "local":
        return str(LOCAL_DATA / "matches" / str(match_id) / f"{match_id}_tracking_extrapolated.jsonl")
    return f"{REPO_MEDIA}/matches/{match_id}/{match_id}_tracking_extrapolated.jsonl"
```

Так разработка идёт на локальных файлах (в песочнице **нет интернета**),
а сдача — на GitHub-URL'ах.

## Шаги

### 1. Загрузка tracking через kloppy

```python
from kloppy import skillcorner

dataset = skillcorner.load(
    meta_data=meta_url(match_id),
    raw_data=tracking_url(match_id),
    coordinates="skillcorner",
    limit=None,          # limit=500 только для быстрой отладки
)
```

### 2. Преобразование в датафрейм (databallpy)

```python
from databallpy import get_game_from_kloppy

game = get_game_from_kloppy(tracking_dataset=dataset)
game.tracking_data.add_velocity(game.get_column_ids() + ["ball"], allow_overwrite=True)
game.tracking_data.add_acceleration(game.get_column_ids() + ["ball"], allow_overwrite=True)
game.tracking_data.add_individual_player_possession()
```

Широкий формат: одна строка = один кадр (10 fps), колонки `<prefix>_<player_id>_x/_y/_vx/_vy/_velocity`.
`game.home_team_id` / `game.away_team_id` дают маппинг `team_id → "home"/"away"`.

### 3. Dynamic events

```python
import pandas as pd
events = pd.read_csv(events_url(match_id))
```

Ключевое подмножество — On-Ball Engagement:
`event_type_id == 9` и `event_subtype ∈ {"counter_press", "recovery_press"}`.

### 4. Phases of play и метаданные

```python
phases = pd.read_csv(phases_url(match_id))
```

Метаданные матча (`{match_id}_match.json`) содержат состав, `start_time`/`end_time`,
`home_team_side` (направление атаки по таймам) — нужны для нормализации координат.

### 5. Фильтр качества событий

```python
mask = (
    events["is_player_possession_start_matched"].fillna(False)
    & events["is_player_possession_end_matched"].fillna(False)
)
events = events[mask].reset_index(drop=True)
```

## Проверка

```powershell
D:\anaconda\envs\.cup_env\python.exe -c "
from kloppy import skillcorner
import os
os.environ['SKC_DATA_ROOT']='local'
from src.analytics_cup.config import tracking_url, meta_url
ds = skillcorner.load(meta_data=meta_url(1886347), raw_data=tracking_url(1886347), coordinates='skillcorner', limit=200)
print(ds.metadata.teams)
print(len(ds.frames))
"
```

Ожидаемо: 2 команды, ~200 кадров, без исключений.

## Грабли

- ⚠️ **В песочнице нет интернета.** `skillcorner.load()` с `https://...` упадёт с
  `URLError: [SSL: UNEXPECTED_EOF_WHILE_READING]`. Всегда ставь `SKC_DATA_ROOT=local` при разработке.
- ⚠️ Tracking лежит в **Git LFS**, поэтому raw-URL идёт через `media.githubusercontent.com`,
  а не через `raw.githubusercontent.com`. Для метаданных и CSV — наоборот, `raw.`.
- ⚠️ `media.githubusercontent.com` отдаёт файл дольше; для 20 матчей это минуты.
  Кешируй в `data/processed/*.parquet` (но не коммить).
- ⚠️ Часть игроков имеет ~93% пропусков позиций (запасные). Считай состав на кадре
  через `game.get_column_ids(prefix, groups, idx=<ПОЗИЦИЯ СТРОКИ>)` — именно позицию,
  а не индекс DataFrame.
- ⚠️ Направление атаки меняется по таймам. Нормализуй координаты так, чтобы атакующая
  команда всегда играла слева направо, иначе LSI и «впереди мяча» посчитаются неверно.
- ⚠️ `data/matches.json` — список матчей; используй его, а не хардкод id.
