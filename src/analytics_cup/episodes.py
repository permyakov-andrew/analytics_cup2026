"""Find possession transitions and group supplier CP labels into attempts."""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import config
from .data_loader import load_events, load_game, load_phases


# Possession transitions.

# Possession-start types for open-play changes of controlling team.
OPEN_PLAY_TAKEOVER: tuple[str] = ("pass_interception", "recovery")

# Set pieces and other stoppages are not open play.
SET_PIECE_STARTS: tuple[str] = (
    "throw_in_reception", "throw_in_interception",
    "free_kick_reception", "free_kick_interception",
    "corner_reception", "corner_interception",
    "goal_kick_reception", "goal_kick_interception",
)

# Keep output columns even when no events qualify.
_ATTEMPT_COLUMNS = (
    'attempt_id', 'match_id', 'period', 'episode_id', 'losing_team_id', 'gaining_team_id',
    'gaining_player_id', 't_control_frame', 't_release_frame', 'wave_number',
    'seed_timing_compatible', 'primary_attempt', 'registered_start_frame',
    'registered_end_frame', 'registered_duration_seconds', 'start_delay_from_control_seconds',
    'start_delay_from_release_seconds', 'n_cp_events', 'n_cp_players',
    'preexisting_pressure_at_control', 'segmentation_gap_frames', 'seed_window_seconds',
    'tail_seconds', 'terminal_frame', 'terminal_kind', 'event_regain_frame', 'event_regain_id',
    'regain_control_frames', 'event_regain_5s_from_control', 'outcome_5s_from_control',
    'event_regain_5s_from_registered_start', 'outcome_5s_from_registered_start',
    'event_regain_by_registered_end_plus_tail', 'outcome_end_plus_tail',
    'event_regain_delay_from_control_seconds',
    'event_regain_delay_from_registered_end_seconds', 'has_long_individual_possession_gap',
    'max_individual_possession_gap_frames', 'has_unknown_possession_type',
    'provider_chain_ids', 'provider_chain_outcomes', 'provider_chain_outcome_conflict',
)

_ATTEMPT_EVENT_COLUMNS = (
    'attempt_id', 'match_id', 'obe_id', 'player_id', 'frame_start', 'frame_end',
    'effective_end_frame', 'associated_player_possession_event_id',
)


def find_takeovers(possession: pd.DataFrame) -> pd.DataFrame:
    """Find possession-control transitions in open play.

    The anchor t=0 is the new team's first control. Both teams must be known and
    must differ. Continuous-play boundaries are checked downstream.

    Args:
        possession: Player Possession events ordered by period and start frame.

    Returns:
        pd.DataFrame: One row per pass_interception or recovery transition,
        or an empty table with the expected columns."""
    columns = [
        "episode_id", "period", "t0_frame", "gaining_team_id", "gaining_player_id",
        "start_type", "losing_team_id", "prev_event_id", "prev_end_type", "gap_frames",
    ]

    if possession.empty:
        return pd.DataFrame(columns=columns)

    possession = possession.sort_values(["period", "frame_start"]).reset_index(drop=True)
    grouped = possession.groupby("period", sort=False)
    possession = possession.assign(
        prev_team_id=grouped["team_id"].shift(1),
        prev_event_id=grouped["event_id"].shift(1),
        prev_end_type=grouped["end_type"].shift(1),
        prev_frame_end=grouped["frame_end"].shift(1),
    )

    is_takeover = (
        possession["prev_team_id"].notna()
        & possession["team_id"].notna()
        & (possession["team_id"] != possession["prev_team_id"])
        & possession["start_type"].isin(OPEN_PLAY_TAKEOVER)
    )

    takeovers = possession[is_takeover].copy()
    if takeovers.empty:
        return pd.DataFrame(columns=columns)

    takeovers = takeovers.rename(
        columns={
            "event_id": "episode_id",
            "frame_start": "t0_frame",
            "team_id": "gaining_team_id",
            "player_id": "gaining_player_id",
            "prev_team_id": "losing_team_id",
        }
    )
    takeovers["t0_frame"] = takeovers["t0_frame"].astype(int)
    takeovers["gap_frames"] = (takeovers["t0_frame"] - takeovers["prev_frame_end"]).astype(
        "Int64"
    )

    return takeovers[columns].reset_index(drop=True)


