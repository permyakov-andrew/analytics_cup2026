"""Validate the fixed research question and reproduce its analysis stages."""

from __future__ import annotations

import json

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.patches import FancyBboxPatch
import numpy as np
import pandas as pd

from . import config
from .data_loader import available_match_ids, load_events, load_game
from .episodes import build_counterpress_attempts
from .features import (
    active_outfield,
    source_player_id,
    prepare_motion,
    team_context,
    causal_velocity_average,
    early_shared_approach,
    extract_attempt_features,
    local_visibility_masks,
    sustained_start,
)
from .outcomes import audit_attempt_outcomes
from .report import _prepared, _snapshot


# Feature and model validation


COLLECTIVE=['cp_second_registered_delay_s','multi_cp_share_0_2','closing_count_mean_0_2',
    'radial_closing_mean_mps_0_2','heading_coherence_mean_0_2','support_closing_delay_s',
    'local_contraction_mps_0_2','goal_side_corridor_mean_0_2']
BASE=['ball_attack_x_t0','ball_attack_x_t2','ball_abs_y_t0','ball_abs_y_t2','ball_gain_0_2_m',
    'nearest_distance_t0','nearest_distance_t2','nearest_radial_mean_0_2','nearest_speed_mean_0_2',
    'interception_start','release_gap_s','preexisting_pressure_at_control',
    'motion_coverage_0_2']

def attempt_context(r,game,possessions):
    """Build baseline context from positions and velocities in the first two seconds.

    The modelled end of the live phase is not an input feature. Native central
    velocity derivatives may use the position at 2.1 s for the estimate at 2 s.

    Args:
        r: Attempt with identifiers, first opponent-control frame and boundaries.
        game: Game with source_metadata and velocities prepared by prepare_motion.
        possessions: Player possessions ordered by period and start frame.

    Returns:
        dict: Attempt identifiers, baseline spatial and motion features and initial
        possession type."""
    tracking=game.tracking_data
    t0=int(r.t_control_frame)
    t=tracking[tracking.period_id.eq(r.period)&tracking.frame.between(t0-1,t0+21)].copy()
    sign=-team_context(game, r.losing_team_id)['attack']
    a=t[t.frame.eq(t0)];b=t[t.frame.eq(t0+20)]
    values={'attempt_id':r.attempt_id,'match_id':r.match_id,'release_gap_s':(t0-r.t_release_frame)/10}
    for suffix,rows in [('t0',a),('t2',b)]:
        values['ball_attack_x_'+suffix]=sign*rows.iloc[0].ball_x/game.pitch_dimensions[0]+.5 if len(rows) else np.nan
        values['ball_abs_y_'+suffix]=abs(rows.iloc[0].ball_y)/(game.pitch_dimensions[1]/2) if len(rows) else np.nan
    values['ball_gain_0_2_m']=sign*(b.iloc[0].ball_x-a.iloc[0].ball_x) if len(a) and len(b) else np.nan
    prefixes=active_outfield(game,r.losing_team_id,t0)
    nearest=None
    if len(a):
        s=a.iloc[0]
        distances = {}
        for prefix in prefixes:
            distances[prefix] = np.hypot(
                s[prefix + '_x'] - s.ball_x, s[prefix + '_y'] - s.ball_y
            )
        finite={pid:v for pid,v in distances.items() if np.isfinite(v)}
        if finite: nearest=min(finite,key=finite.get)
    values.update(nearest_distance_t0=np.nan,nearest_distance_t2=np.nan,
        nearest_radial_mean_0_2=np.nan,nearest_speed_mean_0_2=np.nan)
    if nearest is not None:
        prefix=nearest
        for suffix,rows in [('t0',a),('t2',b)]:
            if len(rows):
                s=rows.iloc[0]
                values['nearest_distance_'+suffix]=np.hypot(s[prefix+'_x']-s.ball_x,s[prefix+'_y']-s.ball_y)
        xy=t[[prefix+'_x',prefix+'_y']].to_numpy(float)
        vel=t[[prefix+'_vx',prefix+'_vy']].to_numpy(float)
        delta=t[['ball_x','ball_y']].to_numpy(float)-xy
        distance=np.linalg.norm(delta,axis=1)
        projection=np.divide(np.sum(vel*delta,axis=1),distance,out=np.full(len(t),np.nan),where=distance>0)
        valid=t[prefix+'_velocity_detected'].to_numpy(bool)&t.ball_is_detected.eq(True).fillna(False).to_numpy(bool)&t.frame.between(t0,t0+20).to_numpy()
        values['nearest_radial_mean_0_2']=float(np.nanmean(projection[valid])) if np.isfinite(projection[valid]).any() else np.nan
        speed=np.linalg.norm(vel,axis=1)
        values['nearest_speed_mean_0_2']=float(np.nanmean(speed[valid])) if np.isfinite(speed[valid]).any() else np.nan
    possession=possessions[possessions.event_id.eq(r.episode_id)]
    if len(possession)!=1: raise ValueError('Unique initial possession required')
    values['interception_start']=int(possession.iloc[0].start_type=='pass_interception')
    return values

