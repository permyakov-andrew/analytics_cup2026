"""Calculate match measurements and write one self-contained HTML report and CSV."""
from html import escape
from io import BytesIO
from pathlib import Path
import base64
import json

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.patches import Circle, Rectangle
import numpy as np
import pandas as pd

from . import config
from .data_loader import load_game, load_events, load_phases
from .episodes import link_counterpress_events, segment_counterpress_attempts
from .features import (team_context, causal_velocity_average,
                       episode_player_context, extract_attempt_features,
                       prepare_motion)
from .outcomes import audit_attempt_outcomes

COMPONENTS=[
 ('cp_second_registered_delay_s','Second CP player','s'),
 ('multi_cp_share_0_2','Overlapping CP labels','share'),
 ('closing_count_mean_0_2','Players approaching the ball','players'),
 ('radial_closing_mean_mps_0_2','Movement towards the ball','m/s'),
 ('heading_coherence_mean_0_2','Heading alignment','0–1'),
 ('support_closing_delay_s','Another defender approaching the ball','s'),
 ('local_contraction_mps_0_2','Local-group contraction','m/s'),
 ('goal_side_corridor_mean_0_2','Goal-side players','players')]

SUPPORT_TEXT={'already_closing_at_control':'Movement is already observed at t0; this is not a new reaction time.',
 'observed_after_control':'First sustained observed approach by another defender towards the current ball position.',
 'not_observed_by_2s':'No sustained approach by another defender observed by 2 s.',
 'unknown_initial_defender':'The nearest defender at t0 is unconfirmed for this proxy.',
 'insufficient_motion_window':'Insufficient movement-window coverage.'}


PROGRESS_STATUS = {'early_event_regain': 'early regain', 'early_stopped': 'stoppage',
    'early_period_end': 'period end', 'early_ambiguous_team_change': 'ambiguous team change',
    'poor_ball_observation': 'insufficient ball observation',
    'unconfirmed_continuation_after_incident': 'window continuity after the incident is unconfirmed'}


STYLE = '''body{font:16px system-ui,sans-serif;max-width:1200px;margin:35px auto;padding:0 20px;color:#193b50;background:#fafcfb}
table{border-collapse:collapse;width:100%;font-size:14px}th,td{text-align:left;padding:9px;border-bottom:1px solid #d9e3dd}
img{width:100%;height:auto}section,details{background:white;border:1px solid #d9e3dd;padding:18px;margin:18px 0;border-radius:8px}
a{color:#16758a}summary{cursor:pointer;font-weight:bold}.note{color:#56696c}'''


def _require_columns(table, columns, name):
    """Validate that a table contains all required columns.

    Args:
        table: DataFrame whose schema is being validated.
        columns: Names of the columns to read, validate or use as model predictors.
        name: Human-readable table name included in validation errors.

    Returns:
        None: Raises ValueError with the table name when required columns are missing."""
    missing = sorted(set(columns) - set(table.columns))
    if missing:
        raise ValueError(f'{name}: missing columns {missing}')


