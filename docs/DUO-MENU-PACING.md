# Duo Lite menu frame pacing

Alpha.5 field evidence had mostly 16.7 ms upper Home flip intervals, a
few 33–67 ms intervals, and no corresponding lower samples. A flip
timestamp describes a delivered buffer, not display refresh in isolation,
animation progress, or acceptable input-to-visible latency. A sparse panel
can update correctly without ever emitting a continuous sample.

The Alpha.6 menu candidate keeps the existing independent Home/Library
gates: an enabled setting/override, two distinct CRTCs and a verified
rotated-top/native-bottom profile, no active game lease or ownership
transition. When both lanes can present, queue the native bottom before
rotating the upper buffer so the bottom does not wait for that copy.
A dirty redraw on Duo bypasses the previous no-damage animation backoff
once, without overriding any flip ownership/drain guard. The independent
scheduler still copies the newest deferred damage, never a queued BO.
Paired or leased game ownership is not changed.

The fitted sideways scanout uses the same nearest-neighbor forward maps
and the same bounds for partial redraws. Larger spans are gathered in a
bounded cached tile and copied to scanout in contiguous physical spans.
The fallback and border paths preserve padding and existing geometry.
No new modeset, performance governor, kernel, display driver, or panel
timing setting is used.

The bounded `duo-flip` lines now collect each panel/view separately
(including paired Settings). `n` counts consecutive sub-100 ms intervals,
while `flips` and `idle_intervals` show sparse activity without reporting an
idle period as a dropped frame. Sequence deltas are sampled only on those
short intervals; a difference from 1 is not a failed frame by itself.
`compose_pair_max_us` times launcher canvas composition across both panels;
`panel_copy_max_us` and `panel_submit_max_us` distinguish copying from the
submission call for this lane. `source_damage_max_px` describes the logical
dirty rectangle, not bytes sent over a hardware link. Report budgets are
per view and panel, so upper animation cannot exhaust lower reports.

Validation uses realized pixel comparisons for 90°/270° full and partial
damage, unequal-panel KMS fixtures for slow/late events on either panel,
and deterministic tests for sparse-timing diagnostics. These do not
measure physical pacing. On hardware, exercise home navigation, lower
library scrolling, settings enter/exit, and game return with and without
an in-game menu. Compare per-panel lines around the observed hitch and
whether it coincides with composition, copy, or presentation. Share
only those lines, not unrelated log files.
