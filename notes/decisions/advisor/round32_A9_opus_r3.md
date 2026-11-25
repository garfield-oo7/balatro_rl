# Round 32 A9 council, round 3, Opus seat (25 Nov 2026)

Reviewer: Opus 5.5 (`claude-opus-5-5`), seat `opus`. This is a read-only review of `rust_port/round32/amendment_A9.md`
v3, which adopts Sol r2's replacement word for word. The built-in advisor tool (Fable) was consulted before finishing.
No games were played and nothing was committed. I used 2 cores (`taskset -c 6,7`), synthetic worlds only, and
`TMPDIR` under `jobs/a9_opus_r3/`. Scratch scripts are in `jobs/a9_opus_r3/`.

During this review, another session changed two scripts in this worktree without committing them, at 20:09 SGT:
- `scripts/round32_p2_estimate.py`: a bool guard in `_pilot`'s timing (Sol 2b r2 E7).
- `scripts/round32_p2_table.py`: AUC bootstrap columns in the markdown table.

Neither change touches `_rule`'s validation, bounds, direction, ceiling or eligibility, so the reruns below hold at
head cb7d4c15d. I made neither change.

## Verdict in one line

v3 blocks all six refusal routes found so far, including Sol's fourth world. Both positive controls stay eligible.
v3 is stricter than v2 at every point. With v3's wider cell set, the general argument I gave in round 2 now holds:
a refused or missing unit cannot make a rule eligible for a direct pilot. **Item 1: AGREE.**

## Correction to my round 2 review

In round 2 I wrote that a cell a refusal unvalidates "becomes a coverage case", and I called this the premise that
matters most. That premise was wrong, and Sol's fourth world shows why. Actual validation turns on the own-rule AUC
check only when the cell's *allocated* support reaches 10 (`own_active`, `scripts/round32_p2_estimate.py:510`). A7
item 2's coverage counterfactual turns it on when the cell's *possible* support reaches 10, and possible support
includes zero-allocation units (lines 520-523). In my round 2 review I checked possible support and the pooled bounds.
I did not check that the own-rule check can switch on in the counterfactual only. A cell that loses validation can
then miss the coverage-case set, and v2 dropped its negative contribution. v3 closes this route, and the general
argument below now rests on a premise I have checked in the code.

## Reruns

`jobs/a9_opus_r3/rules.py` extends the round 2 script. It computes v2 over A7 coverage cases and v3 over pilot
coverage cells. The extra v3 cells are the unvalidated cells that meet all four of these conditions:
- pooled possible support of at least 10;
- a pooled AUC upper bound of at least 0.70;
- at least one allocated clear and one allocated loss in the rule's own frame;
- an own-rule AUC upper bound of at least 0.70, when allocated support of at least 10 turns that check on.

`jobs/a9_opus_r3/worlds.py` builds every world from rounds 1 and 2, plus Sol r2's fourth world exactly as Sol r2
described it. In every row the floor is 0.363029, D = 4, W = 0, and the status is `unresolved`.

| World | Refused | A8 code | v2 | v3 | What blocks v3 |
|---|---|---|---|---|---|
| Sol probe (emax_all 47/75) | no | no | no | no | lower 0.335 |
| Sol probe | one Small clear | **yes** | no | no | lower 0.335 |
| Positive control (emax_all 0.9) | no | yes | yes | **yes** | (eligible, lower 0.608) |
| Positive control | one Small clear | yes | yes | **yes** | (eligible, lower 0.608) |
| Opus straddle | no | no | no | no | upper 0.375 (plausibility not yes) |
| Opus straddle | one Small clear | **yes** | no | no | augmented upper 0.375 |
| Opus direction | no | no | no | no | E unusable |
| Opus direction | one Small clear | **yes** | no | no | bank B range not fixed |
| Sol direction (emax_all 0.93) | no | no | no | no | E unusable |
| Sol direction | one Small clear | **yes** | no | no | bank B range not fixed |
| Sol straddle (emax_all 0.6433) | no | no | no | no | upper 0.375 (plausibility not yes) |
| Sol straddle | one Small clear | **yes** | no | no | augmented upper 0.375 (lower 0.385) |
| Sol fourth (emax_all 47/75) | no | no | no | no | lower 0.335 |
| Sol fourth | one K2 Small clear | **yes** | **yes** (0.510) | no | lower 0.335 |
| Fourth, positive control (emax_all 0.9) | no | yes | yes | **yes** | (eligible, lower 0.608) |
| Fourth, positive control | one K2 Small clear | yes | yes (0.783) | **yes** | (eligible, lower 0.608) |
| Sol fourth | one K2 Small clear missing (capped run) | **yes** | **yes** (0.510) | no | lower 0.335 |
| Fourth, positive control | one K2 Small clear missing | yes | yes (0.783) | **yes** | (eligible, lower 0.608) |

