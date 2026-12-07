# Reproducing the analysis

## Environment and data

Use Python 3.11 and a new environment, from the repository root:

```sh
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# Linux/macOS: source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip install --no-deps .
```

`requirements.txt` pins direct dependencies; their transitive dependencies are
resolved during installation. Development tests are maintained locally and are
not distributed.
To read and execute the notebook, use Jupyter with this environment's interpreter
and dependencies (install Jupyter separately if needed).

Use the pinned SkillCorner source revision. No raw dataset is distributed.
With Git LFS installed and no existing `opendata` directory:

```sh
git lfs install
git clone https://github.com/SkillCorner/opendata.git opendata
git -C opendata checkout 02a396ffd09b283c9f092fdedeff11da6d535b66
git -C opendata lfs pull
```

The data directory must contain `matches.json` and `matches/<id>/`, with match
metadata, Dynamic Events, Phases of Play and actual extrapolated tracking JSONL.
A Git LFS pointer is not tracking data. `SKC_LOCAL_DATA_DIR` can point to another
local data directory. Research uses the 20 locally available matches.

## One match

```sh
python scripts/build_match_report.py --match-id 1899585 --source remote --output data/processed/match_1899585.html
```

For local data use `--source local --data-root opendata/data`. The command writes
one offline HTML for both teams and a sibling CSV. It uses the configured native
Game cache. The Python equivalent is `build_match_report(match_id, html_path)`.
The final notebook cell shows that operation; `BUILD_REPORT=True` enables it.

## Complete fresh calculation

```sh
python scripts/reproduce_project.py --workspace build/reproduction_run --data-root opendata/data
```

The workspace must be new and must not contain the source project. The runner
copies code and the notebooks, but no processed tables or tracking caches.
It reads raw files from `--data-root` and writes new results in the workspace.

The sequence is:

2. Build primary attempts, measurements, context variants, local profiles and
   source-event outcomes in one pass through the matches.
3. Apply final continuity exclusions and fit the predefined models and hypothesis.
4. Export matches 2007721 and 1899585 and validate both complete reports.
5. Compare registration/movement windows and rebuild the README figures.

There are eight calculation stages. Earlier episode/LSI methods,
historical pre-audit model fits and the custom notebook generator are archived.
No historical processed tables are required. The runner records stage durations,
return codes and log names in `reproduction.json`, and package versions in
`environment.txt`. On failure, read the named log. Start a new workspace for a
fresh run; the earlier `--resume` and `--reference` options have been removed.

## Reading the outputs

Under the workspace's `data/processed/`:

| Directory / file | Contents |
|---|---|
| `measurements.json` | Data revision, number of matches/attempts and outcome counts |
| `attempts/` | Primary attempts and CP label membership |
| `measurements/` | Context features and predefined measurement variants |
| `local/` | Local observation features, profiles and wider guard-band features |
| `hypothesis/` | Eligible candidate tables for the fixed hypothesis |
| `outcomes/` | Audited outcomes and supporting source events |
| `validation/` | Final cohorts, exclusions, held-out predictions and model/hypothesis results |
| `match_reports/` | One HTML and one CSV for each example match |
| `report_checks/` | Acceptance counts against separately audited outcomes |
| `timing/` | Two-/three-second registration and movement comparisons |

Open `notebooks/submission.ipynb` **inside that workspace** and run all cells
with the project environment. It reads those freshly computed results. When
required tables are absent, it calculates them; `RECOMPUTE=True` rebuilds all
research tables. It does not build the full HTML reports unless `BUILD_REPORT`
is set to True. Research computation and report generation are explicit.

## Verification and limits

The compact implementation preserves the source-event definitions, DataBallPy
velocities, observation masks, feature variants, outcome audit, cohorts,
leave-one-match-out models, fixed hypothesis and two-/three-second sensitivity.
The previous report classes, multi-page exports and their infrastructure tests
are archived locally. The current report has one calculation and one HTML/CSV
writer. Scientific behavioral tests are retained locally for development.

Game caches use DataBallPy save_game/get_saved_game and a source.json sidecar
with original metadata, loader version and source identity. Revision, mode and
resolved local data directory must match for reuse. Old markers are rebuilt.
Raw source frames and detection flags were previously checked across all 20
Games against the pinned data. In match 2007448, 12 source frames have native
period -999; they remain unchanged and excluded from period-specific metrics.

## Fresh verification — 25 November 2026

A new environment was created with uv using Python 3.11.16 on Windows.
All 46 runtime dependencies were installed from requirements.txt, then the
project was built and installed with --no-deps. The actual commands were:

```powershell
uv venv build/clean_uv_20261125 --python D:/anaconda/envs/.cup_env/python.exe
uv pip install --python build/clean_uv_20261125/Scripts/python.exe -r requirements.txt
uv pip install --python build/clean_uv_20261125/Scripts/python.exe --no-deps .
build/clean_uv_20261125/Scripts/python.exe scripts/reproduce_project.py --workspace build/reproduction_verified_20261125 --data-root opendata/data
```

The interpreter path above is specific to the verification machine; use your
own Python 3.11 path. Standard venv/pip instructions above are an alternative;
they were not the successful installation route in this verification. Initial
venv creation failed at ensurepip on this machine. A sandbox also prevented
loading a matplotlib DLL; the same clean environment imported successfully and
completed the calculation outside that sandbox.

All eight calculation stages completed successfully in about 36 minutes.
No processed tables or tracking caches were copied into the new workspace:
all 20 matches were loaded from local raw files at the pinned revision.
The fresh calculation produced 637 attempts, 12 regains and 12 unknown outcomes.
All 29 compared CSV/Parquet tables matched the previous results, including
both match-report CSVs (32 and 34 rows, 95 fields), with rtol=1e-9 and atol=1e-10.
The primary model cohort remained 144 attempts: MAE 10.475463 m for context and
10.785218 m with collective components. A separate CLI run for match 1899585
also matched the saved 34-row, 95-field report.

Local records are build/reproduction_verified_20261125/reproduction.json,
build/clean_uv_install_20261125.log, build/clean_package_20261125.log and
build/reproduction_comparison_20261125.json. They are not distributed.
The saved notebook was inspected for error outputs but was not re-executed
in this verification. Jupyter must be installed separately to execute it.
The verified environment's package versions are recorded in its environment.txt.
These checks concern the supplied
20-match dataset and do not establish portability to every platform, external
validity, causal effectiveness or tactical roles.