def _validate(game, events, phases):
    """Validate metadata, event intervals and compatible 10 Hz tracking.

    Args:
        game: Native DataBallPy Game with source_metadata for source roster intervals.
        events: Source Dynamic Events DataFrame for the match.
        phases: Phases of Play DataFrame with period and frame boundaries.

    Returns:
        None: Raises ValueError for incompatible schemas, identifiers, timing or detection flags."""
    tracking = game.tracking_data
    source = game.source_metadata
    teams = {int(game.home_team_id), int(game.away_team_id)}
    if len(teams) != 2:
        raise ValueError('metadata: two different teams required')
    if len(game.pitch_dimensions) != 2 or not all(np.isfinite(v) and v > 0 for v in game.pitch_dimensions):
        raise ValueError('metadata: invalid pitch dimensions')
    periods = {p['period'] for p in source['match_periods']}
    if not periods or len(periods) != len(source['match_periods']):
        raise ValueError('metadata: unique match periods required')
    if any(p['end_frame'] <= p['start_frame'] for p in source['match_periods']):
        raise ValueError('metadata: invalid period boundaries')
    _require_columns(tracking, ['frame', 'period_id', 'datetime', 'ball_x',
                               'ball_y', 'ball_is_detected'], 'tracking')
    _require_columns(events, ['event_id', 'event_type_id', 'event_subtype',
        'team_id', 'player_id', 'period', 'frame_start', 'frame_end', 'start_type',
        'end_type', 'associated_player_possession_event_id',
        'pressing_chain_index', 'pressing_chain_end_type'], 'events')
    _require_columns(phases, ['period', 'frame_start', 'frame_end'], 'phases')
    if tracking.empty:
        raise ValueError('tracking: empty input')
    if not np.isfinite(tracking.frame.to_numpy(float)).all():
        raise ValueError('tracking: nonfinite frame')
    if tracking.frame.duplicated().any() or events.event_id.duplicated().any():
        raise ValueError('duplicate tracking frame or event_id')
    for name, table, col in [('events', events, 'period'), ('phases', phases, 'period')]:
        if table[col].isna().any() or not set(table[col]).issubset(periods):
            raise ValueError(f'{name}: unknown period')
        if 'match_id' in table and not table.match_id.dropna().eq(game.source_metadata['id']).all():
            raise ValueError(f'{name}: mixed match identifiers')
    if events.event_id.isna().any():
        raise ValueError('events: null event_id')
    for name, table in [('events', events), ('phases', phases)]:
        values = table[['frame_start', 'frame_end']].to_numpy(float)
        if not np.isfinite(values).all() or (values[:, 1] < values[:, 0]).any():
            raise ValueError(f'{name}: invalid frame intervals')
    valid_period = tracking.period_id.isin(periods)
    if tracking.period_id.isna().any() or (~valid_period & tracking.period_id.ne(-999)).any():
        raise ValueError('tracking: unknown period')
    flags = ['ball_is_detected']
    for player in game.source_metadata['players']:
        if int(player['team_id']) not in teams:
            raise ValueError('metadata: player belongs to unknown team')
        prefix = game.player_id_to_column_id(str(int(player['id'])))
        # Unused substitutes may be absent; participating players must be represented in tracking.
        playing = player.get('playing_time', {}) or {}
        if playing.get('sequences') or playing.get('by_period'):
            _require_columns(tracking, [prefix + '_x', prefix + '_y',
                                       prefix + '_is_detected'], 'tracking')
        if prefix + '_is_detected' in tracking:
            flags.append(prefix + '_is_detected')
    for col in flags:
        if not tracking[col].dropna().isin([True, False]).all():
            raise ValueError(f'tracking: {col} must contain booleans or NA')
    ordered = tracking[valid_period].sort_values(['period_id', 'frame'])
    if not np.isfinite(ordered.frame.to_numpy(float)).all() or ordered.datetime.isna().any():
        raise ValueError('tracking: nonfinite frame or datetime')
    delta_frame = ordered.groupby('period_id').frame.diff()
    delta_time = ordered.groupby('period_id')['datetime'].diff().dt.total_seconds()
    adjacent = delta_frame.eq(1)
    if (delta_time.dropna() <= 0).any():
        raise ValueError('tracking: datetimes must increase within each period')
    if game.frame_rate != config.TRACKING_FPS or not adjacent.any() or not np.allclose(delta_time[adjacent], .1, atol=1e-4):
        raise ValueError('only 10 Hz SkillCorner tracking is supported')


def value(v, unit=''):
    """Format a scalar for the human-readable report.

    Args:
        v: Numeric or nullable value to format.
        unit: Display unit; the share unit is formatted as a percentage.

    Returns:
        str: Localized unknown/boolean text, a percentage, or a number with the requested unit."""
    if v is None or pd.isna(v):
        return 'Unknown'
    if isinstance(v, (bool, np.bool_)):
        return 'yes' if v else 'no'
    if unit == 'share':
        return f'{v:.0%}'
    return f'{v:.2f} {unit}'.strip()


def component_value(component):
    """Format a component while keeping missingness statuses distinct.

    Args:
        component: Component dictionary containing value, unit and availability status.

    Returns:
        str: Formatted observed value or an explanation of its unavailable status."""
    if component['value'] is not None:
        return value(component['value'], component['unit'])
    return {
        'not_registered_in_window': 'Not registered within 2 s',
        'not_observed_by_2s': 'Not observed within 2 s',
        'incomplete_registration_window': 'Incomplete observation window',
        'insufficient_motion_window': 'Insufficient movement data',
        'insufficient_geometry': 'Insufficient positional data',
        'insufficient_fixed_group': 'Insufficient group data',
        'unknown_initial_defender': 'Unknown nearest player',
    }.get(component['status'], 'Insufficient data')


