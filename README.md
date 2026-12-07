# Collective response after ball loss

**Analytics Cup 2.0 · Football: Defensive Positioning**

What do teammates do around the ball after losing possession, and what happens next?

This research describes collective movement after ball loss in 20 SkillCorner
matches. A notebook follows the question, measurements, separately audited
outcomes and model comparison. One optional HTML report shows both teams.

[Example match report](examples/match_1899585.html) ·
[Research notebook](notebooks/submission.ipynb) ·
[Method and definitions](docs/methods.md) ·
[Reproduction instructions](docs/reproducibility.md)

## Data and method

The analysis uses 20 A-League 2024/25 matches from
[SkillCorner Open Data](https://github.com/SkillCorner/opendata), pinned to revision
`02a396ffd09b283c9f092fdedeff11da6d535b66`. Source datasets are not distributed.

Tracking is loaded through kloppy into a native DataBallPy `Game`. Its coordinates,
jersey-number columns, precision and library-added rows are retained. Original
detection flags are added to `game.tracking_data`; source player IDs are matched
to jersey numbers only when joining events. Movement calculations
call `game.tracking_data.add_velocity()` once per Game, without a filter or speed cap. Its
central derivative uses the next frame (0.1 s of look-ahead), so these are
retrospective measurements. Details and possession definitions are described
in the [method](docs/methods.md).

Supplier `counter_press` labels are linked to possession transitions and grouped
into waves with a one-second gap rule. The first qualifying wave provides one
primary attempt per turnover: **637 attempts** in the research sample.
Unlabelled defensive responses are outside this selection.

The analysis anchor **t=0 is the opponent's first control**, which can follow the
previous player's release. It is distinct from the supplier's turnover clock.
Early collective measurements use **0–2 seconds**; event-based regains are assessed
through **5 seconds**. Ball progression over **2–5 seconds** requires an eligible,
uninterrupted observation window.

![Workflow and separate time windows](docs/figures/workflow.png)

The eight measurements describe second-player registration, overlapping CP labels,
approaching-player count, radial movement towards the ball, direction alignment,
another player's sustained approach, contraction of a fixed local group and
goal-side player count. They are observed proxies, not verified tactical roles or
a tactical-quality score. Detected and extrapolated positions remain distinct;
missing measurements are never replaced with zero.

## Findings and example

The source-event audit identifies **12 regains** and **12 unknown outcomes** among
637 attempts. Unknown outcomes are excluded from the regain-rate denominator.

The models predict longitudinal ball displacement in the opponent's attacking
direction from second 2 to second 5, rather than regain probability.
For 144 eligible continuing attacks, exploratory leave-one-match-out validation
gave progression MAE **10.48 m** for the context baseline and **10.79 m** with the
eight components. Added predictive benefit was not established. This is a
development analysis on previously inspected data, not an independent external
test or a causal estimate.

A timing sensitivity check found additional observed approach series on the
third second in **59 of 244 attempts** eligible under both windows. These are
distinct players observed over time, not necessarily simultaneous approaches.

![Additional observed approaches on the third second](docs/figures/third_second.png)

The illustrated Wellington episode grows from one to three players with a
confirmed approach series when the third second is included. It is a selected
example, not evidence that more approaching players cause better outcomes.
The offline example report includes all 34 primary attempts from match 1899585,
including known and unknown outcomes for both teams.

## Install and run

Use Python 3.11. From the repository root:

```sh
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1
# Linux/macOS: source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip install --no-deps .
```

A fresh Windows/Python 3.11.16 installation and full 20-match calculation were
verified using uv; see the [verification record](docs/reproducibility.md#fresh-verification--25-november-2026)
for the commands and environment-specific limits.

Generate one offline report and its CSV from the pinned remote source:

```sh
python scripts/build_match_report.py --match-id 1899585 --source remote --output data/processed/match_1899585.html
```

For downloaded data use `--source local --data-root opendata/data`. Open the HTML
in a browser. Its sibling CSV contains every primary attempt, all measurements,
nullable outcomes and source evidence IDs. The report embeds all images.

From Python, using the configured source:

```python
from analytics_cup.report import build_match_report

build_match_report(1899585, "data/processed/match_1899585.html")
```

## Reproduce the research

Obtain the pinned source files following the reproduction instructions, then run:

```sh
python scripts/reproduce_project.py --workspace build/reproduction_run --data-root opendata/data
```

The workspace must be new. One sequential pipeline builds attempts, components
and audited outcomes, then fits the final models, exports both example matches
and checks report completeness, timing and figures. Processed caches are not copied into
the workspace.

Start reading with `notebooks/submission.ipynb`: it follows the question from
source data to measurements, outcomes, model comparison and interpretation.
Run its copy inside the new workspace to inspect the fresh calculation. With
no outputs present, it builds the research tables; `RECOMPUTE=True` rebuilds them.
Use a Jupyter environment with the project dependencies installed.

Source modules cover configuration, data, episodes, features, outcomes, reports
and research. `scripts/` contains the two entry points above. Development tests
and historical experiments are kept locally and
excluded from the submitted project.

## Licence and scope

Project code: [MIT](LICENSE.md). SkillCorner retains data rights; the datasets
are not covered by this licence. Validity beyond the supplied league and
practitioner usefulness have not been independently established. The documented
Windows/Python 3.11 reproduction does not establish compatibility with every
platform; see the reproduction record and limitations.
