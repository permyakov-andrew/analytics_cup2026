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

### 3.2 Промежуточные артефакты в корне (не коммитить!)
| Файл | Что внутри | Комментарий |
|---|---|---|
| `df.parquet` | 59 029 × 160 — tracking в широком формате **только для матча 1886347** | рабочий кеш |
| `final_df.parquet` | 5 652 × 52 — OBE (counter_press + recovery_press) **по всем 20 матчам** | **только event-поля, tracking-фич там НЕТ** |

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
- `git` в песочнице падает при передаче вывода через pipe
  (`fatal: couldn't create signal pipe`). Запускать `git` без пайпов.
- Песочница DSH: workspace-write для `D:\analytics_cup2026`. Права на папку были починены
  2026-10-09, откат-скрипт лежит в `.dsh_acl_recovery/` (в git не коммитить).
- Сайт pysport.org рендерится на клиенте — `web_fetch` отдаёт только `<title>`.
  Читать через `https://api.microlink.io/?url=<encoded>&meta=false&data.text.selector=body&data.text.type=text`.

---

## 5. Текущее состояние кода: технический долг

### 5.1 Что есть
- `turnovers.ipynb` — 112 ячеек, основной «черновик»: загрузка через `kloppy` + `databallpy`,
  функции `compute_*`, `detect_turnovers`, анимация через `FuncAnimation`/`mplsoccer`.
- `opendata/test.ipynb` — 44 ячейки, эксперименты с загрузкой tracking/events/phases
  и нормализацией направления атаки (полезный референс).
- `events.ipynb` — **0 байт**, пустой.
- `docs/one_pager.md` — под старый формат Research Track, с плейсхолдерами `[ваше имя]`, `[дата]`.
- `docs/data_dictionary.md` — подробный, но часть полей и объёмов устарела (см. §3.1, §3.3).
- `docs/progress.md` — **пустой**.
- `Новый текстовый документ.txt` — план структуры репозитория (ещё не реализован).
- `src/` в корне проекта **отсутствует** — весь код живёт в ноутбуках.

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

### 6.1 Целевая структура репозитория
```
analytics-cup-2/
├── src/analytics_cup/          # весь переиспользуемый код (пакет)
│   ├── config.py               # пути, константы (SKC_DATA_ROOT, окна, fps)
│   ├── data_loader.py          # загрузка tracking/events/phases/meta
│   ├── turnover_detection.py   # детекция смены владения
│   ├── event_processor.py      # OBE → эпизоды, фильтр качества
│   ├── tracking_processor.py   # LSI, компактность, спред и др.
│   ├── features.py             # сборка матрицы признаков
│   ├── fusion.py               # слияние tracking + events по possession id
│   ├── clustering.py           # кластеризация + устойчивость
│   ├── outcomes.py             # связь кластеров с outcome-метками
│   └── visualization.py        # графики и анимации
├── notebooks/                  # тонкие ноутбуки-вызовы (01_eda, 02_..., 06_viz)
├── scripts/                    # CLI: build_features.py, run_clustering.py
├── tests/                      # pytest
├── figures/                    # генерируемые артефакты (не коммитить или только финальные)
├── docs/                       # one_pager.md, data_dictionary.md, work_plan.md
├── README.md                   # ≤1000 слов, ≤2 фигуры/таблицы
├── LICENSE.md                  # MIT
├── requirements.txt            # фиксированные версии из .cup_env
├── .gitignore                  # data/, *.parquet, .dsh_acl_recovery/, _scratch/
└── agent.md                    # этот файл
```
`opendata/` — не коммитить как есть; оформить как git submodule (`git submodule add`)
или добавить в `.gitignore` и описать в README, как клонировать.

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
- Данные грузятся через `config.SKC_DATA_ROOT`:
  - `local` → `opendata/data/...` (разработка в песочнице);
  - `remote` → `https://raw.githubusercontent.com/SkillCorner/opendata/master/...` (сдача).
- `df.parquet` / `final_df.parquet` — временный кеш, в `.gitignore`.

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

# Установка недостающего
D:\anaconda\envs\.cup_env\python.exe -m pip install scikit-learn pytest statsmodels

# Профиль артефактов
D:\anaconda\envs\.cup_env\python.exe -c "import pandas as pd; df=pd.read_parquet('final_df.parquet'); print(df.shape); print(df.isna().mean().sort_values(ascending=False).head(20))"

# Тесты
D:\anaconda\envs\.cup_env\python.exe -m pytest tests -q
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
- Спецификация Dynamic Events (PDF в корне): `20250216 - Dynamic Events CSV Specifications.pdf`