def _outcome(row):
    """Format separate regain and ball-progression descriptions.

    Args:
        row: One attempt or episode record with identifiers, timing and measurement fields.

    Returns:
        tuple[str, str]: Regain description and progression value or unavailability explanation."""
    flag = row.get('event_regain_audited_5s', row.event_regain_5s_from_control) if hasattr(row, 'get') else getattr(row, 'event_regain_audited_5s', row.event_regain_5s_from_control)
    if pd.isna(flag):
        regain = 'Regain within 5 s: unknown'
    elif flag:
        touch = ('one touch' if row.regain_control_frames == 0 else
                 f'first possession {row.regain_control_frames / 10:.1f} s')
        regain = f'Regain within 5 s: yes, {row.event_regain_delay_from_control_seconds:.1f} s; {touch}'
    else:
        regain = 'Regain within 5 s: not registered'
    gain = row.get('ball_forward_gain_report_2_5_m', row.ball_forward_gain_2_5_m) if hasattr(row, 'get') else getattr(row, 'ball_forward_gain_report_2_5_m', row.ball_forward_gain_2_5_m)
    progress_status = row.get('ball_progress_report_status_2_5', row.ball_progress_status_2_5) if hasattr(row, 'get') else getattr(row, 'ball_progress_report_status_2_5', row.ball_progress_status_2_5)
    progress = (f'Ball 2–5 s: {gain:+.2f} m in the opponent attacking direction' if pd.notna(gain) else
                f'Ball 2–5 s: not calculated ({PROGRESS_STATUS.get(progress_status, progress_status)})')
    return regain, progress


def _prepared(row, game, *, seconds=2):
    """Prepare an episode window with quality masks and averaged velocities.

    Args:
        row: Attempt with identifiers, first opponent-control frame and boundaries.
        game: Game with velocities and masks already prepared by prepare_motion.
        seconds: Window length after first opponent control, in seconds.

    Returns:
        pd.DataFrame: Selected tracking rows with smoothed player velocities and
        missing observations retained."""
    tracking = game.tracking_data
    t = tracking[tracking.period_id.eq(row.period) &
        tracking.frame.between(row.t_control_frame - 3, row.t_control_frame + 10*seconds + 1)].copy()
    for prefix in game.get_column_ids():
        valid = t[prefix + '_velocity_detected'].to_numpy(bool)
        velocities = t[[prefix + '_vx', prefix + '_vy']].to_numpy(float)
        velocities[~valid] = np.nan
        smooth = causal_velocity_average(velocities[:, None, :], 3)[:, 0, :]
        t[prefix + '_vx'], t[prefix + '_vy'] = smooth[:, 0], smooth[:, 1]
    return t


