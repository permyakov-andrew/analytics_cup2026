# Method, API and interpretation

## The calculation

Only the competition SkillCorner data are used. A match has metadata, tracking
JSONL, Dynamic Events CSV and Phases of Play CSV. Metadata define source period boundaries and support roster validation. Compatible 10 Hz
tracking and unique event/frame identifiers are validated before calculation.

Tracking is read by kloppy and converted to a native DataBallPy `Game`. The loader
keeps `game.tracking_data` directly: jersey-number columns, float32 coordinate
precision, datetime, native period labels and library-added rows are retained.
There is no coordinate adapter, source-frame reconstruction or rounding step.
Raw detection flags are added by matching source player IDs with the Game's
home/away player tables. Source event player IDs remain unchanged; a small lookup
uses `game.player_id_to_column_id` when coordinates are needed.
At each attempt anchor, `game.get_column_ids(team=..., positions=..., idx=...,
min_minutes_played=0)` selects outfield players with nonmissing X coordinates.
The source frame number is resolved to its tracking row index first. Sorted
source player IDs are retained in outputs. Internal geometry and motion
calculations use the selected jersey prefixes directly; `source_player_id` resolves
a prefix only for source-ID output fields and to preserve the previous ID ordering. This selection matched metadata-based
participation intervals at all 637 analyzed anchors across the 20 matches;
players without X coordinates would be excluded on other inputs.

The native STATIC_HOME_AWAY coordinate convention has home attacking in +x and
away in -x in every period. `team_context(game, team_id)` supplies both the
home/away side and this attack sign; an unknown team ID raises ValueError.
Field dimensions and team IDs come from Game. Source
event CSVs retain their original coordinates; event positions are not used for
tracking geometry. Events and tracking are joined by source frame identifiers.

Source metadata JSON is read once and supplied to kloppy through an in-memory
stream. It is retained as `game.source_metadata` for roster validation,
original event-period boundaries and source match identity: those fields are not
fully preserved by the library conversion (player start/end frames may be -999).
Frames with native period -999 are kept in Game and excluded from period-specific
measurements, without assigning a period or interpolating missing coordinates.

Player velocities use DataBallPy 0.8.1 `add_velocity` with no filter or speed cap
by default. Possession episodes use supplier events, rather than DataBallPy's
inferred possession.

Velocity is calculated once on the complete native Game at a fixed 10 Hz with
`game.tracking_data.add_velocity(game.get_column_ids(), filter_type=None,
max_velocity=np.inf, allow_overwrite=True)`. Native `_vx`, `_vy` and `_velocity`
columns are retained. Match-level workflows call `prepare_motion(game)` explicitly
before processing episodes; feature and drawing functions use the prepared Game.
The library uses central differences internally and
one-sided differences at the two ends of the complete table. Native missing
rows propagate NaN; derivatives are not recomputed at individual episode edges.
Separate quality flags reject derivative support crossing period boundaries,
missing frames or irregular timestamps, without modifying native velocities.
Strict motion measurements require detected positions at the current frame and
every neighbouring frame used by the derivative. Interior estimates use one
subsequent frame, so a feature window ending at 2 s can use coordinates at 2.1 s.
This is a retrospective measurement and cannot be described as strictly causal.
The 2–5 s progression target shares up to one frame beyond its start with the
derivative at the end of the feature window; the comparison is exploratory,
not a prediction made strictly before the target interval begins.
An explicit speed cap rescales vectors using the library rule instead of marking
them missing; the published calculation leaves the cap disabled.

1. Player Possession events identify open-play changes of control. The previous
   release and opponent's first control are separate anchors. Live-play boundaries
   are checked so that a restart does not become a defensive transition.
2. Supplier counterpress labels are linked to those contexts. Unconfirmed links
   remain in the diagnostic table rather than silently disappearing.
3. Overlapping or nearby labels form waves using a one-second gap rule. All waves
   are retained; only the first qualifying wave provides the primary attempt for
   a transition. This is an analytical grouping rule, not the supplier detector.
4. Early features describe the first 0–2 seconds after opponent control.
5. Outcome evidence is independently classified through five seconds. Movement
   measurements do not determine whether possession was regained.

The supplier's counterpress timing condition and our first-control anchor use
different clocks. A label may already be active at control. Registration does
not establish the beginning of movement, intent or decision-making.

