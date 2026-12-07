"""Measure player movement, collective response and descriptive component profiles."""

from __future__ import annotations

import numpy as np
import pandas as pd


# Tracking preparation


def prepare_motion(game) -> pd.DataFrame:
    """Add native player velocities and derivative-quality flags to tracking.

    Use game.tracking_data.add_velocity. Separate flags reject missing positions,
    unknown periods and derivatives spanning frame or time gaps without changing
    native velocity values.

    Args:
        game: Game with original detection flags. Call once before match analysis
            and repeat after any coordinate changes.

    Returns:
        pd.DataFrame: The same tracking_data with vx, vy, velocity and
        velocity_detected columns."""
    tracking = game.tracking_data
    prefixes = game.get_column_ids()
    if len(tracking) < 2 or not prefixes:
        raise ValueError("Velocity calculation needs players and at least two frames")
    game.tracking_data.add_velocity(
        prefixes, filter_type=None, max_velocity=np.inf, allow_overwrite=True,
    )
    # Check derivative-support positions without recomputing velocities.
    frame = tracking.frame.to_numpy(float)
    period = tracking.period_id.to_numpy()
    adjacent = (np.diff(frame) == 1) & (period[1:] == period[:-1])
    dt = tracking.datetime.diff().dt.total_seconds().to_numpy()[1:]
    adjacent &= np.isclose(dt, 1 / game.frame_rate, rtol=0, atol=1e-6)
    support = np.r_[True, adjacent] & np.r_[adjacent, True] & (period > 0)
    flags = {}
    for prefix in prefixes:
        observed = (tracking[prefix + "_is_detected"].eq(True).fillna(False).to_numpy(bool)
                    if prefix + "_is_detected" in tracking else np.zeros(len(tracking), bool))
        observed &= np.isfinite(tracking[[prefix + "_x", prefix + "_y"]].to_numpy(float)).all(axis=1)
        flags[prefix + "_velocity_detected"] = (
            support & observed & np.r_[observed[0], observed[:-1]]
            & np.r_[observed[1:], observed[-1]]
            & np.isfinite(tracking[[prefix + "_vx", prefix + "_vy"]].to_numpy(float)).all(axis=1)
        )
    tracking[list(flags)] = pd.DataFrame(flags, index=tracking.index)
    return tracking


# Collective-response features


def team_context(game, team_id) -> dict[str, str | int]:
    """Resolve team side and attacking direction in DataBallPy coordinates.

    Args:
        game: Game with home and away team identifiers.
        team_id: Identifier of either match team.

    Returns:
        dict: side is home or away; attack is respectively +1 or -1 in
        STATIC_HOME_AWAY coordinates for every period. Unknown teams raise ValueError."""
    if int(team_id) == int(game.home_team_id):
        return {'side': 'home', 'attack': 1}
    if int(team_id) == int(game.away_team_id):
        return {'side': 'away', 'attack': -1}
    raise ValueError(f"Unknown team ID: {team_id}")


def active_outfield(game, team_id, frame):
    """Get native outfield-player prefixes with coordinates at a given frame.

    Args:
        game: Game with tracking and both player rosters.
        team_id: Match team identifier.
        frame: Unique match frame, resolved to a row index for get_column_ids.

    Returns:
        list[str]: Prefixes such as home_7 with available X coordinates, sorted by
        source player ID. Players without coordinates at this frame are excluded."""
    side = team_context(game, team_id)['side']
    tracking = game.tracking_data
    idx = tracking.index[tracking.frame.eq(frame)].item()
    prefixes = game.get_column_ids(
        team=side, positions=['defender', 'midfielder', 'forward', 'unspecified'],
        min_minutes_played=0, idx=idx,
    )
    return sorted(prefixes, key=lambda prefix: source_player_id(game, prefix))


def source_player_id(game, prefix):
    """Resolve a tracking prefix to its source player ID for event joins.

    Args:
        game: Game with home and away player rosters.
        prefix: Player coordinate prefix, for example home_7.

    Returns:
        int: Original SkillCorner player identifier."""
    side, number = prefix.split('_')
    roster = getattr(game, f'{side}_players')
    return int(roster.loc[roster.shirt_num.eq(int(number)), 'id'].item())


