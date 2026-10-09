# Collective Counter-Pressing Patterns

**A data-driven taxonomy of defensive transitions in the Australian A-League**

> 🚧 **Статус: в разработке.** Это заготовка. Финальный README (≤1000 слов,
> ≤2 фигуры/таблицы) собирается на фазе P6 — см. [`docs/work_plan.md`](docs/work_plan.md).

---

## Research question

Как команды коллективно действуют в первые 2–3 секунды после потери мяча, и какие
паттерны поведения связаны с успешным возвратом владения?

Существует ли измеримый паттерн **«разрыв линий»** — передняя линия идёт в контр-прессинг,
а задняя одновременно откатывается к своим воротам — и наоборот, паттерн коллективного
синхронного давления, и насколько он эффективнее?

Проект подан в **Analytics Cup 2.0**, регион **Europe**, тема — *Football: Defensive Positioning*.

## Approach

Триангуляция трёх слоёв данных SkillCorner по A-League 2024/25:

| Слой | Данные | Роль |
|---|---|---|
| Коллективный | XY tracking | траектории, **LSI**, компактность |
| Событийный | Game Intelligence Dynamic Events | детекция эпизодов, тип давления, outcome |
| Физический | Season Physical aggregates | проверка репрезентативности на 175 играх |

**LSI (Line Synchronization Index)** — предлагаемая метрика синхронности линий:

```
LSI = mean(скорость игроков впереди мяча) − mean(скорость игроков позади мяча)
```

Эпизоды потери мяча детектируются по смене владения в tracking, затем OBE группируются
в эпизод по `associated_player_possession_event_id`. Полученные признаки кластеризуются,
кластеры интерпретируются и связываются с outcome-метками SkillCorner
(`stop_possession_danger`, `force_backward`, `beaten_by_possession`, …).

## Getting the data

Данные **не входят** в репозиторий — это требование соревнования.

По умолчанию проект читает данные напрямую с GitHub SkillCorner (`SKC_DATA_ROOT=remote`).
Для локальной разработки склонируйте датасет рядом с проектом:

```bash
git clone https://github.com/SkillCorner/opendata.git opendata
```

и выставьте переключатель:

```bash
# Windows PowerShell
$env:SKC_DATA_ROOT = "local"    # читать из ./opendata/data
$env:SKC_DATA_ROOT = "remote"   # читать с GitHub (по умолчанию для сдачи)
```

> `opendata/` уже добавлен в `.gitignore` — данные не попадут в репозиторий.

## Installation

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Требуется **Python 3.11**.

## Usage

```bash
# TODO (P6): единая точка воспроизведения всех результатов
python scripts/run_all.py
```

## Repository layout

```
src/analytics_cup/     переиспользуемый код (весь код проекта)
notebooks/             тонкие ноутбуки-вызовы
scripts/               точки входа
tests/                 pytest
docs/                  план работ, словарь данных, прогресс
figures/               генерируемые визуализации
agent.md               рабочий контекст проекта
skills/                повторяемые процедуры для агента
```

## License

[MIT](LICENSE.md). Данные SkillCorner лицензией проекта не покрываются и
предоставлены исключительно для участия в Analytics Cup 2.0.
