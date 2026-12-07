"""Audit event-based outcomes and their supporting source evidence."""

from __future__ import annotations

import numpy as np
import pandas as pd


# Outcome audit


OUTCOME_LABELS = {
    'event_regain': 'Event-based regain',
    'foul_by_pressing_team': 'Foul by pressing team',
    'foul_against_pressing_team': 'Foul against pressing team',
    'other_stoppage': 'Other stoppage',
    'opponent_continues': 'Opponent attack continues',
    'unknown_stoppage_timing': 'Unknown stoppage timing',
    'unknown': 'Unknown / censored',
    'conflicting_evidence': 'Conflicting evidence',
}


def audit_label_timing(linked, events):
    """Keep registration, physical effort and associated-possession clocks separate.

    Args:
        linked: Counterpress label table with episode links and registration frames.
        events: Source Dynamic Events DataFrame for the match.

    Returns:
        pd.DataFrame: Linked labels augmented with separate timing and window indicators."""
    raw = events[['event_id', 'frame_physical_start',
                  'associated_player_possession_event_id']].rename(columns={
                      'event_id': 'obe_id', 'associated_player_possession_event_id': 'raw_associated_pp_id'})
    if raw.obe_id.duplicated().any():
        raise ValueError('Unique event_id within match required')
    result = linked.drop(columns=['frame_physical_start'], errors='ignore').merge(
        raw, on='obe_id', how='left', validate='one_to_one')
    possessions = events[events.event_type_id.eq(8)].set_index('event_id')
    result['associated_pp_start_frame'] = result.raw_associated_pp_id.map(possessions.frame_start)
    for source, tag in [('frame_start', 'registered'), ('frame_physical_start', 'physical'),
                        ('associated_pp_start_frame', 'associated_pp')]:
        for anchor, name in [('t_control_frame', 'control'), ('t_release_frame', 'release')]:
            delay = (result[source] - result[anchor]) / 10
            result[f'{tag}_delay_from_{name}_s'] = delay
        d = result[f'{tag}_delay_from_control_s']
        result[f'{tag}_timing_band'] = np.select(
            [d.isna(), d.lt(0), d.le(3)], ['unlinked_or_missing', 'before_control', '0_to_3s'], default='after_3s')
    result['registered_crosses_3s'] = (result.frame_start.le(result.t_control_frame + 30)
                                       & result.frame_end.gt(result.t_control_frame + 30))
    result['registered_duration_s'] = (result.frame_end - result.frame_start) / 10
    return result