def fit_numeric(x):
    """Training medians, missing flags and training standardization only.

    Args:
        x: Numeric predictor matrix or paired exposure vector, as required by the calculation.

    Returns:
        tuple[np.ndarray, np.ndarray, np.ndarray]: Feature medians, expanded-column means and scales."""
    x=np.asarray(x,float);x=np.where(np.isfinite(x),x,np.nan)
    medians=np.array([np.nanmedian(col) if np.isfinite(col).any() else 0 for col in x.T])
    filled=np.where(np.isfinite(x),x,medians)
    joined=np.c_[filled,~np.isfinite(x)]
    means=joined.mean(axis=0);scales=joined.std(axis=0);scales[scales<1e-12]=1
    return medians,means,scales

def transform_numeric(x,state):
    """Apply fitted imputation, missing indicators and standardization.

    Args:
        x: Numeric predictor matrix or paired exposure vector, as required by the calculation.
        state: Training preprocessing tuple (medians, means, scales) returned by fit_numeric.

    Returns:
        np.ndarray: Standardized matrix with imputed values and missingness indicators."""
    x=np.asarray(x,float);medians,means,scales=state
    finite=np.isfinite(x)
    joined=np.c_[np.where(finite,x,medians),~finite]
    return (joined-means)/scales

def ridge_predict(train_x,train_y,test_x,alpha=10.):
    """Fit ridge regression using training-only preprocessing and predict held-out rows.

    Args:
        train_x: Training predictor matrix with one row per observation.
        train_y: Training response vector aligned with train_x.
        test_x: Held-out predictor matrix to transform and predict.
        alpha: Positive ridge regularization strength; defaults to 10.

    Returns:
        np.ndarray: Predictions for test_x, in the same order as its rows."""
    if alpha<=0: raise ValueError('alpha must be positive')
    state=fit_numeric(train_x)
    x=transform_numeric(train_x,state);z=transform_numeric(test_x,state)
    center=float(np.mean(train_y))
    coef=np.linalg.solve(x.T@x+alpha*np.eye(x.shape[1]),x.T@(np.asarray(train_y)-center))
    return center+z@coef

def leave_one_match_out(data,columns,*,alpha=10.,target='ball_forward_gain_2_5_m'):
    """Every test match excluded from fitting AND preprocessing; no team-id inputs.

    Args:
        data: Attempt-level DataFrame containing the context, measurements and identifiers used
            by this analysis.
        columns: Names of the columns to read, validate or use as model predictors.
        alpha: Positive ridge regularization strength; defaults to 10.
        target: Name of the observed outcome column to predict.

    Returns:
        pd.DataFrame: Observed values, ridge and constant predictions, and training-set provenance."""
    if data.attempt_id.duplicated().any(): raise ValueError('Duplicate attempt_id')
    if data.match_id.nunique()<2: raise ValueError('At least two matches required')
    if not np.isfinite(data[target]).all(): raise ValueError('Target must be observed')
    rows=[]
    for match,g in data.groupby('match_id',sort=True):
        train=data[data.match_id.ne(match)]
        predicted=ridge_predict(train[columns].to_numpy(float),train[target].to_numpy(float),g[columns].to_numpy(float),alpha)
        constant=float(train[target].median())
        for r,pred in zip(g.itertuples(),predicted):
            rows.append({'attempt_id':r.attempt_id,'match_id':match,'observed':getattr(r,target),
                'predicted':float(pred),'constant_predicted':constant,'train_count':len(train),
                'train_matches':','.join(str(v) for v in sorted(train.match_id.unique()))})
    return pd.DataFrame(rows)

def compare_errors(predictions,baseline='context',extended='collective',seed=20261014,repeats=5000):
    """Bootstrap held-out paired errors by match; models NOT re-fit in this CI.

    Args:
        predictions: Held-out prediction table containing model names, observations and
            predictions.
        baseline: Name of the reference model in the prediction table.
        extended: Name of the model to compare with the reference model.
        seed: Random seed used to make bootstrap resampling reproducible.
        repeats: Number of bootstrap resamples; defaults to 5000.

    Returns:
        tuple[pd.DataFrame, dict]: Per-match errors and aggregate MAE differences with conditional bootstrap bounds."""
    base=predictions[predictions.model.eq(baseline)]
    more=predictions[predictions.model.eq(extended)]
    pair=base[['attempt_id','match_id','observed','predicted']].merge(more[['attempt_id','predicted']],
        on='attempt_id',suffixes=('_base','_more'),validate='one_to_one')
    pair['base_error']=abs(pair.observed-pair.predicted_base)
    pair['more_error']=abs(pair.observed-pair.predicted_more)
    pair['delta']=pair.more_error-pair.base_error
    grouped=pair.groupby('match_id').agg(n=('delta','size'),delta_sum=('delta','sum'),
        base_mae=('base_error','mean'),more_mae=('more_error','mean'))
    rng=np.random.default_rng(seed);picks=rng.integers(0,len(grouped),size=(repeats,len(grouped)))
    deltas=grouped.delta_sum.to_numpy()[picks].sum(axis=1)/grouped.n.to_numpy()[picks].sum(axis=1)
    return grouped,{'n':len(pair),'matches':len(grouped),'mae_base':float(pair.base_error.mean()),
        'mae_extended':float(pair.more_error.mean()),'delta_extended_minus_base':float(pair.delta.mean()),
        'bootstrap_low':float(np.quantile(deltas,.025)),'bootstrap_high':float(np.quantile(deltas,.975)),
        'matches_improved':int((grouped.more_mae<grouped.base_mae).sum()),
        'interval_scope':'paired held-out error resampling by match, conditional on fitted models'}


# Shared-approach hypothesis


EXPOSURE='early_shared_approach_share'
TARGET='ball_forward_gain_2_5_m'


