# Progress log

Формат: дата · что сделано · что дальше · блокеры.
Каждая сессия работы с агентом добавляет запись сверху.

---

## 2026-10-09 — P0 выполнен: каркас репозитория

**Сделано**
- `git init -b main`, первый коммит **`186c7b3`**: 20 файлов, 1.42 MiB, **данных нет**.
- `.gitignore`: исключены `opendata/`, `data/**`, `*.parquet`, `*.jsonl`, `*.pdf`,
  артефакты песочницы (`.dsh_acl_recovery/`, `_scratch/`) и сгенерированные фигуры.
- `LICENSE.md` (MIT) + оговорка, что данные SkillCorner лицензией проекта не покрыты.
- `requirements.txt` — пины рабочего окружения (Python 3.11).
- `pyproject.toml` — `pip install -e .`, пакет `analytics_cup`, конфиг pytest.
- `src/analytics_cup/config.py` — переключатель `SKC_DATA_ROOT` (`local`/`remote`) + константы.
  Протестирован в обоих режимах, локальные пути к данным резолвятся.
- `README.md` — заготовка с инструкцией по получению данных.
- Проверка: `git archive HEAD` → 20 файлов, данных нет, пакет импортируется из чистого экспорта.

**Решения**
- `opendata/` — **не submodule, а `.gitignore`**: пайплайн сдачи работает в режиме `remote`,
  а git-lfs в песочнице не работает вовсе. Обоснование — `agent.md` §6.1.
- Каноническое место артефактов — `data/processed/` (было в корне).

**Ограничения среды, зафиксированные в `agent.md` §4.3**
- `git clone` и `git status` в `opendata/` в песочнице падают (git-lfs → `sh.exe` → именованные каналы).
  Обход: `git archive` для проверки коммита.
- Файлы, созданные до старта песочницы, нельзя удалить или переместить.
  ACL руками не правим — такие файлы в `.gitignore`, удаляет пользователь.

**Дальше**
- P1: `data_loader.py`, `turnover_detection.py`, первые тесты, `episodes.parquet` по 20 матчам.
- Пользователю: установить `pytest` и `scikit-learn` в `.cup_env` (в песочнице нет сети)
  и удалить 5 посторонних файлов из корня (команда — в `agent.md` §9).

**Блокеры**
- Нет сети → нельзя установить `pytest`/`scikit-learn` и нельзя прогнать тест чистого клона.
  Оба действия выполняются вне песочницы.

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
