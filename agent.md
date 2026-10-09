# agent.md — рабочий контекст проекта

> Этот файл — постоянная «память» агента о проекте. Держи его в актуальном состоянии:
> при изменении правил, данных, окружения или архитектуры — правь здесь, а не в переписке.
>
> **Последнее обновление:** 2026-10-09
> **Правила соревнования:** https://pysport.org/analytics-cup/editions/analytics-cup2/rules (проверено 2026-10-09)

---

## 1. Что это за проект

**Соревнование:** SkillCorner × PySport **Analytics Cup 2.0** (второе издание).
**Трек:** треков нет. Свободная тема + один предложенный реальный сценарий на каждый вид спорта.
**Наш вид спорта:** Football — датасет Australia A-League 2024/25.
**Предложенная тема (совпадает с нашим проектом):** *Defensive Positioning* —
«How can tracking and contextual data help us better understand the way players and teams defend?»

**Тема проекта (working title):**
*Collective Counter-Pressing Patterns: A Data-Driven Taxonomy of Defensive Transitions in the A-League*

**Исследовательский вопрос:**
Как команды коллективно действуют в первые 2–3 секунды после потери мяча, и какие паттерны
связаны с успешным возвратом владения? Существует ли измеримый паттерн «разрыв линий»
(передняя линия идёт в контр-прессинг, задняя откатывается) и паттерн синхронного давления?

**Ключевая заявленная метрика:** **LSI (Line Synchronization Index)** —
`avg_speed(игроки впереди мяча) − avg_speed(игроки позади мяча)`.

---

## 2. Жёсткие правила (нарушение = дисквалификация или снятие баллов)

Источник: страница Rules. Цитаты — по смыслу, дословно сверяй по ссылке выше.

### 2.1 Что можно и нельзя
1. **Только данные SkillCorner этого события** (или прошлых Analytics Cup).
   Использование дополнительных данных (видео, дополнительные матчи tracking/event, полученные вне конкурса)
   → **немедленная дисквалификация**. Финалістам могут выдать доп. данные под EULA — только им и только после 8 января.
2. Результат должен быть **воспроизводим без проприетарного ПО** (никакого Excel, Tableau, PowerBI).
3. Работа должна быть **новой**, созданной специально для кубка. Сторонние библиотеки/фреймворки использовать
   можно, если они нормально лицензированы и указаны. Нельзя переотправлять старый проект.
4. Лицензия — **open-source (MIT, Apache 2.0 или аналогичная)**, репозиторий публичный,
   работа остаётся open-source бессрочно.

### 2.2 Что именно сдаётся (это ДРУГОЙ формат, чем был в 1-м издании!)
В Analytics Cup 2.0 **нет Research Track** и нет `submission.ipynb`. Сдача = **три артефакта**:

| # | Артефакт | Требование |
|---|----------|-----------|
| 1 | **Видео на YouTube** | ≤ **1 минуты**, «elevator pitch», озвучено и представлено самим участником или напарником |
| 2 | **Публичный GitHub-репозиторий** | **все** ресурсы, файлы и код проекта (кроме данных), open-source лицензия, файл **`LICENSE.md`**, проект должен **работать «из коробки»** |
| 3 | **`README.md`** | ≤ **1000 слов**, максимум **2 фигуры/таблицы** (в любой комбинации), плюс инструкция по запуску в чистом окружении |

Подача: **https://submissions.analytics-cup.org/** (сначала регистрация).
Видео ≤1 мин и README ≤1000 слов — это главный канал коммуникации; судьи видят их первыми.

### 2.3 Критерии оценки (по 20% каждый, ровно 5)
| Критерий | Что оценивают |
|---|---|
| **Relevance** | Решает ли проект осмысленную спортивную задачу, полезную аналитикам/тренерам |
| **Methodology** | Техническая обоснованность, прозрачность, адекватность метода вопросу |
| **Originality** | Свежая идея / подход / применение |
| **Communication** | Ясность изложения, качество доказательств и визуализаций |
| **Open-source potential** | Могут ли другие воспроизвести, переиспользовать и развить работу |

