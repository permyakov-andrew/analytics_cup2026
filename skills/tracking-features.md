---
name: tracking-features
description: Use when computing LSI, compactness, spread or other per-frame collective tracking metrics for a pressing episode — includes the known bugs in the current notebook implementation.
---

# Tracking-метрики эпизода (LSI, компактность, спред)

## Когда использовать

Считаешь коллективные метрики по tracking для эпизода: `lsi`, `directional_lsi`,
`compactness_start/end`, `delta_compactness`, `spread`, `n_players_near_ball`, `avg_velocity`.

## Ключевая метрика: LSI

```
LSI = mean(скорость игроков ВПЕРЕДИ мяча) − mean(скорость игроков ПОЗАДИ мяча)
```

- `LSI > 0` → передняя линия идёт в прессинг.
- `LSI < 0` → задняя линия откатывается.
- `LSI ≈ 0` → линии двигаются несогласованно.

Ниже — **исправленная** реализация. В ноутбуке `turnovers.ipynb` она сломана (см. «Грабли»).

```python
import numpy as np
import pandas as pd

FIELD_LENGTH = 105.0  # для нормализации координат


def _attack_left_to_right(attacking_side: str) -> bool:
    return attacking_side == "left_to_right"


def compute_lsi_for_frame(row, player_ids, ball_x, attacking_l2r):
    """LSI для одного кадра. Списки инициализируются ВНУТРИ функции."""
    ahead, behind = [], []
    ball_x_norm = ball_x if attacking_l2r else -ball_x

    for pid in player_ids:
        x, v = row.get(f"{pid}_x"), row.get(f"{pid}_velocity")
        if pd.isna(x) or pd.isna(v):
            continue
        x_norm = x if attacking_l2r else -x
        (ahead if x_norm > ball_x_norm else behind).append(v)

    # ВАЖНО: выход из функции — ПОСЛЕ цикла, не внутри
    if not ahead or not behind:
        return np.nan
    return float(np.mean(ahead) - np.mean(behind))


def compute_directional_lsi_for_frame(row, player_ids, ball_x, ball_y, attacking_l2r):
    """LSI по проекции скорости на направление К МЯЧУ (агрессивность давления)."""
    ahead, behind = [], []
    ball_x_norm = ball_x if attacking_l2r else -ball_x

    for pid in player_ids:
        x, y = row.get(f"{pid}_x"), row.get(f"{pid}_y")
        vx, vy = row.get(f"{pid}_vx"), row.get(f"{pid}_vy")
        speed = row.get(f"{pid}_velocity")
        if any(pd.isna(val) for val in (x, y, vx, vy, speed)):
            continue

        dx, dy = ball_x - x, ball_y - y
        dist = float(np.hypot(dx, dy))
        if dist < 1e-6 or speed < 1e-6:
            directional = 0.0
        else:
            directional = speed * ((vx * dx + vy * dy) / (speed * dist))

        x_norm = x if attacking_l2r else -x
        (ahead if x_norm > ball_x_norm else behind).append(directional)

    if not ahead or not behind:
        return np.nan
    return float(np.mean(ahead) - np.mean(behind))


def compute_compactness(row, player_ids):
    """Площадь выпуклой оболочки полевых игроков (м²)."""
    from scipy.spatial import ConvexHull
    pts = [
        [row[f"{pid}_x"], row[f"{pid}_y"]]
        for pid in player_ids
        if not (pd.isna(row.get(f"{pid}_x")) or pd.isna(row.get(f"{pid}_y")))
    ]
    if len(pts) < 3:
        return np.nan
    try:
        return float(ConvexHull(np.asarray(pts)).volume)  # в 2D volume == площадь
    except Exception:
        return np.nan
```

## Сборка фич по эпизоду

