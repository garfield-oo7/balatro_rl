# Round 32 A6 v1: Opus seat, council round 1 (25 Nov 2026)

Seat: Opus 5.5 (high), read-only. Brief: `notes/decisions/rust_port/round32/A6_council_brief.md`. Draft judged:
`round32/amendment_A6.md` v1 (commit 497566bea). Read: plan v4 sections 4 and 6.2-6.6 and 9-10; A1 v2, A3 v3, A4 v3,
A5 v3; `round32/p2_stage2a_brief.md`; the header (B1-B6, "Readings") and the reference functions of
`tests/test_round32_p2_stage2a.py` (`_ref_hand`, `_ref_pick`, `_ref_s32`, `_ref_rr78`, `_ref_candidate`,
`_ref_qualifying`, `_ref_p32`, `_check_pair_now`, the Q1, Q2 deny, Q6 Mr. Bones, Q7 and Q8 tests);
`scripts/round32_p2_alloc.py` (`rule_quotas`, `stratum_quotas`, `allocate`, `shrink`); `scripts/round24_clear.py:75-110`;
`scripts/round32_p2_check.py` and the `Unsupported`/`Unscorable` raises in `scripts/round32_p2_map.py`;
`scripts/round32_dispatch.py:1-32` and `scripts/round31_dispatch.py:183-195` (how Phase 1 charges its cap); the pinned
engine's `select()` (jackdaw `cb107f4`, `crates/jackdaw-core/src/action.rs:310-353`, from
`~/personal_projects/jackdaw-wt/score-api-023`, the sha `native/fetch_jackdaw.sh` pins).

No game was played and no test was run. No Phase 1 record, fixture, hidden part or result file was opened. No Phase 2
score was computed. I did not read Sol's round 1 file for A6.

## Summary

| Item | Verdict | Note |
|---|---|---|
| 1 Tag-opened pack | AGREE | |
| 2 Cap test (<=) | AGREE | |
| 3 Shrink search | AGREE | |
| 4 Forecast | AGREE | Forecast is in wall seconds: see new item 17 |
| 5 K1's path | AGREE | |
| 6 `refused_recorded` | AGREE | |
| 7 Horizon play | AGREE | |
| 8 Mr. Bones | AGREE | |
| 9 K4's use | AGREE | |
| 10 Face-down play | AGREE | Engine check is public-only at the pin |
| 11 The Ox | AGREE | |
| 12 Reason strings | **DISAGREE** | "unsupported shape" matches nothing frozen or built; "control lacks RR78" missing |
| 13 K2's T\* | AGREE | |
| 14 K9 / L_S ties | AGREE | |
| 15 Worker denial | **DISAGREE** | Narrower than the bound test; the dispatcher's own units file is not named as denied |
| 16 Null-rule identity | **DISAGREE** | Wording contradicts the test header's binding reading |
| new 17 Cap units | **missing** | Can change a score: a capped run with W workers. The frozen texts say wall time; the kill test binds summed worker seconds |
| new 18 Timing set against `prepare` | **missing** | Moves D |
| new 19 "Affordable" for the recorded first decision | **missing** | Can change a treatment trace (Credit Card games) |

## Items

### 1. Tag-opened pack: AGREE
Plan 6.2 "Packs" covers only a baseline-opened pack and a candidate-opened one. A tag-opened pack is neither. SkipPack
is the reading that matches S32 ("no reroll, pack, voucher, Planet or Tarot") and P32's "no consumable use except a card
the rule arm holds under its own use rule". Taking a Buffoon card from it would be a joker acquisition S32 never makes.
It is symmetric between the arms, and probably near-empty in practice (inferred, not checked against the engine's tag
handling): P32 selects every blind, so no skip tag is gained. The
reference does the same (`_ref_p32`, `pack_opening` -> SkipPack). Marking such a draw unsupported would be no more
faithful and would only add missing mass.

### 2. Cap test: AGREE
"Fits" read as <= is the plain reading. Equality has measure zero on float forecasts, and the tests check only away
from it.

### 3. Shrink search: AGREE
A4 item 8 says "the largest common integer cap that yields a valid allocation and fits at D = 32". Searching integer
caps 599, 598, ... and taking the first that fits gives the largest one even if the work-unit count is not monotone in
the cap. `alloc.shrink(fraction)` floors `600 x fraction`, and some integer caps cannot be reached through it in
floating point (the test names 97, 110 and 233). Calling `allocate(frames, c, c)` directly is what `shrink` does inside,
so no allocator edit is needed. "Valid" as "what `allocate` returns under the original rules" is the only reading the
text supports. The plan names no other validity condition, and adding one, such as a minimum per rule, would be a new
rule. After a shrink, D stays at 32, as the text says.