### 2.4 Основания для дисквалификации
- нарушение правил или кодекса поведения;
- плагиат / неоригинальная работа;
- ложная информация при регистрации;
- попытка манипулировать процессом ревью;
- **сдача после дедлайна**;
- **работа, которая не запускается «из коробки»**;
- использование дополнительных данных.

### 2.5 Ключевые даты (по состоянию на 2026-10-09, до дедлайна 70 дней)
| Дата | Событие |
|---|---|
| 9 сен 2026 | Открытие челленджа, регистрация индивидуальная |
| **18 дек 2026** | **Дедлайн подачи** (регистрация уже пройдена) |
| 8 янв 2027 | Объявление финалистов |
| **17 фев 2027** | **Европейский финал — Париж** ← наш финал |
| 24 фев 2027 | Финал США — Бостон (не наш) |

### 2.6 Формат участия и призы

> ✅ **НАШ ВЫБОР (зафиксировано 2026-10-09):**
> - **Регион:** Europe 🇪🇺 — финал **17 февраля 2027, Париж**
> - **Состав:** 1 человек, индивидуальная заявка
> - **Спорт:** Football, датасет Australia A-League 2024/25
> - **Регистрация:** ✅ пройдена
>
> **Что из этого следует:**
> - Видео ≤60 с озвучивает и представляет сам участник — напарника нет, делегировать некому.
> - При выходе в финал — личная поездка в Париж 17.02.2027; travel и проживание не компенсируются.
> - Призы в евро: €500 финалисту (одна выплата на заявку), €1 500 грант победителю.
> - Basketball-заявку подавать не планируем: весь проект на A-League.
> - Регистрация пройдена → пункт «зарегистрироваться» в `skills/submission-check.md` §E закрыт.

- Индивидуально или **командой максимум из 2 человек**.
- Регион — **только один**: либо Europe (Париж), либо USA (Бостон). Можно выбрать независимо от места жительства,
  но нужно быть готовым приехать на финал лично (удалённые выступления **не принимаются**).
- Внутри региона можно сдать **одну Football-заявку и одну Basketball-заявку** (отдельные сдачи).
- 6 финалистов в каждом регионе → **€500 / $500** каждому (одна выплата на заявку, независимо от размера команды).
- Победитель региона → **€1 500 / $1 500** грантом на превращение проекта в Python-пакет или
  осмысленный PR в существующий open-source пакет. Грант выплачивается после сдачи deliverable.
- Сотрудники SkillCorner и PySport участвовать могут, но призов и выступлений не получают.

> ⚠️ **Важно:** текущий `docs/one_pager.md` написан под **Research Track 1-го издания**
> (`submission.ipynb` ≤2000 слов + abstract ≤500 слов). В Cup 2.0 такого трека нет.
> Документ нужно переписать под 3 артефакта из п. 2.2.

---

## 3. Данные

Источник: https://github.com/SkillCorner/opendata — **локальный клон лежит в `opendata/`** (вложенный git-репозиторий).

### 3.1 Что реально есть в клоне (проверено 2026-10-09)

| Датасет | Объём | Формат | Где |
|---|---|---|---|
| XY Tracking Data | **20 матчей** | `{match_id}_tracking_extrapolated.jsonl` | `opendata/data/matches/<id>/` |
| Game Intelligence Dynamic Events | **20 матчей** | `{match_id}_dynamic_events.csv` | `opendata/data/matches/<id>/` |
| Phases of Play | **20 матчей** | `{match_id}_phases_of_play.csv` | `opendata/data/matches/<id>/` |
| Метаданные матча | 20 | `{match_id}_match.json` + `data/matches.json` | `opendata/data/` |
| Body Pose | 2 матча | `.jsonl.gz` + `MANIFEST.json` | `opendata/data/bodypose/` |
| Physical aggregates (сезон) | 175 игр | 3 × CSV | `opendata/data/aggregates/` |
| OBR aggregates | сезон | CSV | `opendata/data/aggregates/` |
| Passing aggregates | сезон | CSV | `opendata/data/aggregates/` |