```python
def compute_episode_tracking_features(episode, tracking_df, game, players,
                                      lookahead=25, include_gk=False):
    team_prefix = "home" if episode["team_id"] == game.home_team_id else "away"
    attacking_l2r = _attack_left_to_right(episode["attacking_side"])

    win = tracking_df[
        (tracking_df["period_id"] == episode["period"])
        & (tracking_df["frame"] >= episode["frame_start"])
        & (tracking_df["frame"] <= episode["frame_end"] + lookahead)
    ].sort_values("frame")

    if win.empty:
        return {"event_id": episode.get("event_id"), "error": "empty_window"}

    rows = []
    for pos, (_, frame_row) in enumerate(win.iterrows()):
        # ВАЖНО: idx = ПОЗИЦИЯ строки в tracking_df, а не индекс win
        idx = tracking_df.index.get_loc(win.index[pos])
        player_ids = game.get_column_ids(team_prefix, players, idx=idx)

        ball_x, ball_y = frame_row["ball_x"], frame_row["ball_y"]
        if pd.isna(ball_x) or pd.isna(ball_y):
            continue

        rows.append({
            "lsi": compute_lsi_for_frame(frame_row, player_ids, ball_x, attacking_l2r),
            "directional_lsi": compute_directional_lsi_for_frame(
                frame_row, player_ids, ball_x, ball_y, attacking_l2r),
            "compactness": compute_compactness(frame_row, player_ids),
            "n_players_near_ball": sum(
                1 for pid in player_ids
                if not pd.isna(frame_row.get(f"{pid}_x"))
                and np.hypot(ball_x - frame_row[f"{pid}_x"],
                             ball_y - frame_row[f"{pid}_y"]) <= 10.0
            ),
            "avg_velocity": np.nanmean([frame_row.get(f"{pid}_velocity") for pid in player_ids]),
        })

    f = pd.DataFrame(rows)
    if f.empty:
        return {"event_id": episode.get("event_id"), "error": "no_frames"}

    return {
        "event_id": episode.get("event_id"),
        "lsi": f["lsi"].mean(),
        "directional_lsi": f["directional_lsi"].mean(),
        "compactness_start": f["compactness"].iloc[0],
        "compactness_end": f["compactness"].iloc[-1],
        "delta_compactness": f["compactness"].iloc[-1] - f["compactness"].iloc[0],
        "n_players_near_ball": f["n_players_near_ball"].mean(),
        "avg_velocity": f["avg_velocity"].mean(),
        "n_frames_analyzed": int(f["lsi"].notna().sum()),
    }
```

## Проверка

1. **Sanity-тест LSI.** Возьми кадр, где все игроки команды стоят (velocity ≈ 0) → `LSI ≈ 0`.
2. **Знак LSI.** Найди эпизод, где команда явно откатывается → `LSI < 0`.
3. **Распределение.** `final_df` с фичами должен иметь `n_frames_analyzed` в диапазоне 5–50,
   а `lsi` — не 100% NaN.

```powershell
D:\anaconda\envs\.cup_env\python.exe -c "
import pandas as pd
f = pd.read_parquet('features.parquet')
print(f[['lsi','directional_lsi','delta_compactness']].describe())
print('доля NaN в lsi:', f.lsi.isna().mean())
"
```

Ожидаемо: `lsi` в диапазоне примерно −3…+3 м/с, доля NaN < 10%.

## Грабли

- 🔴 **Баг ноутбука №1.** В `turnovers.ipynb` в `compute_lsi_for_frame` условие
  `if not velocities_ahead or not velocities_behind: return np.nan`
  стоит **внутри** `for pid in player_ids:` → функция выходит после первого игрока
  и почти всегда возвращает `NaN`. Перенести за цикл.
- 🔴 **Баг ноутбука №2.** Вторая копия `compute_lsi_for_frame` (ячейка 63) не инициализирует
  списки `velocities_ahead/behind` вообще → `NameError`. Копий функций в ноутбуке
  несколько — держи **единственную** реализацию в `src/analytics_cup/tracking_processor.py`.
- 🔴 **Баг ноутбука №3.** `any(pd.isna(v) for v in [x, y, vx, vy, v])` перекрывает
  переменную `v` (скорость) переменной цикла — используй другое имя (`val`).
- 🔴 **Баг ноутбука №4.** `attacking_l2r = True` захардкожен, а рядом `print(attacking_left_to_right)`
  → `NameError`. Брать из `episode["attacking_side"]`.
- 🔴 **Баг ноутбука №5.** `game.get_column_ids(prefix, groups, idx=index)`, где `index` —
  индекс DataFrame `window` после фильтрации, а не позиция строки в `tracking_df`.
  Это даёт неверный состав игроков. Использовать `tracking_df.index.get_loc(...)`.
- ⚠️ `separation_start/end/gain` и `inside_defensive_shape_*` в этом датасете **100% NaN**.
  Не использовать их ни как признак, ни как прокси LSI.
- ⚠️ `iterrows()` по 59k кадров × тысячи эпизодов — очень медленно. Векторизуй:
  собери позиции всех игроков команды в один numpy-массив на кадр.
- ⚠️ Вратарь сильно смещает компактность и LSI. По умолчанию **исключай** GK
  (`players = ['defender','midfielder','forward','unspecified']`).
- ⚠️ `ConvexHull` в 2D кладёт площадь в `.volume`, а не в `.area`. Это не баг.
- ⚠️ Группировка «впереди/позади мяча» по X требует нормализованной системы координат.
  Если `attacking_side` разный в разных периодах — нормализуй до расчёта.