def _snapshot(ax, row, t, game, frame, highlighted=()):
    """Draw an oriented tracking snapshot and highlighted players on an axis.

    Args:
        ax: Matplotlib axes on which to draw; modified in place.
        row: One attempt or episode record with identifiers, timing and measurement fields.
        t: Tracking DataFrame for the selected match or attempt window.
        game: Native DataBallPy Game with source_metadata for source roster intervals.
        frame: Tracking frame number.
        highlighted: Player prefixes to highlight in distance-rank order.

    Returns:
        None: Adds pitch, players, ball and timing annotations to ax."""
    length, width = game.pitch_dimensions[0], game.pitch_dimensions[1]
    ax.set(xlim=(-length / 2 - 2, length / 2 + 2), ylim=(-width / 2 - 2, width / 2 + 2))
    ax.set_aspect('equal'); ax.set_facecolor('#f3f6f4')
    ax.add_patch(Rectangle((-length / 2, -width / 2), length, width, fill=False, ec='#a3b3a8'))
    ax.axvline(0, color='#a3b3a8', lw=.7)
    ax.add_patch(Circle((0, 0), 9.15, fill=False, ec='#a3b3a8', lw=.7))
    for x in [-length / 2, length / 2 - 16.5]:
        ax.add_patch(Rectangle((x, -20.16), 16.5, 40.32, fill=False, ec='#a3b3a8', lw=.7))
    ax.set_xticks([]); ax.set_yticks([])
    rows = t[t.frame.eq(frame)]
    if rows.empty:
        ax.set_title(f't={(frame-row.t_control_frame)/10:.1f} s · frame unavailable', fontsize=9)
        return
    s = rows.iloc[0]
    own_side = team_context(game, row.losing_team_id)['side']
    sign = team_context(game, row.gaining_team_id)['attack']
    for prefix in sorted(game.get_column_ids()):
        x, y = s[prefix + '_x'], s[prefix + '_y']
        if not np.isfinite(x + y):
            continue
        own = prefix.startswith(own_side + '_')
        detected = pd.notna(s[prefix + '_is_detected']) and bool(s[prefix + '_is_detected'])
        color = '#287271' if own else '#e76f51'
        ax.scatter(sign*x, sign*y, s=28, c=color, alpha=1 if detected else .2)
        if own and detected and np.hypot(x-s.ball_x, y-s.ball_y) <= 15:
            label = '#'+prefix.split('_')[1]
            ax.text(sign*x + .8, sign*y + .8, label, fontsize=6)
            vx, vy = s[prefix + '_vx'], s[prefix + '_vy']
            if np.isfinite(vx + vy):
                ax.quiver(sign*x, sign*y, sign*vx, sign*vy, angles='xy',
                          scale_units='xy', scale=1, color=color, width=.004)
        if prefix in highlighted:
            rank = list(highlighted).index(prefix)
            ax.scatter(sign*x, sign*y, s=95, facecolor='none', edgecolor='#193b50' if rank==0 else '#a34f00',
                       marker='s' if rank==0 else 'D', linewidth=1.3, zorder=5)
    if np.isfinite(s.ball_x + s.ball_y):
        ball_detected = pd.notna(s.ball_is_detected) and bool(s.ball_is_detected)
        ax.scatter(sign*s.ball_x, sign*s.ball_y, marker='*', s=80,
                   c='black' if ball_detected else '#b0b0b0')
        for radius, style in [(15, '-'), (20, ':')]:
            ax.add_patch(Circle((sign*s.ball_x, sign*s.ball_y), radius, fill=False,
                               ec='#457b9d', ls=style, lw=.8, alpha=.5))
    ax.annotate('Opponent attack', xy=(length*.35, -width*.42),
                xytext=(-length*.10, -width*.42), arrowprops={'arrowstyle': '->'}, fontsize=7)
    ax.set_title(f't={(frame-row.t_control_frame)/10:.1f} s', fontsize=10)


COMPONENT_EXPLANATIONS = {
    'cp_second_registered_delay_s': 'Registration time of the second distinct CP player; 0 s means active at the window start.',
    'multi_cp_share_0_2': 'Fraction of frames with active CP labels for at least two players. Zero is an observed result.',
    'closing_count_mean_0_2': 'Mean number of outfield players within 15 m with velocity towards the ball of at least 1.5 m/s.',
    'radial_closing_mean_mps_0_2': 'Mean player velocity towards the ball within 15 m. Ball velocity is not subtracted.',
    'heading_coherence_mean_0_2': 'Heading alignment: 1 means identical directions; 0 means cancellation. Not a quality score.',
    'support_closing_delay_s': 'First sustained approach by a player other than the nearest at t=0. At 0 s, movement is already observed.',
    'local_contraction_mps_0_2': 'Reduction in mean pairwise spacing of a fixed group per second; negative means expansion.',
    'goal_side_corridor_mean_0_2': 'Mean goal-side outfield count: within 25 m of the ball and 10 m laterally. Not verified defensive cover.',
}



def component_rows(r):
    """Convert attempt features to labelled component records.

    Args:
        r: Attempt record with component values and observation-eligibility statuses.

    Returns:
        list[dict]: Component keys, labels, values or missing values, units, statuses
        and explanatory notes."""
    if hasattr(r,'_asdict'): r=r._asdict()
    elif not hasattr(r,'__getitem__'): r=vars(r)
    rows=[]
    for key,label,unit in COMPONENTS:
        value=r[key];available=pd.notna(value) and np.isfinite(float(value))
        status='observed_conditional';note='Local observations; roster completeness is conditional.'
        if key.startswith(('cp_second','multi_cp')): note='Supplier registration, not movement onset.'
        if key=='support_closing_delay_s': note=SUPPORT_TEXT.get(r['support_observation_status'],'Unknown observation.')
        if not available:
            status='unknown';note='Insufficient observation for estimation.'
            if key=='cp_second_registered_delay_s':
                status='not_registered_in_window';note='No second CP player registered by 2 s; support may occur without a label.'
                if not r.get('early_complete', True):
                    status='incomplete_registration_window';note='The 0–2 s registration window is incomplete; absence of a second player cannot be established.'
            elif key=='support_closing_delay_s':
                status=r['support_observation_status'];note=SUPPORT_TEXT.get(status,'Unknown observation.')
            elif key=='local_contraction_mps_0_2':
                status='insufficient_fixed_group';note='A confirmed fixed group of at least 3 players is required at both endpoints.'
            elif key=='goal_side_corridor_mean_0_2':
                status='insufficient_geometry';note='Insufficient observation of the wider defensive-cover area.'
        elif key=='heading_coherence_mean_0_2': note='Alignment of absolute headings, not a quality scale.'
        rows.append({'key':key,'label':label,'value':float(value) if available else None,'unit':unit,'status':status,'note':note})
    return rows