def audit_attempt_outcome(r, events):
    """First outcome in control+5s; explicit foul time != unknown whistle time.

    game_interruption_after identifies a subsequent interruption, not its exact
    frame. PP.frame_end is the final touch; do not turn a pass into an immediate
    whistle. The existing live boundary is retained as a modelled upper bound.

    Args:
        r: One attempt or episode record with the fields required by this calculation.
        events: Source Dynamic Events DataFrame for the match.

    Returns:
        dict: Outcome category, nullable regain flag, source-event IDs and timing/continuity evidence."""
    t0, deadline = int(r.t_control_frame), int(r.t_control_frame) + 50
    data = events[events.period.eq(r.period)]
    pp = data[data.event_type_id.eq(8)].sort_values(['frame_start', 'frame_end', 'event_id'])
    initial = pp[pp.event_id.eq(r.episode_id)]
    if len(initial) != 1:
        raise ValueError('Exactly one initial possession required')
    preterminal = min(deadline, int(r.terminal_frame))
    # Events after an observed regain or stoppage do not belong to the first outcome.
    spell = pp[pp.frame_start.ge(t0) & pp.frame_start.lt(r.terminal_frame)
               & pp.team_id.eq(r.gaining_team_id)]
    observable = spell[spell.frame_end.between(t0, preterminal)]
    foul_pp = observable[observable.end_type.eq('foul_suffered')]
    foul_obe = data[data.event_type_id.eq(9) & data.end_type.eq('foul_committed')
                    & data.associated_player_possession_event_id.isin(spell.event_id)
                    & data.frame_end.between(t0, preterminal)]
    # Infer the restart team only from an explicitly identified stoppage type.
    interruptions = observable[observable.game_interruption_after.notna()] if 'game_interruption_after' in observable else observable.iloc[:0]
    shots = observable[observable.end_type.eq('shot')]
    foul_ids = sorted(set(foul_pp.event_id.astype(str)) | set(foul_obe.event_id.astype(str)))
    witnesses = []
    for f in foul_pp.itertuples():
        paired = foul_obe[foul_obe.associated_player_possession_event_id.eq(f.event_id)]
        paired_teams = set(paired.team_id.dropna())
        inferred = r.losing_team_id if f.team_id == r.gaining_team_id else r.gaining_team_id
        conflict = bool(paired_teams and paired_teams != {inferred})
        after = getattr(f, 'game_interruption_after', None)
        interrupted = pd.notna(after) and after in ('free_kick_for', 'penalty_for')
        # A foul without a stoppage may indicate advantage: retain the flag without automatically ending the episode.
        if interrupted:
            frame = int(f.frame_end)
            if len(paired):
                frame = min(frame, int(paired.frame_end.min()))
            witnesses.append({'frame': frame, 'category': 'conflicting_evidence' if conflict else
                ('foul_by_pressing_team' if inferred == r.losing_team_id else 'foul_against_pressing_team'),
                'ids': [str(f.event_id)] + paired.event_id.astype(str).tolist(),
                'basis': 'PP foul_suffered + subsequent free kick/penalty' + (' + associated OBE' if len(paired) else ''),
                'restart_team': int(f.team_id), 'interruption': after,
                'foul_pp_frame': int(f.frame_end),
                'foul_obe_frame': int(paired.frame_end.min()) if len(paired) else None})
    if pd.notna(r.event_regain_frame) and r.event_regain_frame <= deadline:
        witnesses.append({'frame': int(r.event_regain_frame), 'category': 'event_regain',
                          'ids': [str(r.event_regain_id)], 'basis': 'first observed open-play possession by pressing team'})
    stop_frame = int(r.terminal_frame)
    if r.terminal_kind == 'stopped' and stop_frame <= deadline:
        witnesses.append({'frame': stop_frame, 'category': 'other_stoppage', 'ids': [],
                          'basis': 'modelled live-play boundary; exact whistle not supplied'})
    category, evidence_ids, basis, frame = 'unknown', [], str(r.outcome_5s_from_control), None
    restart_team, subtype, foul_pp_frame, foul_obe_frame = None, None, None, None
    if witnesses:
        first_frame = min(w['frame'] for w in witnesses)
        first = [w for w in witnesses if w['frame'] == first_frame]
        types = {w['category'] for w in first}
        # A live-play boundary in the same frame agrees with the foul and is not a second outcome.
        if len(types) > 1:
            types.discard('other_stoppage')
        category = next(iter(types)) if len(types) == 1 else 'conflicting_evidence'
        chosen = next((w for w in first if w['category'] == category), first[0])
        evidence_ids = sorted({eid for w in first for eid in w['ids']})
        frame, basis = first_frame, chosen['basis']
        restart_team, subtype = chosen.get('restart_team'), chosen.get('interruption')
        foul_pp_frame, foul_obe_frame = chosen.get('foul_pp_frame'), chosen.get('foul_obe_frame')
    elif r.outcome_5s_from_control == 'no_event_regain_in_window':
        category = 'opponent_continues'
        # Possession reaching the window end directly supports no regain within it.
        cover = spell[spell.frame_end.ge(deadline)]
        if len(cover):
            evidence_ids = [str(cover.iloc[0].event_id)]
            basis = 'opponent possession evidence reaches deadline; event sequence completeness assumed'
        else:
            basis = 'later regain evidence excludes an earlier observed event regain; completeness assumed'
            evidence_ids = [str(r.event_regain_id)] if pd.notna(r.event_regain_id) else []
        frame = deadline
    if len(interruptions) and category not in ('event_regain', 'conflicting_evidence'):
        last = interruptions.sort_values('frame_end').iloc[0]
        subtype = str(last.game_interruption_after)
        if subtype.endswith('_for'):
            restart_team = int(last.team_id)
        elif subtype.endswith('_against'):
            restart_team = int(r.losing_team_id if last.team_id == r.gaining_team_id else r.gaining_team_id)
        if category == 'unknown':
            category = 'unknown_stoppage_timing'
            basis = 'interruption after final touch, but modelled live boundary lies outside 5s; whistle frame unknown'
            evidence_ids = [str(last.event_id)]
    if category == 'other_stoppage':
        if len(interruptions):
            evidence_ids = interruptions.event_id.astype(str).tolist()
        else:
            restart = pp[pp.frame_start.eq(stop_frame) & pp.start_type.isin([
                'throw_in_reception', 'throw_in_interception', 'free_kick_reception',
                'free_kick_interception', 'corner_reception', 'corner_interception',
                'goal_kick_reception', 'goal_kick_interception'])]
            evidence_ids = restart.event_id.astype(str).tolist()
    if category == 'event_regain':
        binary = True
    elif category in ('foul_by_pressing_team', 'foul_against_pressing_team', 'other_stoppage', 'opponent_continues'):
        binary = False
    else:
        binary = pd.NA
    lower = int(interruptions.frame_end.min()) if len(interruptions) else None
    return {'attempt_id': r.attempt_id, 'match_id': int(r.match_id),
        'outcome_category_5s': category, 'outcome_label_5s': OUTCOME_LABELS[category],
        'event_regain_audited_5s': binary, 'outcome_evidence_ids': evidence_ids,
        'outcome_evidence_basis': basis, 'outcome_event_frame': frame,
        'outcome_event_delay_s': (frame - t0) / 10 if frame is not None else None,
        'foul_observed_5s': bool(foul_ids), 'foul_evidence_ids': foul_ids,
        'foul_unpaired_obe_ids': foul_obe.loc[~foul_obe.associated_player_possession_event_id.isin(foul_pp.event_id), 'event_id'].astype(str).tolist(),
        'foul_pp_end_frame': foul_pp_frame, 'foul_obe_end_frame': foul_obe_frame,
        'opponent_shot_observed_5s': len(shots) > 0, 'shot_evidence_ids': shots.event_id.astype(str).tolist(),
        'subsequent_interruption': subtype, 'restart_team_id': restart_team,
        'interruption_lower_bound_frame': lower,
        'modelled_live_boundary_frame': stop_frame if r.terminal_kind == 'stopped' else None,
        'whistle_frame_known': False,
        'legacy_outcome_status': r.outcome_5s_from_control,
        'legacy_event_regain_5s': r.event_regain_5s_from_control}