For the first six worlds, v3's extra set is empty, so v3 gives the same numbers as v2. In each of those worlds the
refused cell is an A7 coverage case.

In round 2 I guessed the Sol straddle world's emax_all at 47/75, which gave a ceiling of 0.043 and an endpoint of
0.368, against Sol's 0.060 and 0.385. This round I reran it with emax_all 0.6433, which gives Sol's figures exactly:
a ceiling of 0.060 before the refusal and a v2 and v3 lower endpoint of 0.385 after it (`jobs/a9_opus_r3/extra.py`).
The upper check blocks the row at both values.

The last two rows replace the refusal with an unfinished unit in a capped run (`w.missing`). The estimator gives the
same figures as for the refusal, so the route and v3's block also cover missing units.

**Sol's fourth world matches Sol's figures** (`jobs/a9_opus_r3/fourth_support.py`). These are K1's Small cell's
figures:

| | Before the refusal | After refusing one K2 clear |
|---|---|---|
| Allocated clears | 2 (allocated losses 12) | 2 |
| Possible clears | 10 | 10 |
| Pooled observed clears | 10 | 9 |
| Pooled AUC | [0.837, 0.887] | [0.732, 0.887] |
| Own-rule AUC | [0.000, 0.308] | [0.000, 0.308] |
| Own-rule check active at the allocation | no | no |
| Cell state | validated | neither validated nor a coverage case |
| Small's contribution | -0.075 | dropped by v2 |

After the refusal, Small fails A7 item 2 because the counterfactual turns on the own-rule check, and the upper bound of
0.308 is below 0.70. Small does meet v3's extra case, so v3 restores its -0.075 contribution and removes its E_max
from the credit. The lower endpoint goes back to 0.335. The fourth world's positive control stays eligible under v3,
so v3 does not block everything.

`probes.py pilot_refusal_flip` still fails its last assertion against the current code, as recorded. The code still
implements A8 item 3. Its world is the "Sol probe" row above, and v3 blocks it.

## Why a refusal cannot create eligibility under v3

My round 2 argument holds once one premise is true: every cell that a refusal (or a missing unit) unvalidates must
enter the set the checks run over. Under v3 that premise holds. Take a cell that was validated before the refusal.
After the refusal, each extra-case condition still holds:
- **Pooled possible support.** It is at least the earlier pooled observed support, which was at least 10. A refused
  unit stays an entry (lines 428-440). A frame contributes when it has at least one clear entry and one loss entry,
  and a refusal does not change that.
- **Pooled AUC upper bound.** It is at least the earlier upper bound, which was at least the earlier lower bound of
  0.70 or more. The bounds come from score ends, and a missing comparison counts as [0, 1] (`_auc`, line 353). A
  refusal can only widen them.
- **Allocated own labels.** The allocation is frozen. The cell had observed support of at least 1 in each label, so
  each label had an allocated unit.
- **Own-rule activation.** The test uses allocated support, which does not change. If the own-rule check was active,
  the earlier lower bound was at least 0.70, and the upper bound can only rise.

So the cell becomes an A7 coverage case or an extra case. A refusal also removes no cell from the set. Every condition
in A7 item 2 and in the extra case uses possible counts, which do not change, or upper bounds, which can only rise.
A refusal validates no cell. A refusal can add a plain unvalidated cell to the set, and that only makes the checks
stricter.