def component_summary_html(episodes):
    """Descriptive medians with explicit observation and non-event denominators.

    Args:
        episodes: Episode-level DataFrame containing transition anchors and analysis fields.

    Returns:
        str: HTML table with quartiles, availability and distinct absence/unknown counts."""
    records = [component_rows(r) for r in episodes.to_dict('records')]
    body = ['<section><h2>Collective response · first 2 s</h2>'
        '<p>Each attempt has its own measurement. The summary shows the median and '
        'middle 50% (25th–75th percentiles) of attempts with numeric results only. '
        'Each attempt has equal weight.</p><div style="overflow-x:auto"><table><tr>'
        '<th>Measure</th><th>Unit</th><th>Median</th><th>25th–75th percentiles</th>'
        '<th>Measured / all</th><th>No registration / observed movement</th>'
        '<th>Insufficient data / calculation requirements</th></tr>']
    total = len(episodes)
    for i, (key, label, unit) in enumerate(COMPONENTS):
        components = [r[i] for r in records]
        numbers = [c['value'] for c in components if c['value'] is not None]
        absent = sum(c['value'] is None and c['status'] in
                     ('not_registered_in_window', 'not_observed_by_2s') for c in components)
        unknown = total-len(numbers)-absent
        display_unit = '%' if unit == 'share' else unit
        def fmt(v):
            """Format a component summary value using the enclosing component unit.

            Args:
                v: Numeric or nullable value to format.

            Returns:
                str: Percentage-scaled or decimal numeric text for a summary cell."""
            return f'{v*100:.1f}' if unit == 'share' else f'{v:.2f}'
        median = fmt(float(np.median(numbers))) if numbers else 'No values'
        spread = '–'.join(fmt(v) for v in np.quantile(numbers, [.25, .75])) if numbers else 'No values'
        absence = str(absent) if key in ('cp_second_registered_delay_s', 'support_closing_delay_s') else 'Not applicable'
        body.append(f'<tr><td>{escape(label)}<br><small>{escape(COMPONENT_EXPLANATIONS[key])}</small></td>'
            f'<td>{display_unit}</td><td>{median}</td><td>{spread}</td><td>{len(numbers)} / {total}</td>'
            f'<td>{absence}</td><td>{unknown}</td></tr>')
    body.append('</table></div><p class="note">Absence of a second player or movement within 2 s '
        'is not converted to zero delay. Delay medians apply only to observed cases. '
        'Few available measurements limit team-level generalisation; differences do not establish effectiveness.</p></section>')
    return ''.join(body)


def timing_explanation_html():
    """Explain control, release and registration anchors in the report.

    Args:
        None.

    Returns:
        str: HTML section describing the episode's distinct clocks."""
    return ('<section id="timing"><h2>Timing definitions</h2>'
        '<p><b>Ball loss → first opponent control (t=0) → +2 s → +3 s → +5 s.</b> '
        'Loss and control are separated in time: pressure may begin before t=0.</p>'
        '<ul><li><b>SkillCorner rule: 3 s after turnover.</b> This is a counterpress labelling condition, '
        'not a required duration of the entire phase. The supplier turnover clock is distinct from our t=0.</li>'
        '<li><b>0–2 s after control:</b> primary window for early movement and collective components.</li>'
        '<li><b>Through +5 s:</b> event-based regain assessment. When an uninterrupted window is eligible, '
        'ball progression over 2–5 s is measured separately.</li></ul>'
        '<p>The 2 s window is an analytical choice, not a definition of counterpressing. '
        'Later approaches may fall outside it. '
        'CP-label registration is not physical movement onset.</p>'
        '<p>Velocities use the native DataBallPy method without filtering or a speed cap; '
        'movement measures use an average of three consecutive velocity estimates. '
        'The central derivative uses the next frame: the estimate at +2 s may use the position '
        'at +2.1 s. This is a retrospective description of movement.</p></section>')