def residual_slope(x,y):
    """Estimate the centered slope between paired numeric residuals.

    Args:
        x: Numeric predictor matrix or paired exposure vector, as required by the calculation.
        y: Numeric response vector paired with x.

    Returns:
        float: Covariance-to-variance slope, or NaN for near-zero exposure variance."""
    x=np.asarray(x,float);y=np.asarray(y,float)
    a=x-x.mean();b=y-y.mean();den=a@a
    return float(a@b/den) if den>1e-12 else np.nan

def association_interval(frame,seed=20261014,repeats=5000):
    """Cluster resampling of fixed OOF residuals, NOT a causal/training interval.

    Args:
        frame: DataFrame with match_id, x_residual and y_residual columns.
        seed: Random seed used to make bootstrap resampling reproducible.
        repeats: Number of bootstrap resamples; defaults to 5000.

    Returns:
        dict: Slope, conditional bootstrap bounds, valid-draw count and interval scope."""
    d=frame.assign(xx=frame.x_residual**2,xy=frame.x_residual*frame.y_residual)
    g=d.groupby('match_id').agg(n=('x_residual','size'),sx=('x_residual','sum'),sy=('y_residual','sum'),
        sxx=('xx','sum'),sxy=('xy','sum'))
    rng=np.random.default_rng(seed);pick=rng.integers(0,len(g),(repeats,len(g)))
    sums={c:g[c].to_numpy()[pick].sum(axis=1) for c in g}
    den=sums['sxx']-sums['sx']**2/sums['n']
    num=sums['sxy']-sums['sx']*sums['sy']/sums['n']
    slopes=np.divide(num,den,out=np.full(repeats,np.nan),where=den>1e-12)
    valid=slopes[np.isfinite(slopes)]
    slope=residual_slope(frame.x_residual,frame.y_residual)
    return {'slope_m_per_full_share':float(slope) if np.isfinite(slope) else None,
        'bootstrap_low':float(np.quantile(valid,.025)) if len(valid) else None,
        'bootstrap_high':float(np.quantile(valid,.975)) if len(valid) else None,
        'valid_bootstrap_draws':len(valid),'interval_scope':'fixed cross-fitted residuals, resampling matches'}

def run_hypothesis(data):
    """Evaluate the fixed exploratory exposure with match-wise cross-fitting.

    Args:
        data: Attempt-level DataFrame containing the context, measurements and identifiers used
            by this analysis.

    Returns:
        tuple[dict, pd.DataFrame, pd.DataFrame]: Summary, out-of-fold residuals and held-out model predictions."""
    if not np.isfinite(data[[EXPOSURE,TARGET]]).all().all(): raise ValueError('Observed exposure and outcome required')
    if data.match_id.nunique()<2: raise ValueError('At least two matches required')
    residuals=[]
    for match,g in data.groupby('match_id'):
        train=data[data.match_id.ne(match)]
        x=train[BASE].to_numpy(float);z=g[BASE].to_numpy(float)
        yh=ridge_predict(x,train[TARGET],z,alpha=10)
        xh=ridge_predict(x,train[EXPOSURE],z,alpha=10)
        for r,y_pred,x_pred in zip(g.itertuples(),yh,xh):
            residuals.append({'attempt_id':r.attempt_id,'match_id':match,
                'x_residual':getattr(r,EXPOSURE)-x_pred,'y_residual':getattr(r,TARGET)-y_pred})
    residuals=pd.DataFrame(residuals)
    predictions=[]
    for name,cols in [('context',BASE),('early_shared',BASE+[EXPOSURE])]:
        p=leave_one_match_out(data,cols,alpha=10);p['model']=name;predictions.append(p)
    predictions=pd.concat(predictions,ignore_index=True)
    _,comparison=compare_errors(predictions,extended='early_shared')
    unadjusted=residual_slope(data[EXPOSURE],data[TARGET])
    summary={'n':len(data),'matches':int(data.match_id.nunique()),
        'exposure_mean':float(data[EXPOSURE].mean()),'exposure_std':float(data[EXPOSURE].std()),
        'unadjusted_slope_m':float(unadjusted) if np.isfinite(unadjusted) else None,
        'association':association_interval(residuals),'prediction':comparison,
        'scope':'exploratory, previously inspected data; continuation cohort; no causal interpretation'}
    return summary,residuals,predictions


ROOT = config.PROJECT_ROOT


# Build attempts and research tables




def tracking_quality(attempts,tracking,game):
    """Assess tracking coverage at each attempt anchor.

    Args:
        attempts: Attempt-level table with episode identifiers, control frames and termination
            boundaries.
        tracking: Wide-format tracking DataFrame with frame/period identifiers, ball/player
            coordinates and detection flags.
        game: Native DataBallPy Game with source_metadata for source roster intervals.

    Returns:
        pd.DataFrame: Attempt identifiers with spatial-anchor and tracking-quality diagnostics."""
    result=[]
    for r in attempts.itertuples():
        window=tracking[(tracking.period_id==r.period)&tracking.frame.between(r.t_control_frame,r.t_control_frame+50)]
        snap=tracking[(tracking.period_id==r.period)&tracking.frame.eq(r.t_control_frame)]
        prefix=game.player_id_to_column_id(str(int(r.gaining_player_id)))
        distance=np.nan;owner=None;ball=None
        if len(snap) and prefix+'_x' in snap:
            row=snap.iloc[0]
            distance=np.hypot(row[prefix+'_x']-row.ball_x,row[prefix+'_y']-row.ball_y)
            owner=None if pd.isna(row[prefix+'_is_detected']) else bool(row[prefix+'_is_detected'])
            ball=None if pd.isna(row.ball_is_detected) else bool(row.ball_is_detected)
        result.append({'attempt_id':r.attempt_id,'tracking_coverage_0_5':window.frame.nunique()/51,
            'owner_ball_distance_t0':distance,'owner_detected_t0':owner,'ball_detected_t0':ball,
            'strict_spatial_anchor':bool(owner is True and ball is True and np.isfinite(distance) and distance<=3)})
    return pd.DataFrame(result)