def _live_intervals(phases: pd.DataFrame, period: int) -> list[tuple[int, int]]:
    """Merge overlapping or touching phase intervals within one period.

    Args:
        phases: Phases with period, frame_start and frame_end columns.
        period: Period identifier.

    Returns:
        list[tuple[int, int]]: Sorted merged start/end pairs. Gaps remain separate;
        intervals whose end is not after their start are omitted."""
    intervals: list[tuple[int, int]] = []
    rows = phases[phases["period"] == period].sort_values("frame_start")
    for row in rows.itertuples():
        start, end = int(row.frame_start), int(row.frame_end)
        if end <= start:
            continue
        if intervals and start <= intervals[-1][1]:
            intervals[-1] = (intervals[-1][0], max(intervals[-1][1], end))
        else:
            intervals.append((start, end))
    return intervals


# Counterpress attempts

def _contexts(possessions, phases, period_ends):
    """Build turnover episodes and link opponent possessions to them.

    For each transition, identify first opponent control, previous possession end,
    continuous-play boundaries, and an event regain or another termination reason.

    Args:
        possessions: Player Possession events ordered by period and start frame.
        phases: Phases of Play with period and frame boundaries.
        period_ends: Mapping from period identifiers to final source-metadata frames.

    Returns:
        tuple[pd.DataFrame, pd.DataFrame]: Episode descriptions and possession
        membership rows linked by episode_id."""
    ordered=possessions.sort_values(["period","frame_start"]).reset_index(drop=True)
    if ordered.event_id.duplicated().any():
        raise ValueError("Provide one match with unique event_id values")
    takeovers=find_takeovers(ordered)
    positions={value:i for i,value in enumerate(ordered.event_id)}
    intervals={p:_live_intervals(phases,p) for p in ordered.period.unique()}
    contexts=[];membership=[]
    for r in takeovers.itertuples():
        segment=next((s for s in intervals[r.period] if s[0]<=r.t0_frame<s[1]),None)
        release=r.t0_frame-r.gap_frames
        eligible=bool(segment is not None and pd.notna(release) and segment[0]<=release<=r.t0_frame)
        period_end=period_ends.get(r.period)
        if period_end is None:
            raise ValueError("Metadata boundaries are required for every period")
        stop=min(segment[1],period_end) if segment else r.t0_frame
        terminal_kind="period_end" if stop==period_end else "stopped"
        context={"episode_id":r.episode_id,"period":r.period,"t_control_frame":r.t0_frame,
            "t_release_frame":release,"losing_team_id":r.losing_team_id,
            "gaining_team_id":r.gaining_team_id,"gaining_player_id":r.gaining_player_id,
            "anchor_eligible":eligible,"live_end_frame":stop,
            "terminal_frame":stop,"terminal_kind":terminal_kind,
            "regain_frame":np.nan,"regain_event_id":None,"regain_control_frames":np.nan,
            "max_individual_possession_gap_frames":0,"has_unknown_possession_type":False,
            "last_possession_observed_frame":r.t0_frame}
        previous_end=None
        for row in ordered.iloc[positions[r.episode_id]:].itertuples():
            if row.period!=r.period or row.frame_start>=stop:
                break
            if row.start_type in SET_PIECE_STARTS:
                context.update(terminal_frame=int(row.frame_start),terminal_kind="stopped")
                break
            if row.team_id!=r.gaining_team_id:
                if row.team_id==r.losing_team_id and row.start_type in {"recovery","pass_interception"}:
                    context.update(regain_frame=int(row.frame_start),regain_event_id=row.event_id,
                        regain_control_frames=int(row.frame_end-row.frame_start),
                        terminal_frame=int(row.frame_start),terminal_kind="event_regain")
                else:
                    context.update(terminal_frame=int(row.frame_start),terminal_kind="ambiguous_team_change")
                break
            if previous_end is not None:
                context["max_individual_possession_gap_frames"]=max(
                    context["max_individual_possession_gap_frames"],int(row.frame_start-previous_end))
            context["has_unknown_possession_type"] |= row.start_type=="unknown" or row.end_type=="unknown"
            previous_end=int(row.frame_end)
            context["last_possession_observed_frame"]=max(context["last_possession_observed_frame"],previous_end)
            membership.append({"associated_player_possession_event_id":row.event_id,"episode_id":r.episode_id})
        contexts.append(context)
    return pd.DataFrame(contexts),pd.DataFrame(membership,columns=["associated_player_possession_event_id","episode_id"])