def heading_coherence(vectors):
    """Measure heading alignment using the mean unit velocity vector.

    Args:
        vectors: Velocity array of shape (players, 2), in m/s.

    Returns:
        float: Length of the mean unit vector, from 0 to 1. NaN when fewer than two
        players have finite velocities with speed at least 1 m/s."""
    vectors=np.asarray(vectors,dtype=float)
    speeds=np.linalg.norm(vectors,axis=1)
    valid=np.isfinite(vectors).all(axis=1)&(speeds>=1)
    if valid.sum()<2: return np.nan
    return float(np.linalg.norm((vectors[valid]/speeds[valid,None]).mean(axis=0)))


def pairwise_spacing(points):
    """Compute the mean distance across distinct player pairs.

    Args:
        points: Player positions with shape (players, 2), in metres.

    Returns:
        float: Mean spacing in metres, or NaN for fewer than three points or any nonfinite coordinate."""
    points=np.asarray(points,dtype=float)
    if len(points)<3 or not np.isfinite(points).all(): return np.nan
    d=np.linalg.norm(points[:,None,:]-points[None,:,:],axis=2)
    return float(d[np.triu_indices(len(points),1)].mean())


def sustained_start(frames,qualifies,run_steps=3):
    """Find the start of the first qualifying sequence of consecutive frames.

    Missing frame numbers break a sequence.

    Args:
        frames: Ordered tracking frame numbers.
        qualifies: Boolean condition for each frame.
        run_steps: Required number of consecutive qualifying frames; default 3.

    Returns:
        int or None: First frame of the first sufficiently long sequence, or None."""
    length=0
    for i,(frame,yes) in enumerate(zip(frames,qualifies)):
        length=length+1 if yes and (i==0 or frame==frames[i-1]+1) else (1 if yes else 0)
        if length>=run_steps: return int(frames[i-run_steps+1])
    return None


def _mean(values):
    """Average finite numeric observations.

    Args:
        values: Numeric observations, which may contain missing or nonfinite values.

    Returns:
        float: Mean of finite values, or NaN if none are available."""
    finite=np.asarray(values,dtype=float)
    finite=finite[np.isfinite(finite)]
    return float(finite.mean()) if len(finite) else np.nan


def causal_velocity_average(velocity,steps=1):
    """Trailing average; all steps valid, no fill across gaps or use of future.

    Args:
        velocity: Velocity array with time as its first axis and missing samples represented by
            NaN.
        steps: Positive integer length of the trailing averaging window; defaults to 1.

    Returns:
        np.ndarray: Velocity array with the original shape and NaN for incomplete windows."""
    if steps<1 or int(steps)!=steps: raise ValueError('steps must be a positive integer')
    if steps==1: return velocity.copy()
    flat=velocity.reshape(len(velocity),-1)
    averaged=pd.DataFrame(flat).rolling(int(steps),min_periods=int(steps)).mean().to_numpy()
    return averaged.reshape(velocity.shape)


def local_visibility_masks(xy,ball,position_valid,velocity_valid,ball_valid,*,radius_m=15.,guard_band_m=5.):
    """Check local observation quality for movement, geometry and the anchor.

    Args:
        xy: Player positions, shape (frames, players, 2), in metres.
        ball: Ball positions, shape (frames, 2), in metres.
        position_valid: Valid-position mask, shape (frames, players).
        velocity_valid: Valid-velocity mask, shape (frames, players).
        ball_valid: Valid-ball mask with one value per frame.
        radius_m: Local radius in metres. The default 15 m is a study definition,
            not an established standard.
        guard_band_m: Nonnegative width of the extra coverage-check band, metres.

    Returns:
        tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]: Movement, geometry
        and anchor eligibility masks, followed by potential local-player counts."""
    if guard_band_m<0: raise ValueError('guard_band_m must be nonnegative')
    delta=xy-ball[:,None,:]
    distance=np.linalg.norm(delta,axis=2)
    selector_known=np.isfinite(xy).all(axis=(1,2))&np.isfinite(ball).all(axis=1)
    previous_known=np.r_[False,selector_known[:-1]]
    near=distance<=radius_m+guard_band_m
    potential=near|np.concatenate([np.zeros((1,xy.shape[1]),bool),near[:-1]],axis=0)
    motion=selector_known & previous_known & ball_valid & np.all(~potential|velocity_valid,axis=1)
    corridor=(distance<=25+guard_band_m) & (np.abs(delta[:,:,1])<=10+guard_band_m)
    geometry=selector_known & ball_valid & np.all(~corridor|position_valid,axis=1)
    anchor=selector_known & ball_valid & np.all(~(distance<=20+guard_band_m)|position_valid,axis=1)
    return motion,geometry,anchor,potential.sum(axis=1)


