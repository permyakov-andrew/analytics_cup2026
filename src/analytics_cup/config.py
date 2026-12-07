"""Project configuration: data source, paths and constants.

Select the data source with the ``SKC_DATA_ROOT`` environment variable:

``local``
    Read from a local clone of ``SkillCorner/opendata`` (the ``opendata/`` directory).
    Development mode. Required in sandboxes without network access.

``remote``
    Read directly from SkillCorner's GitHub repository. Submission mode:
    data are excluded from this repository; processed tracking is cached locally.

Example
-------
>>> import os
>>> os.environ["SKC_DATA_ROOT"] = "remote"
>>> from analytics_cup.config import tracking_url
>>> tracking_url(1874553).startswith("https://media.githubusercontent.com")
True
"""

from __future__ import annotations

from pathlib import Path
import os


# Paths

# Source checkout root, or current working directory for an installed wheel.
_source_directory = Path(__file__).resolve().parent.parent
PROJECT_ROOT: Path = _source_directory.parent if _source_directory.name == 'src' else Path.cwd()
# Local SkillCorner data directory (may not exist).
LOCAL_DATA_DIR: Path = Path(os.environ.get("SKC_LOCAL_DATA_DIR", str(PROJECT_ROOT / "opendata" / "data")))

# Intermediate artifacts (.parquet), excluded from Git.
PROCESSED_DIR: Path = PROJECT_ROOT / "data" / "processed"

# Data source

# Active data source: ``"local"`` or ``"remote"``.
DATA_SOURCE: str = os.environ.get("SKC_DATA_ROOT", "local").strip().lower()

if DATA_SOURCE not in {"local", "remote"}:
    raise ValueError(
        f"SKC_DATA_ROOT must be 'local' or 'remote', got: {DATA_SOURCE!r}. "
        "Set the environment variable to a valid value or unset it to use 'local'."
    )

# Dataset revision pinned for reproducible analysis.
DATA_REVISION: str = os.environ.get(
    "SKC_DATA_REVISION", "02a396ffd09b283c9f092fdedeff11da6d535b66"
).strip()

# Base URL for regular Git files: match metadata, event CSVs and the match index.
_REPO_RAW = f"https://raw.githubusercontent.com/SkillCorner/opendata/{DATA_REVISION}/data"

# Base URL for Git LFS file contents: tracking JSONL files.
_REPO_MEDIA = f"https://media.githubusercontent.com/media/SkillCorner/opendata/{DATA_REVISION}/data"

# Domain constants

# SkillCorner tracking frequency: 10 frames per second.
TRACKING_FPS: int = 10

# ``event_type_id`` for On-Ball Engagement.
OBE_EVENT_TYPE_ID: int = 9

# Data path construction

def _local(match_id: int, filename: str) -> Path:
    """Build a local match file path without checking whether the file exists.

    Args:
        match_id: SkillCorner match identifier.
        filename: Name of the file within the match directory.

    Returns:
        Path to LOCAL_DATA_DIR / "matches" / str(match_id) / filename.
        The file does not need to exist.
    """
    return LOCAL_DATA_DIR / "matches" / str(match_id) / filename


def matches_index_url() -> str:
    """Return the local path or remote URL to the dataset's match index.

    Args:
        None.

    Returns:
        str: Local path or remote URL to ``matches.json``,
            depending on DATA_SOURCE.
    """
    if DATA_SOURCE == "local":
        return str(LOCAL_DATA_DIR / "matches.json")
    return f"{_REPO_RAW}/matches.json"


def meta_url(match_id: int) -> str:
    """Match metadata: lineups, score and attack direction by period.

    Args:
        match_id: SkillCorner match identifier.

    Returns:
        str: Local path or remote URL of the match JSON file.
    """
    if DATA_SOURCE == "local":
        return str(_local(match_id, f"{match_id}_match.json"))
    return f"{_REPO_RAW}/matches/{match_id}/{match_id}_match.json"


def tracking_url(match_id: int) -> str:
    """Return the source per-frame tracking JSONL path or URL (Git LFS).

    Args:
        match_id: SkillCorner match identifier.

    Returns:
        str: Local JSONL path or Git LFS media URL.
    """
    if DATA_SOURCE == "local":
        return str(_local(match_id, f"{match_id}_tracking_extrapolated.jsonl"))
    # Tracking is stored in Git LFS, so use media.githubusercontent.com
    # rather than raw.githubusercontent.com.
    return f"{_REPO_MEDIA}/matches/{match_id}/{match_id}_tracking_extrapolated.jsonl"


def events_url(match_id: int) -> str:
    """Game Intelligence Dynamic Events (CSV).

    Args:
        match_id: SkillCorner match identifier.

    Returns:
        str: Local path or remote URL of the events CSV file.
    """
    if DATA_SOURCE == "local":
        return str(_local(match_id, f"{match_id}_dynamic_events.csv"))
    return f"{_REPO_RAW}/matches/{match_id}/{match_id}_dynamic_events.csv"


def phases_url(match_id: int) -> str:
    """Phases of Play (CSV).

    Args:
        match_id: SkillCorner match identifier.

    Returns:
        str: Local path or remote URL of the phases CSV file.
    """
    if DATA_SOURCE == "local":
        return str(_local(match_id, f"{match_id}_phases_of_play.csv"))
    return f"{_REPO_RAW}/matches/{match_id}/{match_id}_phases_of_play.csv"
