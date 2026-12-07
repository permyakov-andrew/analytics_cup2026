"""Reproduce the complete research in a new isolated workspace."""
import argparse
from importlib.metadata import distributions
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

# Each stage is a named function rather than a separate script.
STAGES = (
    'build_measurements', 'validate_models', 'report_2007721',
    'report_1899585', 'accept_reports',
    'build_registration_windows', 'build_movement_windows', 'build_figures',
)


def run_stage(name: str) -> None:
    """Execute one research stage in the current workspace.

    Args:
        name: One of STAGES; match-report stages calculate and export both teams.

    Returns:
        None: Writes the selected stage's outputs; calculation failures propagate.
    """
    from analytics_cup import research
    from analytics_cup.report import build_match_report
    if name.startswith('report_'):
        match_id = int(name.removeprefix('report_'))
        build_match_report(match_id, ROOT / f'data/processed/match_reports/{match_id}.html')
    else:
        getattr(research, name)()


def main() -> None:
    """Build all research outputs without copying processed caches.

    Args:
        None.

    Returns:
        None: Writes stage logs and reproduction.json in a new workspace.
        Failed stages terminate with their log path.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, help='New directory for a complete reproduction')
    parser.add_argument('--data-root', type=Path, default=ROOT / 'opendata/data')
    parser.add_argument('--stage', choices=STAGES, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.stage:
        run_stage(args.stage)
        return
    if args.workspace is None:
        parser.error('Provide --workspace')
    workspace, data_root = args.workspace.resolve(), args.data_root.resolve()
    if not (data_root / 'matches.json').is_file():
        parser.error('data-root must contain matches.json and matches/')
    manifest_path = workspace / 'reproduction.json'
    if workspace.exists() or workspace == ROOT or ROOT.is_relative_to(workspace):
        parser.error('Choose a new workspace that does not contain the source project')
    workspace.mkdir(parents=True)
    for directory in ('src', 'scripts', 'notebooks'):
        shutil.copytree(ROOT / directory, workspace / directory,
                        ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
    (workspace / 'docs/figures').mkdir(parents=True)
    (workspace / 'data/processed').mkdir(parents=True)
    manifest = {'pipeline': 'compact-research-1', 'python': sys.version,
                'executable': sys.executable, 'platform': platform.platform(),
                'data_root': str(data_root), 'source': str(ROOT),
                'processed_copied': False, 'steps': []}
    packages = sorted(f"{d.metadata['Name']}=={d.version}" for d in distributions())
    (workspace / 'environment.txt').write_text('\n'.join(packages) + '\n', encoding='utf-8')
    env = os.environ.copy()
    env.update(SKC_DATA_ROOT='local', SKC_LOCAL_DATA_DIR=str(data_root), PYTHONUTF8='1', MPLBACKEND='Agg')
    commands = [
        (stage, ['scripts/reproduce_project.py', '--stage', stage]) for stage in STAGES]
    for name, command in commands:
        print(f'START {name}', flush=True)
        started, log = time.perf_counter(), workspace / f'{name}.log'
        with log.open('w', encoding='utf-8') as output:
            result = subprocess.run([sys.executable, *command], cwd=workspace, env=env,
                                    stdout=output, stderr=subprocess.STDOUT)
        manifest['steps'].append({'name': name, 'returncode': result.returncode,
                                  'seconds': round(time.perf_counter() - started, 3), 'log': log.name})
        manifest['status'] = 'running' if result.returncode == 0 else 'failed'
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding='utf-8')
        print(f'END {name}: {result.returncode}; {manifest["steps"][-1]["seconds"]}s', flush=True)
        if result.returncode:
            raise SystemExit(f'Failed: {name}; see {log}')
    manifest['status'] = 'complete'
    manifest['generated_bytes'] = sum(p.stat().st_size for p in (workspace / 'data/processed').rglob('*') if p.is_file())
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    print(manifest_path, flush=True)


if __name__ == '__main__':
    main()