def model_runs(data,variants,cohort_name):
    """Evaluate baseline and feature variants with leave-one-match-out prediction.

    Args:
        data: Attempt-level DataFrame containing the context, measurements and identifiers used
            by this analysis.
        variants: DataFrame of per-attempt feature variants with a variant name column.
        cohort_name: Label attached to predictions for the current analysis cohort.

    Returns:
        pd.DataFrame: Held-out predictions annotated with model variant and cohort name."""
    rows=[]
    for name,columns,table in [('context',BASE,data),('collective',BASE+COLLECTIVE,data),
        ('core_tracking',BASE+[c for c in COLLECTIVE if c.startswith(('closing_count','radial_closing','local_contraction','goal_side'))],data)]:
        alphas=[1,10,100] if name in {'context','collective'} else [10]
        for alpha in alphas:
            p=leave_one_match_out(table,columns,alpha=alpha)
            p['model']=name;p['alpha']=alpha;p['cohort']=cohort_name;rows.append(p)
    if cohort_name=='primary':
        for name in ['window_1s','smooth_3steps','coordinates']:
            v=variants[variants.variant.eq(name)].set_index('attempt_id')
            table=data.copy()
            for c in COLLECTIVE: table[c]=table.attempt_id.map(v[c])
            p=leave_one_match_out(table,BASE+COLLECTIVE,alpha=10)
            p['model']=name;p['alpha']=10;p['cohort']=cohort_name;rows.append(p)
    return pd.concat(rows,ignore_index=True)