def extract_attempt_features(
    attempt,
    game,
    members,
    *,
    strict=True,
    radius_m=15.0,
    closing_mps=1.5,
    feature_seconds=2,
    velocity_smoothing_steps=1,
    coverage_mode="team",
    guard_band_m=5.0,
) -> tuple[dict, pd.DataFrame]:
    """Calculate features for one CP attempt with the outfield roster fixed at t=0.

    In strict mode, all positions supporting the velocity derivative must be
    detected. Unknown support timing is never replaced with the window boundary.

    Args:
        attempt: Attempt identifiers, first opponent-control frame and boundaries.
        game: Game with velocities and quality flags prepared by prepare_motion.
        members: CP-event membership table linked by attempt_id.
        strict: Require detected derivative-support positions, not just coordinates.
        radius_m: Local radius in metres; 15 m is this study's working definition,
            not an established standard.
        closing_mps: Minimum velocity projection towards the ball, in m/s.
        feature_seconds: Early-window duration in seconds: 1 or 2.
        velocity_smoothing_steps: Positive integer number of velocity estimates
            included in the causal average.
        coverage_mode: team for team-wide coverage, local for local coverage.
        guard_band_m: Nonnegative width of the extra coverage-check band, metres.

    Returns:
        tuple[dict, pd.DataFrame]: (record, profile), anchored at first opponent
        control (t=0). Unavailable measurements remain missing.

        record contains eight early-window measures (default 0–2 s):
            cp_second_registered_delay_s: Delay until the second distinct CP player
                is registered, seconds. Labels starting before t=0 receive zero
                delay. Registration is not physical movement onset.
            multi_cp_share_0_2: Fraction of frames with active CP labels for at least
                two distinct players simultaneously, from 0 to 1.
            closing_count_mean_0_2: Mean number of players within radius_m whose
                velocity projection towards the ball is at least closing_mps,
                averaged over eligible frames.
            radial_closing_mean_mps_0_2: Mean radial player velocity in m/s. Average
                available local-player projections within each eligible frame,
                including negative values, then average across frames. Ball
                velocity is not subtracted.
            heading_coherence_mean_0_2: Mean length of the average unit velocity
                vector for local players, from 0 to 1. Higher values indicate
                similar headings, not necessarily movement towards the ball.
            support_closing_delay_s: Start of the first sustained approach by a
                player other than the nearest at t=0, seconds. Require three
                consecutive qualifying frames within radius_m and radial velocity
                at least closing_mps. Zero means the sequence starts at control;
                it does not establish the physical onset of movement.
            local_contraction_mps_0_2: Reduction in mean pairwise spacing per second,
                m/s, for a fixed group of at least three observed players within
                20 m of the ball at t=0. Compare the same players at both ends;
                positive means contraction.
            goal_side_corridor_mean_0_2: Mean number of players on the own-goal side
                of the ball, within 25 m and no more than 10 m laterally from it,
                using the team's attacking direction.

        Additional record fields:
            attempt_id/match_id, calculation settings, active_outfield_count,
            initial_nearest_defender_id and fixed_local_group_size describe the
            attempt and its fixed roster/anchor.
            early_complete indicates a complete early window. motion_coverage_0_2
            and geometry_coverage_0_2 are eligible-frame fractions relative to the
            expected full window. feature_window_eligible requires a complete
            window and at least 80% eligible movement frames. In team mode, a frame
            requires a valid ball and at least 80% of selected outfield players;
            local mode uses local observation masks.
            cp_second_not_seen_by_2s and support_not_observed_by_2s distinguish an
            unobserved event from unknown status due to insufficient observations.
            support_observation_status distinguishes an unknown initial defender,
            insufficient data, no observed sequence, and sequences starting at
            control or later.
            ball_forward_gain_2_5_m is longitudinal ball displacement from second 2
            to second 5 in the opponent's attacking direction, metres;
            ball_max_forward_2_5_m is the maximum such displacement relative to the
            ball position at second 2. ball_coverage_2_5 is the observed-ball fraction.
            Progress requires at least 80% coverage, valid endpoints and an
            uninterrupted window. ball_progress_status_2_5 is ok, early_<reason>
            or poor_ball_observation.

        profile has one row per available early-window frame before terminal_frame:
            attempt_id, frame, seconds; position_valid_fraction and
            velocity_valid_fraction; ball_valid, geometry_ok and motion_ok flags;
            potential_local_count; frame-level n_closing_local,
            mean_radial_local_mps, heading_coherence, goal_side_corridor_count and
            active_cp_players (number of players with active CP labels).

        With feature_seconds=1, record suffixes _0_2 and _by_2s become _0_1 and
        _by_1s. Ball progression is still measured over seconds 2–5."""
    if feature_seconds not in {1, 2}:
        raise ValueError("feature_seconds must be 1 or 2")
    if coverage_mode not in {"team", "local"}:
        raise ValueError("Unknown coverage_mode")
    if coverage_mode == "local" and not strict:
        raise ValueError("Local visibility requires detected observations")
    if (
        velocity_smoothing_steps < 1
        or int(velocity_smoothing_steps) != velocity_smoothing_steps
    ):
        raise ValueError("velocity_smoothing_steps must be a positive integer")

    # Include leading frames for smoothing and subsequent ball movement.
    tracking = game.tracking_data
    control_frame = int(attempt.t_control_frame)
    period = int(attempt.period)
    feature_end_frame = control_frame + 10 * feature_seconds
    expected_frames = 10 * feature_seconds + 1
    window = tracking[
        tracking.period_id.eq(period)
        & tracking.frame.between(
            control_frame - velocity_smoothing_steps, control_frame + 51
        )
    ].copy()
    prefixes = active_outfield(game, attempt.losing_team_id, control_frame)
    if not prefixes:
        raise ValueError("No active outfield players at t0")
    missing_prefixes = [prefix for prefix in prefixes if prefix + "_x" not in window]
    if missing_prefixes:
        raise ValueError(
            f"Active roster not represented in tracking: {missing_prefixes}"
        )

    frames = window.frame.to_numpy()
    positions = np.stack(
        [window[[prefix + "_x", prefix + "_y"]].to_numpy(float) for prefix in prefixes],
        axis=1,
    )
    velocities = np.stack(
        [
            window[[prefix + "_vx", prefix + "_vy"]].to_numpy(float)
            for prefix in prefixes
        ],
        axis=1,
    )
    ball_positions = window[["ball_x", "ball_y"]].to_numpy(float)
    player_detected = np.stack(
        [
            window[prefix + "_is_detected"].eq(True).fillna(False).to_numpy(bool)
            for prefix in prefixes
        ],
        axis=1,
    )
    ball_detected = window.ball_is_detected.eq(True).fillna(False).to_numpy(bool)

    # Invalid observations remain missing and are excluded from averaging.
    position_valid = np.isfinite(positions).all(axis=2)
    if strict:
        position_valid &= player_detected
    ball_valid = np.isfinite(ball_positions).all(axis=1)
    if strict:
        ball_valid &= ball_detected
    velocity_valid = np.isfinite(velocities).all(axis=2) & position_valid
    if strict:
        velocity_valid &= np.stack(
            [
                window[prefix + "_velocity_detected"].to_numpy(bool)
                for prefix in prefixes
            ],
            axis=1,
        )
    velocities[~velocity_valid] = np.nan
    velocities = causal_velocity_average(velocities, velocity_smoothing_steps)
    velocity_valid &= np.isfinite(velocities).all(axis=2)
    (
        local_motion,
        local_geometry,
        local_anchor,
        local_candidates,
    ) = local_visibility_masks(
        positions,
        ball_positions,
        position_valid,
        velocity_valid,
        ball_valid,
        radius_m=radius_m,
        guard_band_m=guard_band_m,
    )

    # Project velocity towards the current ball position.
    to_ball = ball_positions[:, None, :] - positions
    distances = np.linalg.norm(to_ball, axis=2)
    direction_to_ball = np.divide(
        to_ball,
        distances[:, :, None],
        out=np.full_like(to_ball, np.nan),
        where=distances[:, :, None] > 0,
    )
    radial_speeds = np.sum(velocities * direction_to_ball, axis=2)
    radial_speeds[~velocity_valid | ~ball_valid[:, None]] = np.nan
    early_window = (
        (frames >= control_frame)
        & (frames <= feature_end_frame)
        & (frames < attempt.terminal_frame)
    )
    control_indices = np.flatnonzero(frames == control_frame)
    feature_end_indices = np.flatnonzero(frames == feature_end_frame)
    minimum_valid_players = int(np.ceil(0.8 * len(prefixes)))

    # Fix the nearest player and initial local-group membership at t=0.
    nearest_player_index = None
    initial_group = []
    if len(control_indices) and ball_valid[control_indices[0]]:
        control_index = control_indices[0]
        valid_positions_at_control = position_valid[control_index]
        if coverage_mode == "team":
            anchor_ok = valid_positions_at_control.sum() >= minimum_valid_players
        else:
            anchor_ok = local_anchor[control_index]
        if anchor_ok and valid_positions_at_control.any():
            if coverage_mode == "local":
                candidate_index = int(np.argmin(distances[control_index]))
                if valid_positions_at_control[candidate_index]:
                    nearest_player_index = candidate_index
            else:
                valid_distances = np.where(
                    valid_positions_at_control, distances[control_index], np.nan
                )
                nearest_player_index = int(np.nanargmin(valid_distances))
            initial_group = list(
                np.flatnonzero(
                    valid_positions_at_control & (distances[control_index] <= 20)
                )
            )

    loss_attack_sign = team_context(game, attempt.losing_team_id)["attack"]
    attempt_events = members[members.attempt_id.eq(attempt.attempt_id)]
    profile_rows = []
    for frame_index in np.flatnonzero(early_window):
        geometry_ok = bool(
            ball_valid[frame_index]
            and position_valid[frame_index].sum() >= minimum_valid_players
        )
        motion_ok = bool(
            ball_valid[frame_index]
            and velocity_valid[frame_index].sum() >= minimum_valid_players
        )
        if coverage_mode == "local":
            geometry_ok = bool(local_geometry[frame_index])
            motion_ok = bool(local_motion[frame_index])

        local_players = (
            position_valid[frame_index] & (distances[frame_index] <= radius_m)
        )
        closing_players = (
            local_players
            & np.isfinite(radial_speeds[frame_index])
            & (radial_speeds[frame_index] >= closing_mps)
        )
        valid_local_motion = local_players & velocity_valid[frame_index]
        # Count approaching players only with sufficient coverage.
        closing_count = float(closing_players.sum()) if motion_ok else np.nan
        active_events = attempt_events[
            (attempt_events.frame_start <= frames[frame_index])
            & (attempt_events.effective_end_frame >= frames[frame_index])
        ]
        goal_side_players = (
            position_valid[frame_index]
            & (
                (positions[frame_index, :, 0] - ball_positions[frame_index, 0])
                * loss_attack_sign
                < 0
            )
            & (distances[frame_index] <= 25)
            & (
                np.abs(positions[frame_index, :, 1] - ball_positions[frame_index, 1])
                <= 10
            )
        )
        profile_rows.append(
            {
                "attempt_id": attempt.attempt_id,
                "frame": int(frames[frame_index]),
                "seconds": (frames[frame_index] - control_frame) / 10,
                "position_valid_fraction": position_valid[frame_index].mean(),
                "velocity_valid_fraction": velocity_valid[frame_index].mean(),
                "ball_valid": bool(ball_valid[frame_index]),
                "geometry_ok": geometry_ok,
                "motion_ok": motion_ok,
                "potential_local_count": int(local_candidates[frame_index]),
                "n_closing_local": closing_count,
                "mean_radial_local_mps": (
                    _mean(radial_speeds[frame_index, local_players])
                    if motion_ok else np.nan
                ),
                "heading_coherence": (
                    heading_coherence(velocities[frame_index, valid_local_motion])
                    if motion_ok else np.nan
                ),
                "goal_side_corridor_count": (
                    float(goal_side_players.sum()) if geometry_ok else np.nan
                ),
                "active_cp_players": active_events.player_id.nunique(),
            }
        )
    profile = pd.DataFrame(profile_rows)

    # Support is the first sustained approach sequence by another player.
    support_starts = []
    if nearest_player_index is not None:
        for player_index in range(len(prefixes)):
            if player_index == nearest_player_index:
                continue
            qualifies = (
                early_window
                & ball_valid
                & position_valid[:, player_index]
                & (distances[:, player_index] <= radius_m)
                & (radial_speeds[:, player_index] >= closing_mps)
            )
            start_frame = sustained_start(frames, qualifies)
            if start_frame is not None:
                support_starts.append(start_frame)
    support_frame = min(support_starts) if support_starts else None

    contraction = np.nan
    if (
        len(control_indices)
        and len(feature_end_indices)
        and attempt.terminal_frame > feature_end_frame
        and len(initial_group) >= 3
    ):
        control_index = control_indices[0]
        end_index = feature_end_indices[0]
        if position_valid[end_index, initial_group].all():
            initial_spacing = pairwise_spacing(positions[control_index, initial_group])
            final_spacing = pairwise_spacing(positions[end_index, initial_group])
            contraction = (initial_spacing - final_spacing) / feature_seconds

    # CP event start is registration time, not movement onset.
    # Labels starting before t=0 receive zero delay for this measure.
    early_events = attempt_events[
        (attempt_events.frame_start <= feature_end_frame)
        & (attempt_events.effective_end_frame >= control_frame)
        & (attempt_events.frame_start < attempt.terminal_frame)
    ]
    registration_delays = sorted(
        (max(control_frame, int(player_events.frame_start.min())) - control_frame) / 10
        for _, player_events in early_events.groupby("player_id")
    )
    early_complete = bool(
        attempt.terminal_frame > feature_end_frame and len(profile) == expected_frames
    )
    motion_coverage = (
        float(profile.motion_ok.sum() / expected_frames) if len(profile) else 0
    )
    geometry_coverage = (
        float(profile.geometry_ok.sum() / expected_frames) if len(profile) else 0
    )
    feature_ok = early_complete and motion_coverage >= 0.8
    if nearest_player_index is None:
        support_status = "unknown_initial_defender"
    elif not feature_ok:
        support_status = "insufficient_motion_window"
    elif support_frame is None:
        support_status = "not_observed_by_2s"
    elif support_frame == control_frame:
        support_status = "already_closing_at_control"
    else:
        support_status = "observed_after_control"

    # Preserve field names and order in the study tables.
    record = {
        "attempt_id": attempt.attempt_id,
        "match_id": attempt.match_id,
        "quality_mode": "detected" if strict else "coordinates",
        "feature_window_seconds": feature_seconds,
        "velocity_smoothing_steps": velocity_smoothing_steps,
        "coverage_mode": coverage_mode,
        "guard_band_m": guard_band_m,
        "radius_m": radius_m,
        "closing_threshold_mps": closing_mps,
        "active_outfield_count": len(prefixes),
        "early_complete": early_complete,
        "motion_coverage_0_2": motion_coverage,
        "geometry_coverage_0_2": geometry_coverage,
        "feature_window_eligible": feature_ok,
        "initial_nearest_defender_id": (
            source_player_id(game, prefixes[nearest_player_index])
            if nearest_player_index is not None else None
        ),
        "fixed_local_group_size": len(initial_group),
        "cp_second_registered_delay_s": (
            registration_delays[1] if len(registration_delays) >= 2 else np.nan
        ),
        "cp_second_not_seen_by_2s": (
            len(registration_delays) < 2 if early_complete else pd.NA
        ),
        "multi_cp_share_0_2": (
            float(profile.active_cp_players.ge(2).mean()) if early_complete else np.nan
        ),
        "closing_count_mean_0_2": (
            _mean(profile.n_closing_local) if feature_ok else np.nan
        ),
        "radial_closing_mean_mps_0_2": (
            _mean(profile.mean_radial_local_mps) if feature_ok else np.nan
        ),
        "heading_coherence_mean_0_2": (
            _mean(profile.heading_coherence) if feature_ok else np.nan
        ),
        "support_closing_delay_s": (
            (support_frame - control_frame) / 10
            if support_frame is not None and feature_ok else np.nan
        ),
        "support_observation_status": support_status,
        "support_not_observed_by_2s": (
            support_frame is None
            if feature_ok and nearest_player_index is not None else pd.NA
        ),
        "local_contraction_mps_0_2": contraction if early_complete else np.nan,
        "goal_side_corridor_mean_0_2": (
            _mean(profile.goal_side_corridor_count)
            if early_complete and geometry_coverage >= 0.8 else np.nan
        ),
    }

    # Progress over seconds 2–5 requires no regain or stoppage within the window.
    second_2_indices = np.flatnonzero(frames == control_frame + 20)
    second_5_indices = np.flatnonzero(frames == control_frame + 50)
    progress_window = (frames >= control_frame + 20) & (frames <= control_frame + 50)
    ball_coverage = float(ball_valid[progress_window].sum() / 31)
    progress_status = "ok"
    if attempt.terminal_frame <= control_frame + 50:
        progress_status = "early_" + attempt.terminal_kind
    elif (
        not len(second_2_indices)
        or not len(second_5_indices)
        or not ball_valid[second_2_indices[0]]
        or not ball_valid[second_5_indices[0]]
        or ball_coverage < 0.8
    ):
        progress_status = "poor_ball_observation"

    forward_gain = np.nan
    max_forward_gain = np.nan
    if progress_status == "ok":
        ball_x_at_2s = ball_positions[second_2_indices[0], 0]
        forward_gain = float(
            -loss_attack_sign * (ball_positions[second_5_indices[0], 0] - ball_x_at_2s)
        )
        max_forward_gain = float(
            np.max(
                -loss_attack_sign
                * (ball_positions[progress_window & ball_valid, 0] - ball_x_at_2s)
            )
        )
    record.update(
        ball_progress_status_2_5=progress_status,
        ball_coverage_2_5=ball_coverage,
        ball_forward_gain_2_5_m=forward_gain,
        ball_max_forward_2_5_m=max_forward_gain,
    )
    if feature_seconds == 1:
        record = {
            key.replace("_0_2", "_0_1").replace("_by_2s", "_by_1s"): value
            for key, value in record.items()
        }
        if record["support_observation_status"] == "not_observed_by_2s":
            record["support_observation_status"] = "not_observed_by_1s"
    return record, profile