Write V for the validated cells and P for the pilot coverage cells. A refusal moves V to V' ⊆ V and P to P' ⊇ P ∪
(V \ V'), and it widens every cell's bounds. Then:
- **Lower endpoint.** Moving a cell X from V to P' changes its term from lo_X to min(0, lo'_X) - E_max_X. Adding a
  plain cell adds min(0, lo) - E_max, which is at most 0. The published ceiling, max(0, emax_all - Σ_V E_max), rises
  by at most Σ_{V \ V'} E_max, so the clamp cannot help. Each cell's E_max term is fixed by its loss-strata sizes and
  conversion, which a refusal does not change. The endpoint therefore falls or stays the same, and W does not fall.
- **Upper endpoint.** hi_X becomes max(0, hi'_X), which is at least hi_X. A plain cell adds max(0, hi), which is at
  least 0. The endpoint rises or stays the same.
- **Direction.** Each bank's range after the refusal contains its range before it. A range that was not fixed, or
  ranges whose signs did not match, stay that way.

So each way to fail before the refusal still fails after it: unusable or unavailable E, an upper endpoint at or above
the floor, a lower endpoint below the floor, and the W test. The argument repeats for any number of refusals or
missing units.

## Q1. Is the item faithful to the frozen intent?

Yes. These are the frozen sources:
- Lever item 9: "at most the ceiling from outside validated reach" (`lever_decision.md:88`). This lets the credit be
  smaller than the published ceiling.
- Plan 6.5: "A gate stays unresolved when coverage can change the direction, the E floor or the winner-risk check"
  (`round32_plan.md:489`).
- A8 item 3: a refusal that removes a harmful cell cannot make a pilot eligible.

A cell that could validate at the frozen allocation once its unscored allocated evidence resolves is unknown mass.
That mass can change these gates in the same way as an A7 coverage case. v3 treats it the same way and keeps every
A7 item 12 condition.

**Differences from v2.**
- **The cell set.** v3 runs the checks over a superset of v2's cells. Each added cell can only lower the lower
  endpoint, raise the upper endpoint, widen the direction ranges and shrink the credit. v3 is therefore at least as
  strict as v2 everywhere, and stricter in the fourth world.
- **"Apply this check at every E level."** This replaces v2's "It applies whether or not the rule clears the E
  floor". I read it with that meaning: the check runs whatever E's value is. The third bullet sets the main
  conversion for contributions, and the code publishes bank B only at the main conversion (`E_B = {"main": ...}`,
  line 600). A second reading is possible: run the check at each conversion (main, undiscounted, heavier). Bank B at
  the other conversions could be computed from `cellsum`, and conversions reweight cells, so a sum with mixed signs
  could change sign. That reading only adds checks, and the range-containment argument below holds at each conversion
  separately. **I agree under either reading.** The build should pick one and record it. The first is the natural
  one, and it needs no text change.
- **v2's sentence "This item adds conditions and removes none" is gone.** "Keep A7 item 12's conditions" and "This
  makes eligibility harder and never easier" say the same thing.

## Q2. A more conservative reading?

I tested three readings. None is both more conservative and as well supported as v3.
- **Removing pilot coverage cells' E_max from the plausibility answer too.** This cannot change eligibility. If v3's
  lower check passes, then E's upper bound plus the reduced ceiling is at least that endpoint, which is at least the
  floor. So the stricter answer is yes whenever v3 is eligible. A7 item 12 defines the published answer with the full
  ceiling, so the published answer should stay as it is.
- **Running the direction check at every conversion.** This is the second reading of "every E level" above. It is
  stricter but less well supported: the third bullet fixes the main conversion, and the code has no bank B E at the
  other conversions. Since my verdict holds under it, the choice does not decide my vote.
- **Adding every unvalidated cell, not only those that could validate.** This would be stricter. Lever item 9 counts
  cells that cannot validate as outside validated reach, and the outside credit exists for that mass. Adding them all
  would cancel that credit, so this reading has weaker support. The refusal argument above does not need it.

v3 uses pooled *possible* support, which includes zero-allocation units, rather than support from allocated units
only. That admits more cells and so is the stricter choice. I would keep it.

## Q3. Can the item change a status?

No. v3 changes only `direct_pilot_eligible` and the row's note, and only from yes to no. The status branch
(`scripts/round32_p2_estimate.py:932-944`, with the `passes` test at line 938) reads `checks`, `usable`, EL, W and
`a8`. It never reads `direct`. Every row above keeps the status `unresolved`.

## Edge case (not blocking)

A7 item 4 as coded treats two banks fixed at exactly zero as a match: `signs()` returns {0} for both. Under v3's
wording "fixed sign under A7 item 4", ranges of exactly zero in both banks would pass the direction check. My script
treats zero as not fixed, which is stricter, and no world above reaches that case. The refusal argument does not
depend on it. It needs only this: if the wider range after a refusal has a single fixed sign, the range it contains
from before the refusal has the same sign. So a refusal cannot fix a sign that was open, or reverse one that did not
match.

## Roster effect (not blocking)

v3 widens the round 1 roster note. The zero-allocation clear frames of the non-Boss cells of K2, K4, K5, K7 and K11
can still make those cells coverage cases. In addition, any thinly allocated cell whose pooled observed support is
below 10 now enters the checks. It brings its whole negative lower bound, and an unallocated loss stratum adds -size
and +size (lines 543-546). This may block direct eligibility for more rules for the whole of Phase 2. I did not size it
against the allocation. Lever item 9's "at most" permits it, and A8 item 1 accepted the same effect for the pass.

## Notes for the build (not part of the item)

- Compute the extra case from the fields `_rule` already has: `support.pooled_possible`, `auc_pooled.upper`,
  `support.rule_allocated`, and `own_active` with `auc_rule.upper`. The test must use **allocated** support for
  own-rule activation, not possible support.
- Add fixtures for the fourth world and its positive control (`jobs/a9_opus_r3/worlds.py::sol_fourth`), along with
  the earlier straddle, direction and positive-control worlds. Then a rule that blocks everything also fails a test.
- Write the note for "every E level" so it says the direction check runs whether or not E clears the floor.

## Item 1: AGREE

A9: AGREE