def link_counterpress_events(events, possessions, phases, period_ends, match_id):
    """Link every counter_press event to its turnover episode.

    Use the opponent possession ID recorded in the CP event to find the episode.
    Check period, pressing-team identity, overlap with opponent possession and the
    continuous-play anchor. Retain all events, including failed links with their
    link_status. Subsequent regains do not influence linkage.

    Args:
        events: Source Dynamic Events for one match.
        possessions: Player possessions ordered by period and start frame.
        phases: Phases of Play with period and frame boundaries.
        period_ends: Mapping from period identifiers to final frames.
        match_id: SkillCorner match identifier.

    Returns:
        pd.DataFrame: All CP labels with episode context, delays and link_status;
        unconfirmed links are retained."""
    contexts,membership=_contexts(possessions,phases,period_ends)
    cp=events[(events.event_type_id==9)&events.event_subtype.eq("counter_press")].copy()
    if cp.event_id.duplicated().any():
        raise ValueError("OBE event_id must be unique within a match")
    cp=cp.rename(columns={"event_id":"obe_id","team_id":"pressing_team_id","period":"obe_period"})
    linked=cp.merge(membership,on="associated_player_possession_event_id",how="left",validate="many_to_one")
    if contexts.empty:
        for c in ["period","t_control_frame","t_release_frame","terminal_frame",
            "anchor_eligible","losing_team_id"]: linked[c]=np.nan
    else:
        linked=linked.merge(contexts,on="episode_id",how="left",validate="many_to_one")
    linked["match_id"]=match_id
    linked["link_status"]="linked"
    no_link=linked.episode_id.isna()
    linked.loc[no_link,"link_status"]="no_open_play_turnover_link"
    linked.loc[~no_link & ~linked.anchor_eligible.eq(True),"link_status"]="invalid_anchor"
    valid=linked.link_status.eq("linked")
    linked.loc[valid & linked.obe_period.ne(linked.period),"link_status"]="period_mismatch"
    valid=linked.link_status.eq("linked")
    linked.loc[valid & linked.pressing_team_id.ne(linked.losing_team_id),"link_status"]="team_mismatch"
    valid=linked.link_status.eq("linked")
    bad_time=linked.frame_start.isna()|linked.frame_end.isna()|linked.frame_end.lt(linked.frame_start)
    linked.loc[valid & bad_time,"link_status"]="invalid_event_time"
    valid=linked.link_status.eq("linked")
    outside=linked.frame_end.lt(linked.t_control_frame)|linked.frame_start.ge(linked.terminal_frame)
    linked.loc[valid & outside,"link_status"]="outside_control_spell"
    linked["delay_from_control_seconds"]=(linked.frame_start-linked.t_control_frame)/10
    linked["delay_from_release_seconds"]=(linked.frame_start-linked.t_release_frame)/10
    linked["preexisting_at_control"]=linked.frame_start.lt(linked.t_control_frame)&linked.frame_end.ge(linked.t_control_frame)
    linked["effective_end_frame"]=linked[["frame_end","terminal_frame"]].min(axis=1)
    return linked


def _event_outcome(r,deadline):
    """Assess event-based regain evidence through a frame deadline.

    Args:
        r: Transition context with regain, terminal and last possession frames.
        deadline: Last frame included in the assessment.

    Returns:
        tuple: Regain flag True, False or pd.NA and its evidence status. Incomplete
        observation, a period end or an ambiguous team change remains unknown."""
    if pd.notna(r.regain_frame) and r.regain_frame<=deadline:
        return True,"event_regain"
    if r.terminal_kind in {"stopped","period_end"} and r.terminal_frame<=deadline:
        return (False,"stopped") if r.terminal_kind=="stopped" else (pd.NA,"period_end")
    if r.terminal_kind=="ambiguous_team_change" and r.terminal_frame<=deadline:
        return pd.NA,"ambiguous_team_change"
    # Do not declare no regain for a window without possession and continuous-play coverage.
    if r.last_possession_observed_frame>=deadline or (pd.notna(r.regain_frame) and r.regain_frame>deadline):
        return False,"no_event_regain_in_window"
    return pd.NA,"observation_end"