> 📌 **Исправление к `docs/data_dictionary.md`:** там написано «Dynamic Events — 10 матчей».
> Фактически **events и tracking есть для всех 20 матчей**. Пересечение = 20, а не 10.
> Пересчитай все ожидаемые N и обнови документ.

### 3.2 Промежуточные артефакты (не коммитить!)

Канонический путь — `data/processed/`. В корне остались **дубликаты**, которые
песочница удалить не может (см. §4.3) — их удаляет пользователь вручную.

| Файл | Что внутри | Комментарий |
|---|---|---|
| `data/processed/df.parquet` | 59 029 × 160 — tracking в широком формате **только для матча 1886347** | рабочий кеш |
| `data/processed/final_df.parquet` | 5 652 × 52 — OBE (counter_press + recovery_press) **по всем 20 матчам** | **только event-поля, tracking-фич там НЕТ** |

**Критично:** `final_df.parquet` — это выгрузка событий после фильтра качества,
а **не** результат `compute_obe_tracking_features`. Колонок `lsi`, `directional_lsi`,
`compactness_start/end`, `delta_compactness`, `spread`, `n_players_near_ball`, `avg_velocity`
в нём **нет**. То есть tracking-часть пайплайна ещё ни разу не отработала до конца.

### 3.3 Найденные проблемы в данных
- `separation_start`, `separation_end`, `separation_gain`, `inside_defensive_shape_start/end`
  — **100% NaN** в `final_df.parquet`. Прокси **LSI-alt** из `docs/data_dictionary.md`
  (`-separation_gain - last_defensive_line_height_gain`) **невычислим**. Убрать или заменить.
- `speed_avg` — 1.4% пропусков.
- Отдельные игроки (напр. `home_5`, `away_29`, `away_6`) имеют ~93% пропусков позиций — это
  запасные/вышедшие на замену; при расчёте командных метрик нужен учёт `is_detected` и
  фактического состава на кадре.
- Частота tracking — 10 fps (10 кадров = 1 сек). Окно «2–3 секунды» = 20–30 кадров.

---

## 4. Окружение

### 4.1 Рабочее окружение (использовать его!)
```
D:\anaconda\envs\.cup_env\python.exe      # Python 3.11.16, Anaconda
```
Это зарегистрированный Jupyter-ядро **`cup_env_ker`** (display_name: `Python (analytics_cup)`).

Установлено: `pandas 2.3.3`, `numpy 2.2.6`, `pyarrow 22.0.0`, `scipy 1.17.1`,
`matplotlib 3.11.1`, `seaborn 0.13.2`, `mplsoccer 1.8.0`, `kloppy 3.19.0`,
`databallpy 0.8.1`, `skillcorner 3.2.0`, `skillcornerviz 1.2.2`.

**Не установлено (и понадобится):** `scikit-learn`, `statsmodels`, `streamlit`, `pytest`.
Ставить **в `.cup_env`**, затем зафиксировать в `requirements.txt`.

Другие окружения на машине: `D:\anaconda\envs\fifa2026` (не наш), `Python311`
(`%LOCALAPPDATA%\Programs\Python\Python311`, kernels `.henv` / `.senv` — сломан/неполный).
Bundled Python харнесса (3.12) **не использовать** — там нет ни `pyarrow`, ни `kloppy`.

### 4.2 Сетевые ограничения
Локальные процессы в песочнице **не имеют доступа в интернет**
(`URLError: [SSL: UNEXPECTED_EOF_WHILE_READING]`, `curl: (35) schannel ... SEC_E_NO_CREDENTIALS`).

Следствия:
- `skillcorner.load(...)` с GitHub-URL'ов **в песочнице упадёт**. Использовать локальные файлы
  из `opendata/data/` через переключатель `SKC_DATA_ROOT` (см. `skills/data-loading.md`).
- Для интернета в исследованиях использовать инструмент `web_fetch` / `web_search`, а не `requests`.
- Финальная сдача **обязана** тянуть данные из GitHub (нельзя коммитить данные) — это проверяется
  отдельно в чистом окружении вне песочницы.

