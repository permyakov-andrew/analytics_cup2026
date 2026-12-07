"""Read SkillCorner metadata, events, phases and observed tracking."""

from __future__ import annotations

from pathlib import Path
from io import StringIO
import shutil
from typing import Any, Iterable
import json
import logging

from kloppy import skillcorner
from databallpy import Game, get_game_from_kloppy, get_saved_game
import pandas as pd
import requests

from . import config

logger = logging.getLogger(__name__)
GAME_LOADER_VERSION = "databallpy-0.8.1-native-1"

# Match indexes.

def available_match_ids() -> list[int]:
    """List local match IDs with both tracking and event files present.

    Check file presence in the local dataset, without validating file contents.

    Args:
        None.

    Returns:
        list[int]: Available match IDs in lexicographic directory-name order.

    Raises:
        RuntimeError: The configured data source is not local.
        FileNotFoundError: The local matches directory does not exist.
        ValueError: A qualifying directory name cannot be converted to an integer.
    """
    if config.DATA_SOURCE != "local":
        raise RuntimeError(
            "available_match_ids() requires a local opendata/ clone "
            f"(SKC_DATA_ROOT={config.DATA_SOURCE!r}). "
            "Use load_match_index() for the index from matches.json."
        )
    matches_dir = config.LOCAL_DATA_DIR / "matches"
    if not matches_dir.is_dir():
        raise FileNotFoundError(
            f"Data directory not found: {matches_dir}. "
            "Clone https://github.com/SkillCorner/opendata into ./opendata"
        )
    ids: list[int] = []
    for d in sorted(matches_dir.iterdir()):
        if not d.is_dir():
            continue
        has_tracking = (d / f"{d.name}_tracking_extrapolated.jsonl").exists()
        has_events = (d / f"{d.name}_dynamic_events.csv").exists()
        if has_tracking and has_events:
            ids.append(int(d.name))
    return ids


def load_match_index() -> pd.DataFrame:
    """Load the dataset's match index from local or remote ``matches.json``.

    Args:
        None.

    Returns:
        pd.DataFrame: Match index loaded from the configured local or remote source.
    """
    return pd.read_json(config.matches_index_url())


# Metadata, events and phases

def load_meta(match_id: int, source=None) -> dict[str, Any]:
    """Load match metadata, including teams, rosters and period information.

    Read from the local file or remote URL selected by the configuration.

    Args:
        match_id: SkillCorner match identifier.
        source: Optional metadata path or URL; None uses the configured source.

    Returns:
        dict: Match metadata including teams, players and period information.
    """
    url = source or config.meta_url(match_id)
    if str(url).startswith("http"):
        response = requests.get(url, timeout=60)
        response.raise_for_status()
        return response.json()
    with open(url, encoding="utf-8") as fh:
        return json.load(fh)


def load_events(
    match_id: int,
    only_obe: bool = False,
    quality_filter: bool = False,
) -> pd.DataFrame:
    """Load Game Intelligence Dynamic Events with optional event filters.

    Args:
        match_id: SkillCorner match identifier.
        only_obe: Keep only On-Ball Engagement events using the configured OBE event type ID.
        quality_filter: When only_obe is True, keep events whose possession start
            and end are both matched to tracking. Missing match flags count as
            False. Otherwise, log a warning and leave the events unfiltered.

    Returns:
        pd.DataFrame: Event rows after the requested filters, with a reset index.
    """
    events = pd.read_csv(config.events_url(match_id), low_memory=False)

    if only_obe:
        events = events[events["event_type_id"] == config.OBE_EVENT_TYPE_ID]

    if quality_filter:
        if only_obe:
            mask = (
                events["is_player_possession_start_matched"].fillna(False)
                & events["is_player_possession_end_matched"].fillna(False)
            )
            events = events[mask]
        else:
            logger.warning(
                "quality_filter applies only to OBE; "
                "it is skipped for the complete event set"
            )

    return events.reset_index(drop=True)


def load_phases(match_id: int) -> pd.DataFrame:
    """Load the match's Phases of Play table.

    Args:
        match_id: SkillCorner match identifier.

    Returns:
        pd.DataFrame: Phase intervals and their source attributes.
    """
    return pd.read_csv(config.phases_url(match_id))


# Tracking

def game_cache_path(match_id: int) -> Path:
    """Locate the directory of a saved native DataBallPy Game.

    Args:
        match_id: SkillCorner match identifier.

    Returns:
        Path: Game cache directory; no files are created.
    """
    return config.PROCESSED_DIR / "games" / str(match_id)


