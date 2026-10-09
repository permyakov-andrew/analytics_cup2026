# Progress log

Формат: дата · что сделано · что дальше · блокеры.
Каждая сессия работы с агентом добавляет запись сверху.

---

## 2026-10-09 — Зафиксированы параметры участия

**Сделано**
- Подтверждено: регион **Europe**, финал — Париж 17.02.2027; состав — **1 человек**;
  спорт — Football (A-League); регистрация пройдена.
- Обновлены `agent.md` (§2.5, §2.6), `docs/work_plan.md` (§4, реестр рисков),
  `skills/submission-check.md` (§E).
- Закрыт риск R10, добавлен R11 (одиночное участие — некому подстраховать видео и дедлайн).

**Дальше**
- Стартовать P0: `git init`, `.gitignore`, `LICENSE.md`, `requirements.txt`, каркас `src/`, submodule `opendata`.

**Блокеры**
- Нет.

---

## 2026-10-09 — Аудит проекта и постановка плана

**Сделано**
- Прочитаны правила Analytics Cup 2.0 (pysport.org). Зафиксирован формат сдачи:
  видео ≤60 с + публичный GitHub-репозиторий + README ≤1000 слов / ≤2 фигуры.
  Research Track 1-го издания в Cup 2.0 **отсутствует**.
- Проинвентаризованы данные: 20 матчей (tracking + dynamic events + phases), 2 матча body pose,
  175 игр physical aggregates. **Исправлено:** events есть для 20 матчей, а не 10,
  как указано в `docs/data_dictionary.md`.
- Найдено рабочее окружение: `D:\anaconda\envs\.cup_env` (Python 3.11.16, ядро `cup_env_ker`).
  Отсутствуют `scikit-learn`, `statsmodels`, `streamlit`, `pytest`.
- Профилированы артефакты: `df.parquet` = tracking одного матча (59 029 × 160);
  `final_df.parquet` = 5 652 OBE по 20 матчам, **только event-поля, tracking-фич нет**.
- Найдено, что `separation_start/end/gain` и `inside_defensive_shape_*` — 100% NaN
  → прокси «LSI-alt» невычислим.
- Разобраны 112 ячеек `turnovers.ipynb`, найдено 5 подтверждённых багов в tracking-функциях
  (главный — `return np.nan` внутри цикла в `compute_lsi_for_frame`).
- Созданы `agent.md`, `skills/` (4 навыка + README), `docs/work_plan.md`.

**Дальше**
- Выбрать регион (Europe/USA) и состав (1 или 2 человека) — блокирует регистрацию.
- P0: `git init`, `.gitignore`, `LICENSE.md`, `requirements.txt`, каркас `src/`, submodule `opendata`.
- P1: вынести `detect_turnovers` в `src/`, поднять `min_possession_frames` до 3.

**Блокеры**
- Нет. Сетевые ограничения песочницы обходятся через `SKC_DATA_ROOT=local`.