### 4.3 Прочее по среде

**Git в песочнице (важно, проверено 2026-10-09):**

| Операция | Статус | Причина / обход |
|---|---|---|
| `git init`, `add`, `commit`, `log`, `ls-files`, `rev-parse`, `rm --cached`, `archive` | ✅ работают | — |
| `git status` / `diff` в `opendata/` | ❌ падает | репозиторий использует **git-lfs** (`filter.lfs.process`), а песочница блокирует именованные каналы → `sh.exe: couldn't create signal pipe` |
| `git clone` (в т.ч. локальный) | ❌ падает | локальный транспорт запускает `sh.exe` |
| что-либо через `\|` в PowerShell для git | ❌ падает | то же |

**Обходы:**
- Для проверки содержимого коммита использовать `git archive HEAD -o file.tar` + `tar -xf` —
  это не spawn'ит shell и работает.
- `git status` в корневом репозитории работает (там нет LFS-файлов).
- **Тест «чистого клона» обязан прогоняться вне песочницы** — в ней его не сделать.

**Прочее:**
- `git` identity уже настроен: `permyakov-andrew` / `permyakov.andrew1990@gmail.com`.
- Песочница DSH: workspace-write для `D:\analytics_cup2026`. Права на папку были починены
  2026-10-09, откат-скрипт лежит в `.dsh_acl_recovery/` (в git не коммитить).
- ⚠️ **Файлы, созданные до старта песочницы, нельзя удалить или переместить** из-под неё
  (`Remove-Item` / `Move-Item` → «Отказано в доступе»), хотя чтение, копирование и перезапись работают.
  Это унаследованный ACE `Everyone:(CI)(DENY)(S,DC)` + отсутствие у этих файлов ACE песочницы.
  **ACL руками не правим.** Такие файлы добавляются в `.gitignore`, а удаляет их пользователь вручную.
- Сайт pysport.org рендерится на клиенте — `web_fetch` отдаёт только `<title>`.
  Читать через `https://api.microlink.io/?url=<encoded>&meta=false&data.text.selector=body&data.text.type=text`.

---

## 5. Текущее состояние кода: технический долг

### 5.1 Что есть
- **Репозиторий инициализирован** (2026-10-09, ветка `main`, коммит `186c7b3`). См. §9.
- `turnovers.ipynb` — 112 ячеек, основной «черновик»: загрузка через `kloppy` + `databallpy`,
  функции `compute_*`, `detect_turnovers`, анимация через `FuncAnimation`/`mplsoccer`.
- `opendata/test.ipynb` — 44 ячейки, эксперименты с загрузкой tracking/events/phases
  и нормализацией направления атаки (полезный референс).
- `src/analytics_cup/config.py` — переключатель источника данных и константы (готов, протестирован).
- `pyproject.toml` — позволяет `pip install -e .` и `import analytics_cup`.
- `docs/one_pager.md` — под старый формат Research Track, с плейсхолдерами `[ваше имя]`, `[дата]`.
- `docs/data_dictionary.md` — подробный, но часть полей и объёмов устарела (см. §3.1, §3.3).
- `docs/work_plan.md`, `docs/progress.md` — план и журнал (заполнены).
- `skills/` — 4 навыка + README.

**Мусор, подлежащий ручному удалению пользователем** (переместить/удалить из песочницы нельзя, §4.3):

| Файл | Почему |
|---|---|
| `df.parquet`, `final_df.parquet` (в корне) | дубликаты: канонические копии уже в `data/processed/` |
| `events.ipynb` | пустой файл (0 байт), создан по ошибке |
| `Новый текстовый документ.txt` | черновик структуры, перенесён в §6.1 |
| `20250216 - Dynamic Events CSV Specifications.pdf` | проприетарная документация SkillCorner, не распространяем |

Все четыре позиции уже в `.gitignore`, в коммит не попадут.

### 5.2 Подтверждённые баги (обязательны к исправлению)
1. **`compute_lsi_for_frame`** — `if not velocities_ahead or not velocities_behind: return np.nan`
   стоит **внутри** цикла `for pid in player_ids:` (строки ~156–158 / ~432–433).
   Функция возвращает результат уже на первом игроке → LSI почти всегда `NaN`.