def _build_game(match_id: int, *, meta_source=None, tracking_source=None) -> Game:
    """Load one native Game without changing coordinates, player columns or frames.

    Read source metadata once and pass its contents to kloppy. Retain the source
    roster intervals and period boundaries because the kloppy-to-Game conversion
    does not preserve those fields completely. No velocity or possession is inferred.

    Args:
        match_id: SkillCorner match identifier.
        meta_source: Optional metadata path or URL; None uses the configuration.
        tracking_source: Optional tracking JSONL path or URL; None uses the configuration.

    Returns:
        Game: Native DataBallPy Game with detection flags in tracking_data and
        the original JSON in source_metadata. Library frames, datetime, coordinate
        orientation, floating-point precision and jersey-number columns are retained.
    """
    metadata = load_meta(match_id, source=meta_source)
    if int(metadata["id"]) != int(match_id):
        raise ValueError("Requested match ID does not match metadata")
    dataset = skillcorner.load(
        meta_data=StringIO(json.dumps(metadata)),
        raw_data=tracking_source or config.tracking_url(match_id),
        coordinates="skillcorner", limit=None,
    )
    game = get_game_from_kloppy(tracking_dataset=dataset)
    game.source_metadata = metadata
    # DataBallPy 0.8.1 reads scores only from event_dataset; tracking-only
    # conversion returns -999 even when kloppy metadata contains the score.
    game.home_score = dataset.metadata.score.home
    game.away_score = dataset.metadata.score.away
    _add_detection_flags(game, match_id, source=tracking_source)
    return game


def _add_detection_flags(game: Game, match_id: int, source=None) -> None:
    """Add raw detection flags to native jersey-number columns in place.

    Args:
        game: DataBallPy Game whose tracking_data is updated. Player IDs are
            matched to jersey prefixes using home_players and away_players.
        match_id: SkillCorner match identifier.
        source: Optional raw JSONL path or URL; None uses the configured source.

    Returns:
        None: Adds nullable boolean player and ball detection columns to the Game.
        Unknown flags remain NA; added library frames are not filled or removed.
    """
    tracking = game.tracking_data
    lookup = {int(frame): i for i, frame in enumerate(tracking["frame"])}
    prefix_by_id = {str(int(p.id)): f"{side}_{int(p.shirt_num)}"
                    for side in ("home", "away")
                    for p in getattr(game, f"{side}_players").itertuples()
                    if f"{side}_{int(p.shirt_num)}_x" in tracking}
    prefixes = set(prefix_by_id.values())
    flags = {f"{p}_is_detected": [None] * len(tracking) for p in prefixes}
    flags["ball_is_detected"] = [None] * len(tracking)
    source = source or config.tracking_url(match_id)

    def consume(lines):
        """Read raw JSONL detection flags into the enclosing frame accumulators.

        Args:
            lines: Iterable of raw tracking JSONL lines to consume.

        Returns:
            None: Updates the enclosing ball and player detection collections.
        """
        for line in lines:
            raw = json.loads(line)
            i = lookup.get(raw["frame"])
            if i is None:
                continue
            flags["ball_is_detected"][i] = raw.get("ball_data", {}).get("is_detected")
            for player in raw.get("player_data", []):
                prefix = prefix_by_id.get(str(player.get("player_id")))
                if prefix is not None:
                    flags[f"{prefix}_is_detected"][i] = player.get("is_detected")

    if not str(source).startswith("http"):
        with open(source, encoding="utf-8") as stream:
            consume(stream)
    else:
        with requests.get(source, stream=True, timeout=120) as response:
            response.raise_for_status()
            consume(line for line in response.iter_lines() if line)
    for column, values in flags.items():
        tracking[column] = pd.array(values, dtype="boolean")


def load_game(match_id: int, use_cache: bool = True) -> Game:
    """Load a native DataBallPy Game from raw SkillCorner data or its own cache.

    Args:
        match_id: SkillCorner match identifier.
        use_cache: Read and write a DataBallPy save_game directory when True.
            False always reads raw files and leaves existing caches untouched.
            Caches from another revision, source mode or local root are rebuilt.

    Returns:
        Game: Native tracking_data, player tables, team IDs and pitch dimensions,
        with source_metadata for substitution intervals and original event boundaries.
    """
    cache = game_cache_path(match_id)
    source_key = {"revision": config.DATA_REVISION, "mode": config.DATA_SOURCE,
                  "local_data_dir": str(config.LOCAL_DATA_DIR.resolve())
                  if config.DATA_SOURCE == "local" else None}
    marker = cache / "source.json"
    if use_cache and marker.is_file():
        source = json.loads(marker.read_text(encoding="utf-8"))
        if (source.get("loader_version") == GAME_LOADER_VERSION
                and source.get("source") == source_key):
            game = get_saved_game(cache.name, path=str(cache.parent))
            game.source_metadata = source["metadata"]
            return game
    game = _build_game(match_id)
    if use_cache:
        game.save_game(cache.name, path=str(cache.parent), verbose=False, allow_overwrite=True)
        marker.write_text(json.dumps({"loader_version": GAME_LOADER_VERSION,
                                     "source": source_key, "metadata": game.source_metadata}), encoding="utf-8")
    return game



def clear_cache(match_ids: Iterable[int] | None = None) -> list[Path]:
    """Delete native Game cache directories for selected matches or all matches.

    Args:
        match_ids: Match IDs whose caches should be deleted; None selects all numeric Game cache directories.

    Returns:
        list[Path]: Paths of the deleted Game cache directories.
    """
    root = (config.PROCESSED_DIR / "games").resolve()
    paths = sorted(root.iterdir()) if match_ids is None and root.is_dir() else [
        game_cache_path(int(mid)) for mid in (match_ids or [])]
    deleted = []
    for path in paths:
        if path.is_dir() and path.name.isdigit() and path.resolve().parent == root:
            shutil.rmtree(path)
            deleted.append(path)
    return deleted