def audit_attempt_outcomes(attempts, events):
    """Audit a collection of attempts against their source events.

    Args:
        attempts: Attempt-level table with episode identifiers, control frames and termination
            boundaries.
        events: Source Dynamic Events DataFrame for the match.

    Returns:
        pd.DataFrame: One audited outcome record per attempt."""
    if attempts.attempt_id.duplicated().any():
        raise ValueError('Unique attempt_id required')
    if events.event_id.duplicated().any():
        raise ValueError('Pass one match with unique event_id')
    if 'match_id' in events and len(attempts):
        ids = set(events.match_id.dropna()) | set(attempts.match_id)
        if len(ids) != 1:
            raise ValueError('Pass exactly one matching match')
    records = [audit_attempt_outcome(r, events) for r in attempts.itertuples(index=False)]
    result = pd.DataFrame(records)
    if len(result):
        result['event_regain_audited_5s'] = pd.array(result.event_regain_audited_5s, dtype='boolean')
        for key in ['outcome_event_frame', 'restart_team_id', 'foul_pp_end_frame',
                    'foul_obe_end_frame', 'interruption_lower_bound_frame', 'modelled_live_boundary_frame']:
            result[key] = pd.array(result[key], dtype='Int64')
        result['outcome_event_delay_s'] = pd.array(result.outcome_event_delay_s, dtype='Float64')
    return result