### 4. Forecast: AGREE
Algebra check: (S/n) x D/32 x N / W x (wall x W / S) = wall x D/32 x N/n, where S is the summed worker active seconds,
n the timed units and N the allocated work units. The reading is exact. The result is in **batch wall seconds**. The
elapsed factor exists only to turn worker seconds into wall seconds. The remaining cap it is compared with must
therefore be in wall seconds as well. See new item 17.

### 5. K1's path: AGREE
"Buy it; use it at once in the shop" fits either engine route. Fixing BuyAndUse first makes the route deterministic.
The reference accepts either route (`_ref_candidate`, `_Alt`), so A6 narrows without contradicting the test. The
trigger already requires a free consumable slot, so the fallback is legal whenever BuyAndUse is not. Non-blocking: facts
E4 asks for one fixture check that the two routes reach the same effect. Run it in the build.

### 6. `refused_recorded`: AGREE
A refused recorded RR78 decision is a case of "the treatment cannot execute the subsequent baseline action" (plan 6.2
first bullet). The two kinds never meet at one anchor: at an RR78 anchor the recorded first decision is the RR78 one,
and elsewhere it is A4 item 1's. The dispatcher can therefore split the one flag by the descriptor's point kind and
`rr78` field. Non-blocking: the table should name the split it uses.

### 7. Horizon play: AGREE
A4 item 9: the cells are used "only to identify results, with the simulated policy and horizon defined by the frozen
plan". Playing the full horizon whatever the cells are is the only reading under which Q1 and the cell invariance hold.

### 8. Mr. Bones: AGREE
A4 item 3 makes a save a clear and asks only that saves be flagged and counted. The flag never moves a score. The
reference and Round 24 (`round24_clear.py:103-106`) both compare the round_eval chips with the blind's chips read at
round entry or first hand. That is the same test, because P32 sells nothing, so no Boss is disabled mid-blind.

### 9. K4's use: AGREE
"Before the first play or discard of the next blind, try U_T once on visible targets": one try at the first hand
decision of the first horizon blind, before P32's first action, is the literal reading. The try is not a P32 hand
decision, so the A4 item 6 counter does not count it. Under The House every card is face down, so no visible target
exists and the Tarot is kept, as the text says. The reference matches (`_ref_p32`, `first_blind`).

### 10. Face-down play: AGREE
A4 item 2's "public selection constraints" against `Game.check`: at the pin (jackdaw `cb107f4`,
`action.rs:310-353`) a play is refused only for 0 or more than 5 cards, an out-of-range or repeated index, a missing
Cerulean Bell forced card, or no hands left. All of these are public. The engine check therefore equals the public
constraints, and no hidden identity can enter the choice (Q3). The shortest tuple always has length 1: with a
Cerulean Bell card it is that card alone.

### 11. The Ox: AGREE
This restates A3 item 6. The value is exact at a shop right after a Boss (the checker compares it there) and after a
simulated Boss end. Otherwise an Ox Boss reached in either arm makes the pair unsupported with "private history". The
reference checks this at the Ox's blind select (`_ref_p32`). Disablement does not matter: the draw is refused anyway,
which is the conservative side.

### 12. Reason strings: DISAGREE
"unsupported shape" appears in no frozen text and no built code. A3 item 5 says a pack anchor fails closed "as
'unsupported'". Stage 1's checker returns "unsupported" (`round32_p2_check.py:32`). Inside `play_pair` the bound test
requires a map refusal to carry the map's own message (`_check_pair_now`: `pair["reason"] == str(e.args[0])`, for
example "not a shop anchor (shape ...)"). Stage 2a may not edit stage 1. The list also leaves out plan 6.2's "control
lacks RR78". A6's "reconstruction gap" has no named use inside a pair: no frozen text and no Q7 case binds a string for
an unreconstructable preview. Replacement:

> 12. **Reason strings** (reported only; no score depends on them). Dispatcher (`prepare`, from stage 1): "reconstruction
> gap", "unsupported" (A3 item 5's shape refusal and every other map refusal), "private history", and "control lacks
> RR78" for a state whose V includes an adapter-run RR78 decision when the replay gate has failed or is incomplete
> (plan 6.2). Pair (`play_pair`): "private history" (A3 item 2 as replaced by A5, A3 item 6's Ox clause); "control
> refusal: <guard>" for a refused required control action (plan 6.2); a map refusal carries the map's own message
> unchanged. Cell:
> "outside horizon" for a requested cell outside the horizon (pair status unaffected). Any other reason string the
> stage 2a reference defines (for example "no legal play", "phase <name>") stands as the reference writes it. The
> reason string for an unreconstructable public preview or action (A4 item 6: the pair is kept as missing) is not
> frozen here.

### 13. K2's T\*: AGREE
Plan 4.1: "each trigger and its choice see only the state at the decision point", and every pick is a decision point.
A picked Planet raises a level, and T\*'s first tie-break is the level, so recomputing at each pick is the literal
reading. The reference does the same (`_ref_pick`, K2).

### 14. K9 / L_S ties: AGREE
This is plan 4.2's sentence. The K9 row's "the first L_S card" is read through 4.2's explicit ordering. The reference
uses L_S list order on the outside and displayed order on the inside.

### 15. Worker file denial: DISAGREE
A6's "open, listdir and scandir" is narrower than the test the build must pass. That test also covers `os.open`, gzip,
pathlib, io, bytes paths, symlinks, `..` and relative paths. A6 also does not name the roots. Plan 6.2 and A4 item 9 deny
"the source files". The dispatcher's units file (B6 UNITS.json) holds the copy, the deal and the firing key, which A4 item
9 says must stay within the dispatcher, but nothing names that file as a denied root. I grepped the modules a worker
imports (`round32_rr_bare`, `round32_p2_map`, `round32_rules`, `round24_clear`, `joker_order_rule`, `rust_score`). The
only file read is `round32_rules.py:76`, which reads `centers.json` from the jackdaw package data, outside every root
below. Replacement:

> 15. **Worker file denial** (plan 6.2, A4 item 9). Each scoring worker installs the denial before it reads stdin. It
> refuses with PermissionError every open (builtin and `io.open`, `os.open`, and through them gzip and pathlib) and
> every listing (`os.listdir`, `os.scandir`, and through them `os.walk`, glob and pathlib iteration) of a path that,
> after resolving symlinks, `..` and relative parts, lies under a denied root. The denied roots are at least the
> Phase 1 capture store, the replay fixtures, the archive and Phase 1 result files the dispatcher joins, and the
> dispatcher's own units file, allocation log and output folder. The denial guards against accidental reads by the
> project's own code. It is not a sandbox, and the descriptor allowlist (A4 item 9) remains the primary barrier.

### 16. Null-rule identity: DISAGREE
The test header binds the null rule as "rule and candidate None", and it says why: "A candidate equal to the recorded
action would make the treatment attempt it twice (plan 6.2 first bullet)". A6's "replacing the candidate by the
recorded first decision" says the reverse. For an add-then-attempt rule, reading A6 literally gives a treatment that is
not the control. The rule keying (K12's direct exit, the opened-pack replacement) must also be off. This is a test
property and changes no score. Its text should still match the binding. Replacement:

> 16. **Null-rule identity (Q1).** The brief's "candidate replaced by the recorded first decision" is the null rule:
> rule and candidate None. The treatment then executes no candidate action and no rule-keyed route (no K12 direct
> exit, no opened-pack replacement, no K4 use) and follows the control's route, so both arms produce identical traces,
> results, exit cash and counters for every draw, and the cash difference is 0. A candidate equal to the recorded
> action is not the null rule (the treatment would attempt that action twice).

## Open choices the list misses

### New 17. The units of the Phase 2 cap (can change a score; conflicts with a bound test)
The frozen texts put the cap in wall time:
- Plan 9 gives Phase 2 "cap 6 Mac h". In the same table Phase 1's hours are wall hours (172,118 worker-s x 1.08 / 12 =
  4.30 h). Phase 1's dispatcher charges the launch's active wall time, from the first game to now with pauses excluded
  (`round31_dispatch.py:183-191`, used by `round32_dispatch.py`).
- A4 item 8: "charge the full elapsed time to the existing cap". Its forecast is in wall seconds (item 4 above).
- Plan 6.6's rough price, "perhaps 100-500 core-seconds per state at D = 256, so D will likely land at 64 or 128", holds
  only if the 6 h are wall hours on the Mac's workers. As core-hours, even D = 32 would not fit.

The stage 2a test binds the other reading. Header B6 writes "one row per worker process" with `active_seconds` and says
"the ledger's active seconds count against S across runs". In
`test_q8_cap_kills_in_flight_work_and_resume_reruns_only_unfinished_units` (lines 2240-2258), the second launch runs two
cheap units on two workers in parallel. The third launch gets `cap = 0.99 x` the sum of the ledger's per-worker rows and
must spawn nothing. Under a wall charge, the charged time is about one unit shorter than that sum: with t the cheap
unit's time and cap1 = t + 6, the wall charge is about 2t + 6, against a cap of 0.99 x (3t + 6) = 2.97t + 5.94. The
third launch would then have budget left, and the assertion would fail.

With W workers, summed rows charge about W x wall. If summed rows are charged against a 6 h cap while D is chosen on a
wall forecast, the run stops at about 1/W of its budget. Every unfinished unit becomes missing under 6.5's bounds, and
the rules end unresolved. The plan text is explicit on wall time, so wall time is the faithful reading, and the test has
to follow it. Proposed text:

> 17. **Cap units** (plan 9 "Phase 2: cap 6 Mac h"; plan 6.6; A4 item 8). The Phase 2 hard cap, the remaining cap that
> `choose_D` compares with 0.8 x the forecast, and the 1.5 x forecast stop are in launch active wall seconds, as
> Phase 1 charges them: each Phase 2 launch's elapsed time from its first worker spawn to its last worker's end,
> excluding time paused on battery, summed over every Phase 2 launch on the host, the timing batch included. Per-worker
> active seconds are recorded for the timing receipt and as diagnostics and are never summed against the cap. A run
> stops when the run-mode launches' charged time reaches 1.5 x the logged forecast, or when the charged total reaches
> the hard cap, whichever comes first.

Consequences either way:
- **If 17 is frozen as written** (my recommendation), the tests-only child must change the third-launch assertion of the
  kill test, and the header's B6 ledger sentence, to the launch wall charge before the build starts. The build may not
  edit an assertion, so this has to happen in the test file first.
- **If the council freezes summed worker seconds instead**, `choose_D` must compare a forecast in the same unit (summed
  worker seconds, without A4 item 8's division by W and elapsed factor). A4 item 8's formula, which is frozen, then
  needs its own amendment.

Non-blocking: the run should use the timing receipt's worker count, because the forecast divides by the planned count.
If the count changes, the coordinator should log that and consider a new timing batch. This is not proposed as
amendment text.

### New 18. The timing set and the forecast count against `prepare` (moves D)
A4 item 8 times "the first 20" work units and multiplies by "the allocated work-unit count". It does not say whether an
anchor that fails `prepare` ("reconstruction gap", "unsupported", "private history") counts. Timing such a unit costs
nothing and would pull the mean down. The bound interfaces already imply an answer: UNITS.json carries a public state
and descriptor, so it holds prepared units only, while `choose_D` counts `work_units(allocation)`, which includes every
unit. That pairing is also the conservative one: a higher forecast means a lower D and less risk of a capped run.
Proposed text:

> 18. **Timing set and forecast count** (A4 item 8). `prepare` runs on every allocated anchor before timing. The timing
> batch is the first 20 work units, in A4 item 8's order, whose anchor passes `prepare` (all if fewer). The forecast's
> allocated work-unit count counts every allocated work unit, whether or not its anchor passes `prepare`. Units that
> fail `prepare` are logged with their reason and kept as missing under 6.5.

### New 19. "Legal and affordable" for the treatment's recorded first decision (can change a trace)
Plan 6.2 and A4 item 1 let the treatment attempt the recorded first decision "if that action remains legal and
affordable". Plan 4.2 defines "affordable" as cost <= cash, but the engine accepts a buy into Credit Card debt
(`bankrupt_at`). The facts note counts 162 games with a non-default `bankrupt_at`, and says the choice "can change a
later buy". The reference uses the engine check alone (`_ref_qualifying`: `g.check(a) is None`). Engine legality is
the reading under which the arms "differ only by the rule's action": the baseline itself bought under the engine's
rule, and the control replays it under that rule. Under 4.2's cost <= cash, a null-rule treatment would skip a debt
purchase that the control replays, and Q1's identity would break. The facts note's ruling that S32 uses 4.2 as written
is not affected. Proposed text:

> 19. **Affordability of the recorded first decision** (plan 6.2 first bullet, A4 item 1). For the treatment's attempt
> of the recorded first decision, "legal and affordable" means the engine accepts the action (`Game.check`, which
> applies `bankrupt_at`). Plan 4.2's "affordable" (cost <= cash) governs rule triggers, rule choices and S32. RR78's
> own affordability and $25 checks are unchanged.

## Verdict

A6: DISAGREE (items 12, 15, 16; missing items 17, 18, 19)