# Player explanations


def observed(flag):
    """Check a source detection flag that may be missing.

    Args:
        flag: Object detection flag: True, False or missing.

    Returns:
        bool: True only for a nonmissing flag equal to True."""
    return bool(pd.notna(flag) and flag == True)


def player_measurement(frame, prefix):
    """Measure one player's distance, speed and velocity towards the ball.

    Distance requires confirmed player and ball detections and finite coordinates.
    Speed measures also require finite vx and vy; velocity_detected is not checked
    here. Ball velocity is not subtracted. Unavailable measures remain None.

    Args:
        frame: One tracking row with coordinates, velocities and detection flags.
        prefix: Player tracking prefix, for example home_11 or away_22.

    Returns:
        dict: distance_m is distance to the ball in metres; speed_mps is player
        speed in m/s; radial_mps is the velocity projection towards the current
        ball position in m/s (positive towards, negative away). Radial velocity
        is undefined at effectively zero distance. Missing values are None."""
    result = {'distance_m': None, 'radial_mps': None, 'speed_mps': None}
    if not observed(frame.get(prefix+'_is_detected', pd.NA)) or not observed(frame.get('ball_is_detected', pd.NA)):
        return result
    point = np.array([frame.get(prefix+'_x', np.nan), frame.get(prefix+'_y', np.nan)], float)
    ball = np.array([frame.get('ball_x', np.nan), frame.get('ball_y', np.nan)], float)
    if not np.isfinite(np.r_[point, ball]).all():
        return result
    distance = float(np.linalg.norm(ball-point))
    result['distance_m'] = distance
    velocity = np.array([frame.get(prefix+'_vx', np.nan), frame.get(prefix+'_vy', np.nan)], float)
    if np.isfinite(velocity).all():
        result['speed_mps'] = float(np.linalg.norm(velocity))
        if distance > 1e-9:
            result['radial_mps'] = float(velocity @ (ball-point)/distance)
    return result