2. **Дубликат `compute_lsi_for_frame`** — вторая версия (ячейка 63) печатает `print(ball_x)`,
   `print(velocities_ahead, ...)` и вообще **не инициализирует списки** → `NameError`.
3. **`compute_directional_lsi_for_frame`** — те же проблемы: `return np.nan` внутри цикла;
   `any(pd.isna(v) for v in [...])` **перекрывает** переменную `v` (скорость) в генераторе;
   списки не сбрасываются между вызовами.
4. **`compute_obe_tracking_features`** — в одной версии `attacking_l2r = True` захардкожен,
   а рядом `print(attacking_left_to_right)` → `NameError` (`attacking_left_to_right` не определён).
   В другой версии `attacking_l2r = row['attacking_side'] == 'left_to_right'`, где `row` —
   переменная цикла `for index, row in window.iterrows()`, то есть **shadowing** и обращение
   к последней строке окна вместо строки OBE.
5. **`get_pressure_info.get_event_data`** — печатает глобальный `match_id` вместо `self.match_id`
   (строка `print(f"ID матча: {match_id}")`).
6. **`game.get_column_ids(team_prefix, players, idx=index)`** — передаётся **индекс DataFrame**
   (`index` из `window.iterrows()`), а не позиция строки. После фильтрации `window`
   индекс не совпадает с номером кадра → неверный состав игроков.
7. `compute_compactness` использует `if x_col not in row` (проверка по индексу Series) —
   работает, но хрупко; для датафрейма вызов с `pd.Series`/`DataFrame` смешан.
8. Ячейка 65: `obe = ` — синтаксически невалидна (артефакт черновика).

### 5.3 Прочее
- В ноутбуке — **три-четыре копии** одних и тех же функций. Это главный источник путаницы.
  Всё выносится в `src/`, в ноутбуке остаются только вызовы.
- Анимация в `opendata/test.ipynb` использует `enriched_tracking_data` с merge по игрокам
  и переворотом координат — рабочий паттерн, но переписан ad-hoc.

---

## 6. Соглашения проекта

### 6.1 Структура репозитория

Фактическое состояние после P0 (✅ — уже есть, ⬜ — план):

```
analytics_cup2026/
├── src/analytics_cup/          # весь переиспользуемый код (пакет)
│   ├── __init__.py             # ✅
│   ├── config.py               # ✅ пути, SKC_DATA_ROOT, константы
│   ├── data_loader.py          # ⬜ P1: загрузка tracking/events/phases/meta
│   ├── turnover_detection.py   # ⬜ P1: детекция смены владения
│   ├── event_processor.py      # ⬜ P1: OBE → эпизоды, фильтр качества
│   ├── tracking_processor.py   # ⬜ P2: LSI, компактность и др.
│   ├── features.py             # ⬜ P2: сборка матрицы признаков
│   ├── clustering.py           # ⬜ P3: кластеризация + устойчивость
│   ├── outcomes.py             # ⬜ P4: связь кластеров с outcome-метками
│   └── visualization.py        # ⬜ P5: графики и анимации
├── notebooks/                  # ⬜ P1+: тонкие ноутбуки-вызовы
├── scripts/                    # ⬜ P6: run_all.py и CLI
├── tests/                      # ⬜ P1: pytest
├── figures/                    # ✅ каталог, содержимое не коммитится
├── data/processed/             # ✅ канонические .parquet (вне git)
├── docs/                       # ✅ one_pager, data_dictionary, work_plan, progress
├── skills/                     # ✅ процедуры для агента
├── README.md                   # ✅ заготовка (финал ≤1000 слов в P6)
├── LICENSE.md                  # ✅ MIT
├── requirements.txt            # ✅ пины окружения
├── pyproject.toml              # ✅ пакет + pytest config
├── .gitignore                  # ✅
└── agent.md                    # ✅ этот файл
```