def analyze_match(game, events, phases):
    """Calculate all primary attempts for both teams using the study definitions.

    Prepare velocities and quality masks once at the start of match processing.
    Individual episode functions then consume the prepared Game.

    Args:
        game: Game with source_metadata and original detection flags.
        events: Source Dynamic Events for one match.
        phases: Phases of Play with period and frame boundaries.

    Returns:
        tuple[pd.DataFrame, pd.DataFrame]: Features and audited outcomes, followed
        by CP-event membership rows used for player explanations."""
    _validate(game, events, phases)
    prepare_motion(game)
    possessions = events[events.event_type_id.eq(8)].sort_values(['period', 'frame_start'])
    ends = {p['period']: p['end_frame'] for p in game.source_metadata['match_periods']}
    linked = link_counterpress_events(events, possessions, phases, ends, game.source_metadata['id'])
    attempts, members = segment_counterpress_attempts(linked)
    if attempts.empty or not attempts.primary_attempt.any():
        return pd.DataFrame(columns=['attempt_id', 'losing_team_id', 'event_regain_audited_5s',
            'outcome_category_5s', *[c[0] for c in COMPONENTS]]), members
    primary = attempts[attempts.primary_attempt].copy()
    records = []
    for row in primary.itertuples(index=False):
        feature, _ = extract_attempt_features(row, game, members,
            coverage_mode='local', velocity_smoothing_steps=3)
        wide, _ = extract_attempt_features(row, game, members,
            coverage_mode='local', velocity_smoothing_steps=3, guard_band_m=10)
        records.append({**row._asdict(), **feature,
                        'buffer10_eligible': wide['feature_window_eligible']})
    measurements = pd.DataFrame(records)
    audited = audit_attempt_outcomes(primary, events)
    measurements = measurements.merge(audited.drop(columns='match_id'),
        on='attempt_id', how='left', validate='one_to_one')
    measurements['ball_forward_gain_report_2_5_m'] = measurements.ball_forward_gain_2_5_m
    measurements['ball_progress_report_status_2_5'] = measurements.ball_progress_status_2_5
    uncertain = measurements.outcome_category_5s.isin(['foul_by_pressing_team',
        'foul_against_pressing_team', 'unknown_stoppage_timing', 'conflicting_evidence'])
    measurements.loc[uncertain, 'ball_forward_gain_report_2_5_m'] = np.nan
    measurements.loc[uncertain, 'ball_progress_report_status_2_5'] = 'unconfirmed_continuation_after_incident'
    return measurements.sort_values(['period','t_control_frame','losing_team_id','attempt_id']).reset_index(drop=True), members


def summarize(episodes):
    """Count attempts and regains while keeping unknown outcomes out of the rate.

    Args:
        episodes: Match or team measurements returned by analyze_match.

    Returns:
        dict: Attempt, known/unknown outcome and regain counts, and nullable regain share."""
    outcome = episodes.event_regain_audited_5s
    known = int(outcome.notna().sum())
    regains = int(outcome.eq(True).sum())
    return {'attempts':len(episodes), 'known':known, 'unknown':len(episodes)-known,
            'regains':regains, 'regain_share':regains/known if known else None}