def initial_nearest(row, prepared, game):
    """Select the two closest outfield players of the team that lost the ball.

    Both players belong to row.losing_team_id; goalkeepers and opponents are
    excluded. Rank distances at t=0, the opponent's first control. Keep the chosen
    players fixed rather than selecting new nearest players in subsequent frames.

    Args:
        row: Attempt with identifiers, first opponent-control frame and boundaries.
        prepared: Episode tracking window with prepared velocities and quality masks.
        game: DataBallPy Game with source_metadata.

    Returns:
        list[str]: Two fixed player prefixes in increasing distance order, or an
        empty list when selection is unavailable."""
    s = prepared[prepared.frame.eq(row.t_control_frame)]
    if len(s) != 1:
        return []
    s = s.iloc[0]
    if not observed(s.get('ball_is_detected', pd.NA)):
        return []
    ball = np.array([s.ball_x, s.ball_y], float)
    prefixes = active_outfield(game, row.losing_team_id, row.t_control_frame)
    points = np.array([[s.get(p+'_x', np.nan), s.get(p+'_y', np.nan)] for p in prefixes])
    if len(points) < 2 or not np.isfinite(points).all() or not np.isfinite(ball).all():
        return []
    order = np.argsort(np.linalg.norm(points-ball, axis=1), kind='stable')
    # Do not replace an undetected nearest player with the next detected candidate.
    return [prefixes[i] for i in order[:2]]