**`opendata/` — добавлен в `.gitignore`, НЕ submodule.**

Почему не submodule:
1. Пайплайн сдачи работает в режиме `remote` и локальный клон ему не нужен.
2. `git submodule add` требует сети, которой в песочнице нет, а `git-lfs`
   в этом репозитории через песочницу не работает вовсе (§4.3).
3. Клон SkillCorner/opendata тянет сотни мегабайт через LFS — для судьи это
   лишний барьер на пути к «работает из коробки».

Склонировать локально (для режима `local`, опционально):
```bash
git clone https://github.com/SkillCorner/opendata.git opendata
```

### 6.2 Код
- Python 3.11, `from __future__ import annotations` не обязателен.
- Стиль: PEP 8, тип-хинты в публичных функциях, docstring в Google-стиле (как в существующем коде — он хороший).
- Никаких `print` в библиотечном коде → `logging`.
- Чистые функции: DataFrame на входе/выходе, без глобального состояния.
- Итерация по кадрам — только векторised где возможно; чистый `iterrows()` на 59k кадров × 5652 события недопустим
  (сейчас именно так — это узкое место).
- `idx=` в `get_column_ids` передавать **позиционный номер строки** явно и с тестом.

### 6.3 Данные
- **Никогда** не коммитить `*.jsonl`, `*.parquet`, `*.csv` из `data/` в git.
- Данные грузятся через `config.DATA_SOURCE` (`SKC_DATA_ROOT`):
  - `local` → `opendata/data/...` (разработка в песочнице);
  - `remote` → `https://raw.githubusercontent.com/SkillCorner/opendata/master/...` (сдача).
    Для tracking обязателен `media.githubusercontent.com` — файлы в Git LFS.
- Канонические промежуточные артефакты — `data/processed/*.parquet` (в `.gitignore`).

### 6.4 Определение готовности (Definition of Done)
- [ ] `pytest` зелёный, есть тесты на `detect_turnovers`, LSI и сборку признаков.
- [ ] `python scripts/run_all.py` на чистом окружении проходит end-to-end.
- [ ] `requirements.txt` фиксирует версии, установка из него достаточна.
- [ ] README ≤1000 слов, ≤2 фигуры/таблицы, есть инструкция запуска в чистом окружении.
- [ ] `LICENSE.md` (MIT) на месте.
- [ ] В репозитории нет больших файлов данных.
- [ ] Видео ≤1 мин загружено на YouTube, озвучено участником.
- [ ] Проверено, что в проекте нет ни одного внешнего источника данных.

---

## 7. Инструкции агенту

### 7.1 Обязательно
- Перед изменением кода читай `skills/` — там пошаговые процедуры под типовые задачи.
- Все вычисления запускай через `D:\anaconda\envs\.cup_env\python.exe`.
- Любую новую метрику сопровождай тестом и записью в `docs/data_dictionary.md`.
- Веди `docs/progress.md`: каждая сессия — дата, что сделано, что дальше, блокеры.
- Проверяй вывод на **реальных** данных (`final_df.parquet`, `df.parquet`), не на моках.

### 7.2 Запрещено
- ❌ Добавлять любые данные вне датасета SkillCorner этого события.
- ❌ Коммитить `opendata/data/**`, `*.parquet`, `*.jsonl`.
- ❌ Оставлять в репозитории код, который не запускается «из коробки».
- ❌ Использовать Excel/Tableau/PowerBI в пайплайне или в инструкции.
- ❌ Считать `separation_gain` / `inside_defensive_shape` — они пустые в этом датасете.
- ❌ Править `agent.md` без обновления даты в шапке.

