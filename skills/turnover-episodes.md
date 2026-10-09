---
name: turnover-episodes
description: Use when you need to detect possession turnovers in tracking data or group On-Ball Engagement events into collective pressing episodes.
---

# Эпизоды потери мяча и группировка OBE

## Когда использовать

Строишь единицу анализа: «эпизод потери мяча» — окно 2–3 секунды (20–30 кадров при 10 fps)
после смены владения, внутри которого может быть несколько OBE одного эпизода давления.

## Часть 1. Детекция turnover из tracking

Владение в tracking меняется мерцаниями (1–2 кадра). Нужен фильтр устойчивости.

```python
def get_possession_blocks(df, possession_col="team_possession", period_col="period_id"):
    pos, period = df[possession_col], df[period_col]
    new_block = (pos != pos.shift(1)) | (period != period.shift(1))
    block_id = new_block.cumsum()
    blocks = (
        df.assign(_block_id=block_id)
        .groupby("_block_id")
        .agg(length=(possession_col, "size"), possession=(possession_col, "first"))
    )
    return block_id, blocks


def filter_short_possessions(df, possession_col, period_col, min_frames=3):
    block_id, blocks = get_possession_blocks(df, possession_col, period_col)
    length_current = block_id.map(blocks["length"])
    length_prev = block_id.shift(1).map(blocks["length"])
    return ((length_current >= min_frames) & (length_prev >= min_frames)).fillna(False)


def detect_turnovers(wide_df, possession_col="team_possession",
                     period_col="period_id", frame_col="frame", min_possession_frames=3):
    df = wide_df.sort_values([period_col, frame_col]).reset_index(drop=True)
    df["_possession_clean"] = df[possession_col].where(df[possession_col].notna())

    prev = df.groupby(period_col)["_possession_clean"].shift(1)
    curr = df["_possession_clean"]

    is_change = prev.notna() & curr.notna() & (curr != prev)
    is_change &= filter_short_possessions(df, "_possession_clean", period_col, min_possession_frames)

    out = df.loc[is_change, [period_col, frame_col, "match_id"]].copy()
    out = out.rename(columns={frame_col: "turnover_frame", period_col: "period"})
    out["team_losing"] = prev[is_change].values
    out["team_gaining"] = curr[is_change].values
    return out.reset_index(drop=True)
```

**Важно:** `min_possession_frames` по умолчанию **3**, а не 2. При 2 остаётся заметный шум.

## Часть 2. Группировка OBE в эпизод

Ключ группировки — `associated_player_possession_event_id`.
Все OBE с одинаковым значением = одно владение = один эпизод давления.

```python
import pandas as pd

def build_episodes(events: pd.DataFrame, lookahead_frames: int = 25) -> pd.DataFrame:
    """events: OBE (event_type_id == 9) после фильтра качества."""
    events = events[events["associated_player_possession_event_id"].notna()].copy()

    episodes = (
        events.groupby(["match_id", "associated_player_possession_event_id"])
        .agg(
            period=("period", "first"),
            frame_start=("frame_start", "min"),
            frame_end=("frame_end", "max"),
            n_obe=("event_id", "size"),
            n_counter_press=("event_subtype", lambda s: (s == "counter_press").sum()),
            n_recovery_press=("event_subtype", lambda s: (s == "recovery_press").sum()),
            n_pressers=("player_id", "nunique"),
            team_id=("team_id", "first"),
            phase_type=("team_out_of_possession_phase_type", "first"),
            third_start=("third_start", "first"),
            channel_start=("channel_start", "first"),
            game_state=("game_state", "first"),
        )
        .reset_index()
    )

    episodes["share_counter_press"] = episodes["n_counter_press"] / episodes["n_obe"]
    episodes["share_recovery_press"] = episodes["n_recovery_press"] / episodes["n_obe"]

    # Окно анализа: от начала эпизода до +N кадров (окно "2-3 секунды")
    episodes["window_end"] = episodes["frame_end"] + lookahead_frames
    return episodes
```

## Часть 3. Outcome-метки и правило агрегации

```python
def label_episode_outcome(obe_group: pd.DataFrame) -> str:
    if obe_group["beaten_by_possession"].any() or obe_group["beaten_by_movement"].any():
        return "failure"
    if (obe_group["stop_possession_danger"].any()
            or obe_group["force_backward"].any()
            or obe_group["reduce_possession_danger"].any()):
        return "success"
    return "neutral"
```

Порядок проверок важен: **failure имеет приоритет над success**.

## Проверка

```powershell
D:\anaconda\envs\.cup_env\python.exe -c "
import pandas as pd
df = pd.read_parquet('final_df.parquet')
print('OBE всего:', len(df))
print('матчей:', df.match_id.nunique())
ep = df.groupby(['match_id','associated_player_possession_event_id']).size()
print('эпизодов:', len(ep))
print('OBE на эпизод — describe:'); print(ep.describe())
print(df.event_subtype.value_counts())
"
```

Ожидаемо: ~5 652 OBE, 20 матчей, ~2 500–3 000 эпизодов, медиана 1–3 OBE на эпизод.

## Грабли

- ⚠️ `associated_player_possession_event_id` — **строка**, не int. Приводить осторожно.
- ⚠️ Один OBE = один защитник. Коллективный эпизод — только через группировку.
- ⚠️ Смена периода обнуляет блок владения — обязательно учитывай `period_id`
  в `shift()`, иначе получишь фиктивный turnover на границе таймов.
- ⚠️ Момент потери мяча в tracking и `frame_start` OBE **не совпадают точно**.
  Не жёстко склеивай их без проверки распределения разницы кадров.
- ⚠️ У `counter_press` определение SkillCorner — «давление в течение 3 секунд после потери мяча».
  Если ты определяешь эпизод сам из tracking, проверь согласованность двух источников
  и покажи это в отчёте — судьи любят кросс-валидацию.