def write_report(game, episodes, members, output):
    """Write all attempts to one self-contained HTML and a sibling CSV.

    Args:
        game: Game prepared by prepare_motion and used to calculate the inputs.
        episodes: All primary attempts with features and audited outcomes.
        members: CP-event membership table returned by analyze_match.
        output: Output HTML path; its parent directory is created if necessary.

    Returns:
        Path: HTML path. The sibling CSV contains all fields, with event-ID lists
        encoded as JSON. Viewing the HTML requires no raw data or external images."""
    output = Path(output)
    if output.suffix.lower() != '.html':
        raise ValueError('Report output must be an .html file')
    output.parent.mkdir(parents=True, exist_ok=True)
    exported = episodes.copy()
    for column in exported.select_dtypes('object'):
        exported[column] = exported[column].map(lambda v:json.dumps(v,ensure_ascii=False) if isinstance(v,list) else v)
    exported.to_csv(output.with_suffix('.csv'), index=False)
    fixture = f'{game.home_team_name} — {game.away_team_name}'
    body = [f'<h1>{escape(fixture)}</h1><p>Match {int(game.source_metadata["id"])} · '
            f'Score {game.home_score} : {game.away_score}</p>', timing_explanation_html(),
            '<p>Teal marks the team that lost the ball, orange the opponent; the star is the ball. '
            'Faded positions are extrapolated; arrows show velocity. The square and diamond '
            'mark the two nearest defenders at t=0; their selection remains fixed.</p>']
    for side in ('home', 'away'):
        team_id, name = getattr(game,side+'_team_id'), getattr(game,side+'_team_name')
        rows = episodes[episodes.losing_team_id.eq(team_id)]
        summary = summarize(rows)
        body.append(f'<section id="team_{team_id}"><h2>{escape(name)}</h2>'
            f'<p>Attempts: {summary["attempts"]}. Regains: {summary["regains"]}. '
            f'Known outcomes: {summary["known"]}. Unknown: {summary["unknown"]}. '
            f'Regain share among known outcomes: {value(summary["regain_share"], "share")}.</p>'
            + component_summary_html(rows) + '</section>')
        for row in rows.itertuples(index=False):
            prepared = _prepared(row, game)
            context = episode_player_context(row, prepared, game, members)
            highlighted = [p['prefix'] for p in context['nearest_t0']]
            fig = Figure(figsize=(12, 12), facecolor='white'); FigureCanvasAgg(fig)
            for i, offset in enumerate((0,10,20),1):
                _snapshot(fig.add_subplot(3,1,i), row, prepared, game,
                          row.t_control_frame+offset, highlighted)
            stream = BytesIO();fig.savefig(stream,format='png',dpi=100,bbox_inches='tight');fig.clear()
            image = base64.b64encode(stream.getvalue()).decode('ascii')
            regain, progress = _outcome(row)
            body.append(f'<details id="{escape(row.attempt_id,quote=True)}"><summary>'
                f'{escape(row.attempt_id)} · {escape(row.outcome_label_5s)}</summary>'
                f'<p>{escape(regain)}. {escape(progress)}.</p>'
                f'<p>Outcome evidence: {escape(", ".join(row.outcome_evidence_ids))}. '
                'The exact whistle frame is unknown.</p>'
                f'<img alt="Player positions at seconds 0, 1 and 2" src="data:image/png;base64,{image}">')
            body.append('<table><tr><th>Component</th><th>Value</th></tr>')
            for component in component_rows(row):
                body.append(f'<tr><td>{escape(component["label"])}</td>'
                            f'<td>{escape(component_value(component))}</td></tr>')
            body.append('</table><p>Fixed nearest defenders at t=0: '
                + escape(', '.join(p['label'] for p in context['nearest_t0'])) + '.</p>')
            body.append('<table><tr><th>Player</th><th>Second</th><th>Distance to ball, m</th>'
                        '<th>Speed, m/s</th><th>Towards ball, m/s</th></tr>')
            for player in context['nearest_t0']:
                for measurement in player['measurements']:
                    body.append(f'<tr><td>{escape(player["label"])}</td><td>{measurement["seconds"]}</td>'
                        f'<td>{value(measurement["distance_m"])}</td><td>{value(measurement["speed_mps"])}</td>'
                        f'<td>{value(measurement["radial_mps"])}</td></tr>')
            body.append('</table><p>First CP registration: '
                + escape('; '.join(f'{p["label"]}: {p["delay_s"]:.1f} s, event {p["event_id"]}'
                                   for p in context['first_registered_cp'])) + '.</p></details>')
    body.append('<p>Source: SkillCorner, A-League 2024/25. Selection includes all primary '
        'supplier-labelled attempts. Absence of a label does not establish absence of a response. '
        'NA is not zero. Observations do not establish causal effectiveness or tactical roles.</p>')
    output.write_text('<!doctype html><html lang="en"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<title>{escape(fixture)}</title><style>{STYLE}</style><body>'
        + ''.join(body) + '</body></html>', encoding='utf-8')
    return output


def build_match_report(match_id, output):
    """Load one configured match and generate its complete HTML and CSV report.

    Args:
        match_id: SkillCorner match identifier.
        output: Destination HTML path.

    Returns:
        Path: Complete offline HTML for both teams; a sibling CSV holds measurements."""
    game = load_game(match_id)
    episodes, members = analyze_match(game, load_events(match_id), load_phases(match_id))
    return write_report(game, episodes, members, output)