## Eight descriptive measurements

| Component | Interpretation |
|---|---|
| Second CP registration | Delay until another distinct player has a qualifying supplier label |
| CP overlap | Share of the early profile with at least two active CP labels |
| Approaching-player count | Mean local count moving towards the current ball position |
| Radial movement | Mean velocity projected towards the current ball position |
| Heading coherence | Agreement between absolute movement directions |
| Another player's approach | First sustained qualifying approach excluding the initial nearest defender |
| Local contraction | Change in mean pairwise spacing of a fixed local group |
| Goal-side count | Observed outfield players in the predefined goal-side corridor |

The 15 m radius is the working definition of the local area in this study,
not an established standard. The main approach rule is at least 1.5 m/s towards the ball within 15 m,
confirmed on three consecutive frames. The final report uses a three-frame
trailing velocity average. Averaging adds no further look-ahead, but its input
central derivatives already use the next frame. Contraction requires at least
three players in the fixed group at both endpoints. Being goal-side does not
prove a covering tactical role. Movement towards a moving ball does not imply
that distance to the ball decreases.

Detected and extrapolated observations remain distinct. Local completeness is
conditional on the finite supplied positions of more distant players. Motion,
geometry and registration have separate availability rules. A window aggregate
requires the defined completeness and coverage conditions; unknown values are
not replaced by zeros or boundary delays. Team summaries show component medians,
quartiles, available sample sizes and distinct absence/unknown counts.

## Outcome audit

The report separates event-based regain, continued opponent possession, fouls,
other stoppages, unknown stoppage timing and conflicting evidence. One-touch
control may count as a regain; the duration of subsequent control is reported
separately. Unknown outcomes are excluded from the regain-rate denominator.

`game_interruption_after` identifies a later interruption, not an exact whistle
frame. The last possession touch and modelled live boundary cannot manufacture
that timestamp. Unconfirmed continuity after an incident censors the displayed
2–5-second progression. Historical measurement columns remain available alongside
the audited report fields. Supporting source-event IDs are included in full
exports, so outcome classifications can be inspected.

## Validation

The 637-attempt audit found 12 regains and 12 unknown outcomes. Exploratory
validation of progression on the eligible continuation sample excludes entire
matches from fitting and preprocessing. Numeric imputation, missing indicators
and standardization are fitted on training data only. Paired error intervals
resample held-out errors by match and are conditional on the fitted models.

After the continuity audit, the primary model cohort contains 144 attempts.
The context baseline has MAE 10.475 m and the eight-component extension 10.785 m:
no incremental predictive benefit was established. The fixed first-second shared
approach hypothesis likewise did not establish the expected benefit. The study
uses previously inspected development data and supports no causal interpretation.

For timing sensitivity, 244 attempts are eligible under both two- and
three-second windows; 59 have additional distinct players with confirmed approach
series in the longer window. Different eligibility denominators can produce
attempts eligible only under one window. These counts describe observed series,
not simultaneous pressure or an effectiveness gain. Extending the main feature
window would also require reconsidering overlap with the subsequent outcome.

## Reading and reproducing the match report

```python
from analytics_cup.data_loader import load_game, load_events, load_phases
from analytics_cup.report import analyze_match, write_report

game = load_game(1899585)
episodes, members = analyze_match(game, load_events(1899585), load_phases(1899585))
write_report(game, episodes, members, "data/processed/match_1899585.html")
```

For the complete operation use `build_match_report(match_id, output)`.
`analyze_match` returns one table for both teams and the CP member table.
`write_report` creates one HTML and a sibling CSV; lists of source evidence IDs
are JSON encoded in CSV cells. All primary attempts are included, with their
nullable outcomes, eight components and the 0/1/2-second field snapshots.
The two nearest defenders are fixed at control; square and diamond highlights
retain that selection. Pale positions are extrapolated. These are descriptive
observations and do not identify tactical roles or causal effectiveness.

The report uses the same local completeness and three-frame trailing average as
the corresponding research variant. Confirmed incidents and unconfirmed
continuity censor displayed progression; the underlying historical measurement
remains a separate field for comparison. Unknown outcomes are excluded from the
regain-rate denominator. No overall score or team ranking is constructed.