def player_label(game, prefix):
    """Build a player label from shirt number and name in the Game roster.

    Args:
        game: DataBallPy Game with source_metadata and player rosters.
        prefix: Player tracking prefix, for example home_11 or away_22.

    Returns:
        str: Player number and name. Unknown or ambiguous prefixes raise ValueError."""
    side, number = prefix.split('_')
    players = getattr(game, f'{side}_players')
    rows = players[players.shirt_num.eq(int(number))]
    if len(rows) != 1:
        raise ValueError(f'Ambiguous or unknown player prefix: {prefix}')
    return f"#{number} {rows.iloc[0].full_name}"


def episode_player_context(row, prepared, game, members=None):
    """Describe the fixed nearest players and the separate first CP registration.

    Args:
        row: Attempt with identifiers, first opponent-control frame and boundaries.
        prepared: Tracking window with prepared velocities and quality flags.
        game: DataBallPy Game with source_metadata and player rosters.
        members: Optional CP-event membership table.

    Returns:
        dict: A mapping with the following fields:
            nearest_t0: The two closest outfield players of the losing team, fixed
                at first opponent control (t=0), or an empty list if unavailable.
                Each entry contains rank (1 or 2), prefix, label from player_label,
                and measurements at seconds 0, 1 and 2. Each measurement contains
                seconds, distance_m, radial_mps (positive towards the ball) and
                speed_mps. Ball velocity is not subtracted. Unavailable values are
                None; all three are None if there is not exactly one required row.
            first_registered_cp: All attempt CP events tied for earliest frame_start.
                Their players need not match nearest_t0. Entries contain prefix,
                label, event_id as a string and delay_s relative to t=0. Negative
                delays are retained for labels starting before control. Empty when
                members is absent or contains no events for this attempt.
            selection_status: conditional_finite_roster when selection succeeds
                using finite outfield coordinates and a detected ball; otherwise
                unavailable. This does not guarantee later measurement availability.
            interpretation: Fixed distance ranks are not tactical roles;
                CP registration is not physical movement onset."""
    nearest = initial_nearest(row, prepared, game)
    players = []
    for rank, prefix in enumerate(nearest, 1):
        measurements = []
        for seconds in (0, 1, 2):
            frames = prepared[prepared.frame.eq(row.t_control_frame + seconds*10)]
            measurement = (player_measurement(frames.iloc[0], prefix) if len(frames)==1 else
                           {'distance_m':None,'radial_mps':None,'speed_mps':None})
            measurements.append({'seconds':seconds, **measurement})
        players.append({'rank':rank, 'prefix':prefix, 'label':player_label(game,prefix),
                        'measurements':measurements})
    first = []
    if members is not None and len(members):
        cp = members[members.attempt_id.eq(row.attempt_id)].sort_values(['frame_start','obe_id'])
        if len(cp):
            earliest = cp[cp.frame_start.eq(cp.frame_start.min())]
            for c in earliest.itertuples(index=False):
                prefix = game.player_id_to_column_id(str(int(c.player_id)))
                first.append({'prefix':prefix, 'label':player_label(game,prefix),
                              'event_id':str(c.obe_id), 'delay_s':float((c.frame_start-row.t_control_frame)/10)})
    return {'nearest_t0':players, 'first_registered_cp':first,
            'selection_status':'conditional_finite_roster' if nearest else 'unavailable',
            'interpretation':'Fixed distance ranks, not tactical roles; registration is not movement onset.'}


# Frame-level episode profile


def early_shared_approach(profile):
    """0–1s, >=9/11 valid frames; missing frames are not zero closing.

    Args:
        profile: Per-frame episode profile with timing, motion validity and approaching-player
            counts.

    Returns:
        dict: Share with at least two approaching players, valid-frame count and window eligibility."""
    p=profile[profile.seconds.between(0,1)].copy()
    if p.frame.duplicated().any(): raise ValueError('Duplicate profile frame')
    valid=p.motion_ok.eq(True)&np.isfinite(p.n_closing_local)
    n=int(valid.sum())
    ok=len(p)==11 and n>=9
    return {'early_shared_approach_share':float(p.loc[valid,'n_closing_local'].ge(2).mean()) if ok else np.nan,
        'early_shared_valid_frames':n,'early_shared_window_eligible':ok}