def build_measurements():
    """Build attempts, features, context and outcome evidence from raw matches.

    Args:
        None.

    Returns:
        None: Writes research tables beneath config.PROCESSED_DIR. Models are
        fitted separately, after final outcome exclusions have been applied."""
    folders = {
        name: config.PROCESSED_DIR / name for name in (
            'attempts', 'measurements',
            'local', 'hypothesis', 'outcomes',
        )
    }
    for folder in folders.values():
        folder.mkdir(parents=True, exist_ok=True)
    attempts, memberships, features, variants = [], [], [], []
    locals_, profiles, wider, early5, early10 = [], [], [], [], []
    audits, evidence = [], []
    for match_id in available_match_ids():
        game = load_game(match_id)
        prepare_motion(game)
        waves, members, _ = build_counterpress_attempts(match_id, game=game)
        primary = waves[waves.primary_attempt].copy()
        tracking = game.tracking_data
        events = load_events(match_id)
        quality = tracking_quality(primary, tracking, game)
        primary = primary.merge(quality, on='attempt_id', validate='one_to_one')
        base = []
        for row in primary.itertuples(index=False):
            record, _ = extract_attempt_features(row, game, members)
            base.append(record)
        data = pd.DataFrame(base).merge(primary, on=['attempt_id', 'match_id'], validate='one_to_one')
        possessions = events[events.event_type_id.eq(8)]
        context = pd.DataFrame([
            attempt_context(row, game, possessions)
            for row in data.itertuples(index=False)
        ])
        data = data.merge(context, on=['attempt_id', 'match_id'], validate='one_to_one')
        local_rows, wide_rows, local_profiles = [], [], []
        for row in data.itertuples(index=False):
            for name, parameters in (
                ('window_1s', {'feature_seconds': 1}),
                ('smooth_3steps', {'velocity_smoothing_steps': 3}),
                ('coordinates', {'strict': False}),
            ):
                record, _ = extract_attempt_features(row, game, members, **parameters)
                record = {
                    key.replace('_0_1', '_0_2').replace('_by_1s', '_by_2s'): value
                    for key, value in record.items()
                }
                variants.append(dict(record, variant=name))
            local, profile = extract_attempt_features(
                row, game, members, coverage_mode='local', velocity_smoothing_steps=3,
            )
            wide, wide_profile = extract_attempt_features(
                row, game, members, coverage_mode='local',
                velocity_smoothing_steps=3, guard_band_m=10,
            )
            local_rows.append(local)
            wide_rows.append(wide)
            local_profiles.append(profile)
            early5.append(dict(attempt_id=row.attempt_id, **early_shared_approach(profile)))
            if wide['feature_window_eligible']:
                early10.append(dict(attempt_id=row.attempt_id, **early_shared_approach(wide_profile)))
        local = pd.DataFrame(local_rows)
        inherit = [c for c in data if c not in local or c in {'attempt_id', 'match_id'}]
        local = local.merge(data[inherit], on=['attempt_id', 'match_id'], validate='one_to_one')
        outcome = audit_attempt_outcomes(primary, events)
        for row in outcome.itertuples(index=False):
            ids = set(row.outcome_evidence_ids + row.foul_evidence_ids + row.shot_evidence_ids)
            evidence.append(events[events.event_id.isin(ids)].assign(attempt_id=row.attempt_id))
        attempts.append(primary)
        memberships.append(members)
        features.append(data)
        locals_.append(local)
        profiles.extend(local_profiles)
        wider.extend(wide_rows)
        audits.append(outcome)
        print(f'{match_id}: {len(primary)} attempts; features and outcomes built', flush=True)
    data = pd.concat(features, ignore_index=True)
    primary = pd.concat(attempts, ignore_index=True)
    local = pd.concat(locals_, ignore_index=True)
    wide = pd.DataFrame(wider).set_index('attempt_id')
    outcomes = pd.concat(audits, ignore_index=True)
    primary.to_parquet(folders['attempts'] / 'attempts.parquet', index=False)
    pd.concat(memberships, ignore_index=True).to_parquet(
        folders['attempts'] / 'attempt_events.parquet', index=False,
    )
    data.to_parquet(folders['measurements'] / 'context_features.parquet', index=False)
    pd.DataFrame(variants).to_parquet(folders['measurements'] / 'robustness_variants.parquet', index=False)
    local.to_parquet(folders['local'] / 'local_features.parquet', index=False)
    pd.concat(profiles, ignore_index=True).to_parquet(folders['local'] / 'local_profiles.parquet', index=False)
    wide.reset_index().to_parquet(folders['local'] / 'buffer10_features.parquet', index=False)
    primary.to_parquet(folders['outcomes'] / 'primary_attempts.parquet', index=False)
    outcomes.to_parquet(folders['outcomes'] / 'outcomes.parquet', index=False)
    pd.concat(evidence, ignore_index=True).to_parquet(folders['outcomes'] / 'outcome_evidence.parquet', index=False)
    flags = local[[
        'attempt_id', 'feature_window_eligible', 'strict_spatial_anchor',
        'ball_progress_status_2_5', 'ball_forward_gain_2_5_m',
    ]]
    for name, early in (('buffer10_primary', early10), ('buffer5_sensitivity', early5)):
        cohort = flags.merge(pd.DataFrame(early), on='attempt_id', how='left', validate='one_to_one')
        cohort['buffer10_eligible'] = cohort.attempt_id.map(wide.feature_window_eligible)
        selected = (
            cohort.feature_window_eligible & cohort.strict_spatial_anchor
            & cohort.ball_progress_status_2_5.eq('ok') & cohort.early_shared_window_eligible.eq(True)
        )
        if name == 'buffer10_primary':
            selected &= cohort.buffer10_eligible
        cohort = cohort[selected].merge(data[['attempt_id', 'match_id'] + BASE], on='attempt_id', validate='one_to_one')
        cohort.to_parquet(folders['hypothesis'] / f'{name}_cohort.parquet', index=False)
    manifest = {
        'data_revision': config.DATA_REVISION, 'matches': int(primary.match_id.nunique()),
        'velocity_method': 'databallpy-0.8.1-whole-game-add_velocity-unfiltered-uncapped',
        'tracking_format': 'native Game / jersey numbers / STATIC_HOME_AWAY',
        'primary_attempts': len(primary), 'outcomes': outcomes.outcome_category_5s.value_counts().to_dict(),
        'scope': 'Supplier-labelled attempts; descriptive features and source-event outcomes.',
    }
    (config.PROCESSED_DIR / 'measurements.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')


# Outcome audit


AUDIT_OUTCOMES_DIR = config.PROCESSED_DIR / 'outcomes'


# Model validation after outcome audit


VALIDATE_AUDITED_DIR=ROOT/'data/processed/validation'
UNCERTAIN={'foul_by_pressing_team','foul_against_pressing_team',
           'unknown_stoppage_timing','conflicting_evidence'}