### 7.3 Быстрые команды
```powershell
# Интерпретатор проекта
D:\anaconda\envs\.cup_env\python.exe

# Запуск из исходников без установки
$env:PYTHONPATH = "D:\analytics_cup2026\src"

# Установка недостающего (требует сети — в песочнице недоступно)
D:\anaconda\envs\.cup_env\python.exe -m pip install scikit-learn pytest statsmodels

# Профиль артефактов
D:\anaconda\envs\.cup_env\python.exe -c "import pandas as pd; df=pd.read_parquet('data/processed/final_df.parquet'); print(df.shape); print(df.isna().mean().sort_values(ascending=False).head(20))"

# Тесты
D:\anaconda\envs\.cup_env\python.exe -m pytest tests -q

# Содержимое коммита без git clone (в песочнице clone не работает)
git archive HEAD -o data\processed\_head.tar; tar -xf data\processed\_head.tar -C <пустая-папка>
```
```bash
# Чтение JS-рендеримых страниц (web_fetch не умеет JS)
https://api.microlink.io/?url=<URL-ENCODED>&meta=false&data.text.selector=body&data.text.type=text
```

---

## 8. Ссылки

- Правила: https://pysport.org/analytics-cup/editions/analytics-cup2/rules
- Обзор: https://pysport.org/analytics-cup/editions/analytics-cup2/overview
- Даты: https://pysport.org/analytics-cup/editions/analytics-cup2/key-dates
- Данные Football: https://github.com/SkillCorner/opendata
- Данные Basketball: https://github.com/SkillCorner/opendata-basketball
- Шаблон Research Track 1-го издания (устарел для Cup 2.0): https://github.com/PySport/analytics_cup_research
- Подача: https://submissions.analytics-cup.org/
- Спецификация Dynamic Events: `https://github.com/SkillCorner/opendata/blob/master/docs/`
  (локальная копия PDF в корне в git не коммитится)

---

## 9. Состояние работ

| Фаза | Статус | Комментарий |
|---|---|---|
| **P0** Гигиена репозитория и каркас | ✅ **выполнено 2026-10-09** | коммит `186c7b3`, 20 файлов, данных нет |
| P1 Данные и пайплайн эпизодов | ⬜ следующая | `data_loader.py`, `turnover_detection.py`, тесты |
| P2 Tracking-признаки | ⬜ | критический путь, нужна векторизация |
| P3 Кластеризация | ⬜ | требует `scikit-learn` (не установлен) |
| P4 Связь с исходом | ⬜ | |
| P5 Визуализация | ⬜ | |
| P6 README и документация | ⬜ | |
| P7 Видео ≤60 с | ⬜ | |
| P8 Верификация и подача | ⬜ | цель — 15 декабря |

### Что сделано в P0
- `git init -b main`, первый коммит `186c7b3`, 20 файлов, 1.42 MiB, **данных нет**.
- `.gitignore` — исключены `opendata/`, `data/**`, все бинарные форматы данных,
  артефакты песочницы, сгенерированные фигуры и 4 посторонних локальных файла.
- `LICENSE.md` (MIT) + оговорка, что данные SkillCorner лицензией не покрыты.
- `requirements.txt` с пинами рабочего окружения.
- `pyproject.toml` — `pip install -e .` и конфиг pytest.
- `src/analytics_cup/config.py` — протестирован в обоих режимах (`local`/`remote`).
- `README.md` — заготовка с инструкцией по данным.
- Проверено: экспорт коммита через `git archive` даёт 20 файлов, без данных,
  пакет `analytics_cup` импортируется из чистого экспорта.

### Осталось на ручную уборку (см. §4.3)
Удалить из `D:\analytics_cup2026` в обычной консоли (вне песочницы):

```powershell
Remove-Item "D:\analytics_cup2026\df.parquet", "D:\analytics_cup2026\final_df.parquet",
            "D:\analytics_cup2026\events.ipynb", "D:\analytics_cup2026\Новый текстовый документ.txt",
            "D:\analytics_cup2026\20250216 - Dynamic Events CSV Specifications.pdf"
```

### Следующий шаг — P1
1. `data_loader.py`: загрузка tracking через kloppy, events/phases/meta — по `skills/data-loading.md`.
2. `turnover_detection.py`: перенос `detect_turnovers` из ноутбука, `min_possession_frames=3`.
3. `tests/` + `pytest` (пакет ещё не установлен — нужен `pip install pytest`).
4. Собрать `data/processed/episodes.parquet` по 20 матчам, сверить с эталоном 5 652 OBE.