def _group_cp_events(ordered_events, gap_frames):
    """Group ordered CP events from one episode by the gaps between them.

    Args:
        ordered_events: Episode events sorted by start and end frames.
        gap_frames: Maximum within-group gap in frames.

    Returns:
        list[list]: Groups of event rows. The group's end is the greatest
        effective_end_frame; nested intervals do not shorten it."""
    event_groups = []
    current_events = []
    current_end_frame = None

    for event in ordered_events.itertuples(index=False):
        starts_new_group = (
            current_end_frame is not None
            and event.frame_start > current_end_frame + gap_frames
        )
        if starts_new_group:
            event_groups.append(current_events)
            current_events = []
            current_end_frame = None

        current_events.append(event)
        if current_end_frame is None:
            current_end_frame = event.effective_end_frame
        else:
            current_end_frame = max(current_end_frame, event.effective_end_frame)

    if current_events:
        event_groups.append(current_events)
    return event_groups


def segment_counterpress_attempts(
    linked_events,
    *,
    gap_frames=10,
    seed_window_seconds=3.0,
    tail_seconds=2.0,
):
    """Group temporally adjacent linked CP labels after each turnover.

    Overlapping events and gaps no greater than gap_frames form one group.
    The first group with an event overlapping the initial control window becomes
    the primary attempt; other groups are retained. Preliminary outcomes do not
    influence selection. Detailed outcome auditing is performed in outcomes.py.

    Args:
        linked_events: CP events with episode links, boundaries and link_status.
        gap_frames: Maximum within-group gap in frames; default 10.
        seed_window_seconds: Initial window for primary-attempt selection, seconds.
        tail_seconds: Additional observation time after the group ends, seconds.

    Returns:
        tuple[pd.DataFrame, pd.DataFrame]: Attempt groups and member CP events.
        Empty outputs retain the expected columns."""
    if gap_frames < 0 or seed_window_seconds <= 0 or tail_seconds < 0:
        raise ValueError("Invalid segmentation parameters")

    fps = config.TRACKING_FPS
    outcome_window_frames = 5 * fps
    tail_frames = int(round(tail_seconds * fps))
    long_possession_gap_frames = 2 * fps
    attempt_records = []
    member_records = []
    eligible_events = linked_events[linked_events.link_status.eq("linked")]

    for (match_id, episode_id), episode_events in eligible_events.groupby(
        ["match_id", "episode_id"], sort=True
    ):
        ordered_events = episode_events.sort_values(["frame_start", "frame_end", "obe_id"])
        event_groups = _group_cp_events(ordered_events, gap_frames)
        primary_assigned = False

        for group_number, group_events in enumerate(event_groups, start=1):
            first_event = group_events[0]
            group_start_frame = int(min(event.frame_start for event in group_events))
            group_end_frame = int(max(event.effective_end_frame for event in group_events))
            control_frame = int(first_event.t_control_frame)
            seed_end_frame = control_frame + seed_window_seconds * fps
            overlaps_seed_window = any(
                event.frame_start <= seed_end_frame
                and event.effective_end_frame >= control_frame
                for event in group_events
            )
            is_primary_attempt = overlaps_seed_window and not primary_assigned
            if is_primary_attempt:
                primary_assigned = True

            attempt_id = (
                f"{int(match_id)}_{int(first_event.period)}_{episode_id}_w{group_number}"
            )
            regain_from_control, status_from_control = _event_outcome(
                first_event, control_frame + outcome_window_frames
            )
            regain_from_start, status_from_start = _event_outcome(
                first_event, group_start_frame + outcome_window_frames
            )
            regain_after_end, status_after_end = _event_outcome(
                first_event, group_end_frame + tail_frames
            )
            provider_chain_ids = {
                int(event.pressing_chain_index)
                for event in group_events
                if hasattr(event, "pressing_chain_index")
                and pd.notna(event.pressing_chain_index)
            }
            provider_chain_outcomes = {
                event.pressing_chain_end_type
                for event in group_events
                if hasattr(event, "pressing_chain_end_type")
                and pd.notna(event.pressing_chain_end_type)
            }
            has_regain = pd.notna(first_event.regain_frame)

            attempt_records.append({
                "attempt_id": attempt_id,
                "match_id": int(match_id),
                "period": int(first_event.period),
                "episode_id": episode_id,
                "losing_team_id": first_event.losing_team_id,
                "gaining_team_id": first_event.gaining_team_id,
                "gaining_player_id": first_event.gaining_player_id,
                "t_control_frame": control_frame,
                "t_release_frame": first_event.t_release_frame,
                "wave_number": group_number,
                "seed_timing_compatible": overlaps_seed_window,
                "primary_attempt": is_primary_attempt,
                "registered_start_frame": group_start_frame,
                "registered_end_frame": group_end_frame,
                "registered_duration_seconds": (group_end_frame - group_start_frame) / fps,
                "start_delay_from_control_seconds": (group_start_frame - control_frame) / fps,
                "start_delay_from_release_seconds": (
                    group_start_frame - first_event.t_release_frame
                ) / fps,
                "n_cp_events": len(group_events),
                "n_cp_players": len({event.player_id for event in group_events}),
                "preexisting_pressure_at_control": any(
                    event.preexisting_at_control for event in group_events
                ),
                "segmentation_gap_frames": gap_frames,
                "seed_window_seconds": seed_window_seconds,
                "tail_seconds": tail_seconds,
                "terminal_frame": int(first_event.terminal_frame),
                "terminal_kind": first_event.terminal_kind,
                "event_regain_frame": first_event.regain_frame,
                "event_regain_id": first_event.regain_event_id,
                "regain_control_frames": first_event.regain_control_frames,
                "event_regain_5s_from_control": regain_from_control,
                "outcome_5s_from_control": status_from_control,
                "event_regain_5s_from_registered_start": regain_from_start,
                "outcome_5s_from_registered_start": status_from_start,
                "event_regain_by_registered_end_plus_tail": regain_after_end,
                "outcome_end_plus_tail": status_after_end,
                "event_regain_delay_from_control_seconds": (
                    (first_event.regain_frame - control_frame) / fps
                    if has_regain else np.nan
                ),
                "event_regain_delay_from_registered_end_seconds": (
                    (first_event.regain_frame - group_end_frame) / fps
                    if has_regain else np.nan
                ),
                "has_long_individual_possession_gap": (
                    first_event.max_individual_possession_gap_frames > long_possession_gap_frames
                ),
                "max_individual_possession_gap_frames": (
                    first_event.max_individual_possession_gap_frames
                ),
                "has_unknown_possession_type": first_event.has_unknown_possession_type,
                "provider_chain_ids": sorted(provider_chain_ids),
                "provider_chain_outcomes": sorted(provider_chain_outcomes),
                "provider_chain_outcome_conflict": len(provider_chain_outcomes) > 1,
            })
            for event in group_events:
                member_records.append({
                    "attempt_id": attempt_id,
                    "match_id": int(match_id),
                    "obe_id": event.obe_id,
                    "player_id": event.player_id,
                    "frame_start": int(event.frame_start),
                    "frame_end": int(event.frame_end),
                    "effective_end_frame": int(event.effective_end_frame),
                    "associated_player_possession_event_id": (
                        event.associated_player_possession_event_id
                    ),
                })

    attempts = pd.DataFrame(attempt_records, columns=_ATTEMPT_COLUMNS)
    for column in (
        "event_regain_5s_from_control",
        "event_regain_5s_from_registered_start",
        "event_regain_by_registered_end_plus_tail",
    ):
        attempts[column] = pd.array(attempts[column], dtype="boolean")
    attempts["primary_attempt"] = attempts.primary_attempt.astype(bool)
    members = pd.DataFrame(member_records, columns=_ATTEMPT_EVENT_COLUMNS)
    return attempts, members



def build_counterpress_attempts(match_id, *, game=None, **parameters):
    """Load a match and build its linked counterpress attempts.

    Args:
        match_id: SkillCorner match identifier.
        game: Optional preloaded DataBallPy Game; None loads it once for source period boundaries.
        **parameters: Keyword arguments forwarded to segment_counterpress_attempts.

    Returns:
        tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]: Attempts, member events and all linked labels."""
    raw=load_events(match_id)
    possession=raw[raw.event_type_id.eq(8)].sort_values(["period","frame_start"])
    game=load_game(match_id) if game is None else game
    ends={p["period"]:p["end_frame"] for p in game.source_metadata["match_periods"]}
    linked=link_counterpress_events(raw,possession,load_phases(match_id),ends,match_id)
    attempts,members=segment_counterpress_attempts(linked,**parameters)
    return attempts,members,linked