def validate_models():
    """Fit the final development models after audited continuity exclusions.

    Args:
        None.

    Returns:
        None: Runs the script workflow, writing its configured files or diagnostic output; CLI errors may terminate execution."""
    VALIDATE_AUDITED_DIR.mkdir(parents=True,exist_ok=True)
    audit=pd.read_parquet(AUDIT_OUTCOMES_DIR/'outcomes.parquet')
    excluded=set(audit.loc[audit.outcome_category_5s.isin(UNCERTAIN),'attempt_id'])
    features=pd.read_parquet(ROOT/'data/processed/measurements/context_features.parquet')
    variants=pd.read_parquet(ROOT/'data/processed/measurements/robustness_variants.parquet')
    primary=features[features.feature_window_eligible & features.strict_spatial_anchor & features.ball_progress_status_2_5.eq('ok')].copy()
    broad=features[features.strict_spatial_anchor & features.ball_progress_status_2_5.eq('ok')].copy()
    coordinate=variants[variants.variant.eq('coordinates')].set_index('attempt_id')
    for c in COLLECTIVE: broad[c]=broad.attempt_id.map(coordinate[c])
    predictions=[];changes=[];removed=[]
    for name,old in [('primary',primary),('coordinate_broad',broad)]:
        new=old[~old.attempt_id.isin(excluded)].copy()
        new.to_parquet(VALIDATE_AUDITED_DIR/f'{name}_cohort.parquet',index=False)
        removed.extend({'analysis':name,'attempt_id':aid} for aid in old.loc[old.attempt_id.isin(excluded),'attempt_id'])
        changes.append({'analysis':name,'before':len(old),'after':len(new),'removed':len(old)-len(new)})
        predictions.append(model_runs(new,variants,name))
    predictions=pd.concat(predictions,ignore_index=True)
    predictions.to_parquet(VALIDATE_AUDITED_DIR/'heldout_predictions.parquet',index=False)
    summaries=[]
    for (cohort,alpha),group in predictions.groupby(['cohort','alpha']):
        _,summary=compare_errors(group)
        summaries.append(dict(summary,cohort=cohort,alpha=int(alpha),variant='collective'))
        if cohort=='primary' and alpha==10:
            for variant in ['core_tracking','window_1s','smooth_3steps','coordinates']:
                _,summary=compare_errors(group,extended=variant)
                summaries.append(dict(summary,cohort=cohort,alpha=int(alpha),variant=variant))
    pd.DataFrame(summaries).to_csv(VALIDATE_AUDITED_DIR/'model_comparison.csv',index=False)
    hypotheses={}
    for name in ['buffer10_primary','buffer5_sensitivity']:
        old=pd.read_parquet(ROOT/f'data/processed/hypothesis/{name}_cohort.parquet')
        new=old[~old.attempt_id.isin(excluded)].copy()
        changes.append({'analysis':name,'before':len(old),'after':len(new),'removed':len(old)-len(new)})
        removed.extend({'analysis':name,'attempt_id':aid} for aid in old.loc[old.attempt_id.isin(excluded),'attempt_id'])
        summary,residuals,prediction=run_hypothesis(new)
        hypotheses[name]=summary
        new.to_parquet(VALIDATE_AUDITED_DIR/f'{name}_cohort.parquet',index=False)
        residuals.to_parquet(VALIDATE_AUDITED_DIR/f'{name}_residuals.parquet',index=False)
        prediction.to_parquet(VALIDATE_AUDITED_DIR/f'{name}_predictions.parquet',index=False)
    pd.DataFrame(changes).to_csv(VALIDATE_AUDITED_DIR/'cohort_changes.csv',index=False)
    pd.DataFrame(removed).merge(audit[['attempt_id','outcome_category_5s']],on='attempt_id',validate='many_to_one').to_csv(VALIDATE_AUDITED_DIR/'excluded_attempts.csv',index=False)
    (VALIDATE_AUDITED_DIR/'hypothesis_results.json').write_text(json.dumps(hypotheses,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
    (VALIDATE_AUDITED_DIR/'manifest.json').write_text(json.dumps({'audited_attempts':len(audit),'matches':int(audit.match_id.nunique()),
        'category_counts':audit.outcome_category_5s.value_counts().to_dict(),
        'exclusion_categories':sorted(UNCERTAIN),'changes':changes,
        'policy':'Final continuity exclusions before fitting; leave-one-match-out with train-only preprocessing.',
        'scope':'Exploratory development analysis, not an independent test.'},ensure_ascii=False,indent=2),encoding='utf-8')
    print(pd.DataFrame(changes).to_string(index=False))
    print(pd.DataFrame(summaries).to_string(index=False))
    print(json.dumps(hypotheses,ensure_ascii=False,indent=2))


# Validate completed reports


ACCEPT_REPORTS_DIR=ROOT/'data/processed/report_checks'


def accept_reports():
    """Check both offline reports against independently audited source outcomes.

    Args:
        None.

    Returns:
        None: Writes acceptance.csv after verifying every attempt and embedded card."""
    ACCEPT_REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    audit = pd.read_parquet(ROOT/'data/processed/outcomes/outcomes.parquet')
    records = []
    for mid in (2007721,1899585):
        base = ROOT/f'data/processed/match_reports/{mid}'
        rows = pd.read_csv(base.with_suffix('.csv')).set_index('attempt_id')
        frozen = audit[audit.match_id.eq(mid)].set_index('attempt_id')
        assert rows.index.is_unique and set(rows.index)==set(frozen.index)
        pd.testing.assert_series_equal(rows.outcome_category_5s.sort_index(),
            frozen.outcome_category_5s.sort_index(),check_dtype=False)
        html = base.with_suffix('.html').read_text(encoding='utf-8')
        assert html.count('data:image/png;base64,')==len(rows)
        assert all(f'id="{aid}"' in html for aid in rows.index)
        assert '<meta charset="utf-8">' in html
        uncertain = rows.outcome_category_5s.isin(UNCERTAIN)
        assert rows.loc[uncertain,'ball_forward_gain_report_2_5_m'].isna().all()
        records.append({'match_id':mid,'attempts':len(rows),
            'known':int(rows.event_regain_audited_5s.notna().sum()),
            'regains':int(rows.event_regain_audited_5s.eq(True).sum())})
    pd.DataFrame(records).to_csv(ACCEPT_REPORTS_DIR/'acceptance.csv',index=False)
    print(pd.DataFrame(records).to_string(index=False))


def build_figures():
    """Generate the fixed workflow and third-second README illustrations.

    Args:
        None.

    Returns:
        None: Runs the script workflow, writing its configured files or diagnostic output; CLI errors may terminate execution."""
    out=ROOT/'docs/figures';out.mkdir(parents=True,exist_ok=True)
    fig=Figure(figsize=(12,5.4),facecolor='white');FigureCanvasAgg(fig)
    ax=fig.add_axes([0,0,1,1]);ax.axis('off')
    ax.text(.04,.93,'From individual labels to a collective episode review',fontsize=19,weight='bold',color='#193b50')
    boxes=[('MATCH ID','Both teams / all primary attempts'),('EPISODE','Players + movement + observation limits'),('OUTCOME','Regain / continuation / stop / unknown')]
    for i,(title,desc) in enumerate(boxes):
        x=.04+i*.325
        ax.add_patch(FancyBboxPatch((x,.64),.285,.17,boxstyle='round,pad=0.012',facecolor='#eef5f4',edgecolor='#287271'))
        ax.text(x+.012,.752,title,fontsize=12,weight='bold');ax.text(x+.012,.685,desc.replace(' / ',' /\n',1),fontsize=10)
        if i<2:ax.annotate('',xy=(x+.318,.72),xytext=(x+.292,.72),arrowprops=dict(arrowstyle='->',color='#287271',lw=2))
    ax.text(.04,.53,'Two clocks: supplier turnover ≠ opponent control',fontsize=13,weight='bold')
    ax.text(.04,.47,'SkillCorner: CP condition within 3 s after turnover. Pressure may already be active at control.',fontsize=11)
    ax.plot([.12,.92],[.35,.35],color='#193b50',lw=2)
    for x,label in [(.12,'t=0: opponent control'),(.44,'+2 s'),(.60,'+3 s'),(.92,'+5 s')]:
        ax.plot([x,x],[.33,.37],color='#193b50');ax.text(x,.395,label,ha='center',fontsize=10)
    for y,x0,x1,label,color in [(.27,.12,.44,'Main early-response features: 0–2 s','#287271'),(.19,.44,.92,'Ball progression: 2–5 s, eligible continuous play only','#e76f51'),(.10,.12,.92,'Event regain: within 5 s; unknown outcomes stay unknown','#457b9d')]:
        ax.plot([x0,x1],[y,y],color=color,lw=6,solid_capstyle='butt');ax.text((x0+x1)/2,y-.04,label,ha='center',fontsize=10)
    ax.set(xlim=(0,1),ylim=(0,1));fig.savefig(out/'workflow.png',dpi=160);fig.clear()
    source=pd.read_parquet(ROOT/'data/processed/measurements/context_features.parquet')
    r=next(source[source.attempt_id.eq('1899585_1_8_384_w1')].itertuples(index=False))
    game = load_game(1899585)
    prepare_motion(game)
    t = _prepared(r, game, seconds=3)
    fig=Figure(figsize=(12,7.4),facecolor='white');FigureCanvasAgg(fig)
    fig.text(.04,.95,'What can the third second add?',fontsize=21,weight='bold',color='#193b50')
    fig.text(.04,.90,'Wellington vs Auckland · match 1899585 · selected without using the outcome',fontsize=11)
    highlighted_players = [
        game.player_id_to_column_id('26969'),
        game.player_id_to_column_id('51015'),
    ]
    for i,sec in enumerate((2,3)):
        ax=fig.add_axes([.04+i*.49,.29,.44,.54])
        _snapshot(ax,r,t,game,r.t_control_frame+sec*10,highlighted_players)
        for text in list(ax.texts):
            if text.get_text()=='Opponent attack':text.set_text('Opponent attack')
        ax.set_title(f't = {sec} s',fontsize=15)
        ax.set_xlim(-35,15);ax.set_ylim(-34,5)
    movement, details = audit_attempt(r, game, return_details=True)
    n2, n3 = movement['closing_players_2s'], movement['closing_players_3s']
    fig.text(.04,.23,f'Different players with a confirmed approach series: {n2} by 2 s → {n3} by 3 s',fontsize=14,weight='bold')
    players = {p['id']: p for p in game.source_metadata['players']}
    labels = [f"{players[d['player_id']]['last_name']}: observed from {d['first_observed_s']:.1f} s"
              for d in details if d['confirmed_s'] <= 3]
    fig.text(.04,.17,' · '.join(labels),fontsize=11)
    fig.text(.04,.12,'Teal: Wellington · orange: Auckland · star: ball · arrows: velocity · pale: extrapolated',fontsize=10)
    fig.text(.04,.08,'Square: Ishige · diamond: Rufer. Approach: ≥1.5 m/s towards the ball within 15 m, confirmed over 3 frames.',fontsize=9)
    fig.text(.04,.04,'Full local motion coverage. Counts are not necessarily simultaneous; this does not establish tactical effectiveness.',fontsize=9)
    fig.savefig(out/'third_second.png',dpi=160);fig.clear()
    print(out,flush=True)


# Compare CP-registration windows


def registration_windows(attempts, members):
    """Compare CP registrations in the first two and three seconds.

    Args:
        attempts: Attempt-level table with episode identifiers, control frames and termination
            boundaries.
        members: Event membership table linking counterpress labels to attempt IDs.

    Returns:
        pd.DataFrame: Per-attempt registration counts and timing-window indicators."""
    rows=[]
    for r in attempts.itertuples(index=False):
        linked=members[members.attempt_id.eq(r.attempt_id)]
        counts=[]
        for seconds in (2,3):
            active=linked[(linked.frame_start<=r.t_control_frame+seconds*10)&
                          (linked.effective_end_frame>=r.t_control_frame)]
            counts.append(active.player_id.nunique())
        rows.append(dict(attempt_id=r.attempt_id,match_id=r.match_id,
                         participants_2s=counts[0],participants_3s=counts[1],
                         additional_participants=counts[1]-counts[0],
                         second_only_in_third_second=counts[0]<2<=counts[1]))
    return pd.DataFrame(rows)


def build_registration_windows():
    """Export the fixed audit registration windows results.

    Args:
        None.

    Returns:
        None: Writes timing-window tables and prints their aggregate counts."""
    source=pd.read_parquet(ROOT/'data/processed/measurements/context_features.parquet')
    members=pd.read_parquet(ROOT/'data/processed/attempts/attempt_events.parquet')
    result=registration_windows(source,members)
    out=ROOT/'data/processed/timing';out.mkdir(exist_ok=True)
    result.to_csv(out/'registration_windows.csv',index=False)
    print(result.groupby('match_id').agg(attempts=('attempt_id','size'),
        with_additions=('additional_participants',lambda s:int(s.gt(0).sum())),
        second_only_third=('second_only_in_third_second','sum')).to_string())
    print('TOTAL',len(result),int(result.additional_participants.gt(0).sum()),
          int(result.additional_participants.sum()),int(result.second_only_in_third_second.sum()))


# Compare movement windows


def audit_attempt(r,game, *, return_details=False):
    """Compare observed player approaches in two- and three-second windows.

    Args:
        r: Attempt with identifiers, first opponent-control frame and boundaries.
        game: Game with source_metadata and velocities prepared by prepare_motion.
        return_details: Whether to include individual player details.

    Returns:
        dict or tuple[dict, list[dict]]: Attempt summary, or summary and player
        details when return_details=True."""
    tracking=game.tracking_data
    t0=int(r.t_control_frame)
    t=tracking[tracking.period_id.eq(r.period)&tracking.frame.between(t0-3,t0+31)].copy()
    frames=t.frame.to_numpy()
    prefixes=active_outfield(game,r.losing_team_id,t0)
    xy=np.stack([t[[p+'_x',p+'_y']].to_numpy(float) for p in prefixes],axis=1)
    vel=np.stack([t[[p+'_vx',p+'_vy']].to_numpy(float) for p in prefixes],axis=1)
    seen=np.stack([t[p+'_is_detected'].eq(True).fillna(False).to_numpy(bool) for p in prefixes],axis=1)
    ball=t[['ball_x','ball_y']].to_numpy(float)
    ball_ok=np.isfinite(ball).all(axis=1)&t.ball_is_detected.eq(True).fillna(False).to_numpy(bool)
    position=np.isfinite(xy).all(axis=2)&seen
    valid=np.isfinite(vel).all(axis=2)&position&np.stack([t[p+'_velocity_detected'].to_numpy(bool) for p in prefixes],axis=1)
    vel[~valid]=np.nan
    vel=causal_velocity_average(vel,3);valid &= np.isfinite(vel).all(axis=2)
    motion,_,_,_=local_visibility_masks(xy,ball,position,valid,ball_ok,guard_band_m=5.)
    delta=ball[:,None,:]-xy;distance=np.linalg.norm(delta,axis=2)
    unit=np.divide(delta,distance[:,:,None],out=np.full_like(delta,np.nan),where=distance[:,:,None]>0)
    radial=np.sum(vel*unit,axis=2)
    live=frames<r.terminal_frame
    starts={}
    for j,prefix in enumerate(prefixes):
        yes=(frames>=t0)&live&ball_ok&position[:,j]&valid[:,j]&(distance[:,j]<=15)&(radial[:,j]>=1.5)
        start=sustained_start(frames,yes)
        if start is not None:starts[prefix]=start
    record=dict(attempt_id=r.attempt_id,match_id=r.match_id,team_id=r.losing_team_id)
    for seconds in (2,3):
        window=(frames>=t0)&(frames<=t0+seconds*10)&live
        expected=seconds*10+1
        complete=window.sum()==expected and r.terminal_frame>t0+seconds*10
        coverage=float((motion&window).sum()/expected)
        record[f'complete_{seconds}s']=bool(complete)
        record[f'coverage_{seconds}s']=coverage
        record[f'eligible_{seconds}s']=bool(complete and coverage>=.8)
        # The three-frame confirmation sequence must end within the window.
        record[f'closing_players_{seconds}s']=sum(f+2<=t0+seconds*10 for f in starts.values())
    record['new_players_third_second']=record['closing_players_3s']-record['closing_players_2s']
    if return_details:
        details=[dict(player_id=source_player_id(game, prefix),first_observed_s=(frame-t0)/10,confirmed_s=(frame+2-t0)/10) for prefix,frame in starts.items()]
        details.sort(key=lambda item:(item['first_observed_s'],item['player_id']))
        return record,details
    return record


def build_movement_windows():
    """Export the fixed audit movement windows results.

    Args:
        None.

    Returns:
        None: Writes timing-window tables and prints their aggregate counts."""
    source=pd.read_parquet(ROOT/'data/processed/measurements/context_features.parquet')
    rows=[]
    for match,g in source.groupby('match_id'):
        game=load_game(int(match))
        prepare_motion(game)
        rows.extend(audit_attempt(r,game) for r in g.itertuples(index=False))
        print(match,len(g),flush=True)
    result=pd.DataFrame(rows)
    out=ROOT/'data/processed/timing';out.mkdir(exist_ok=True)
    result.to_csv(out/'movement_windows.csv',index=False)
    paired=result[result.eligible_2s&result.eligible_3s]
    print('TOTAL',len(result),'eligible2',int(result.eligible_2s.sum()),'eligible3',int(result.eligible_3s.sum()),
          'paired',len(paired),'paired_additions',int(paired.new_players_third_second.gt(0).sum()),
          'players_added',int(paired.new_players_third_second.sum()),flush=True)
