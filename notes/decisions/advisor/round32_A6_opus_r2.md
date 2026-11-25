# Round 32 A6 v2: Opus seat, council round 2 (25 Nov 2026)

Seat: Opus 5.5 (high), read-only. Brief: `round32/A6_council_brief_r2.md` (and round 1's `A6_council_brief.md`). Draft
judged: `round32/amendment_A6.md` v2 (head `6235ddeb6`). Read: both round 1 seat files; plan v4 sections 4.2-4.3,
6.2, 6.4-6.6, 9 and 10; A3 item 6 (`amendment_A3.md:155-162`); A4 items 2, 8 and 9; A5 v3 FROZEN (its adopted v2 scoring paragraph, which
option (ii) and the freeze leave unchanged); the stage
2a test header (B1-B6, Readings), its Ox reference (`tests/test_round32_p2_stage2a.py:599`) and the Q8 kill/resume
test (`:2218-2258`) and its Q5 `u_t` test (`:1274-1279`); `scripts/round32_rules.py:266-270`;
`scripts/round31_dispatch.py:183-196`; the pinned engine (jackdaw `cb107f4`,
`~/personal_projects/jackdaw-wt/score-api-023`) `blind.rs:260-333`, `round.rs:44-53`, `joker/batch_d.rs:265-288`, `flow.rs:95-115`, `game.rs:264-300`.

No game was played, no test was run, no Phase 1 record, fixture or result file was opened, and no Phase 2 score was
computed.

## Summary

| Item | Source in v2 | Verdict |
|---|---|---|
| 3 Shrink search | Sol r1 | AGREE |
| 7 Horizon play | Sol r1 | AGREE |
| 11 The Ox | Sol r1 | AGREE |
| 12 Reason strings | join | AGREE |
| 15 Worker denial | join | AGREE (editorial note) |
| 16 Null rule | Opus r1 | AGREE |
| 17 Cap units | join | AGREE |
| 18 Timing set (conflict) | Opus r1 + Sol receipt | AGREE with v2's choice (Opus text) |
| 19 Recorded-decision affordability | Opus r1 | AGREE |
| 20 Resume binding | Sol r1 | AGREE |
| 21 Blind progression | Sol r1 | AGREE |
| 22 Known absence vs unknown | Sol r1 | AGREE (note: the bound Q5 test already settles face-down cards) |

No join made two items inconsistent. One possible cross-item reading (22 against 9) is already closed by a bound test. The test follow-ups the
frozen items force are listed at the end; they are not amendment text.

## Items

### 3. AGREE
Sol's positivity clause closes a real hole: `allocate` can return an empty allocation, whose forecast of 0 "fits" and
would turn a shortfall into a nominal run. "At least one selected scoring work unit" with item 18's count (every
allocated unit, prepared or not) is consistent. Searching 599 down to 1 and taking the first fit gives A4 item 8's
"largest common integer cap", and matches the test's Q8 reading.

### 7. AGREE
Plan 6.4, A5 ("stop both arms of that draw and retain its full draw weight as missing") and B1 (an unsupported pair
gives every cell of both arms "unsupported") say the same thing. The stop at the last `round_eval` before CashOut is
B2. Consistent with item 21 (game over on a valid path is a failed reach-and-clear, a relabel is unsupported).

### 11. AGREE
A3 item 6 says "an *active* Ox blind". I checked that the engine makes a disabled Ox inert: `debuff_hand` returns
false at `if b.disabled` (`blind.rs:269`) before the Ox clause (`blind.rs:324-331`). A recursive grep of the whole
pinned checkout (`cb107f4`, Rust and Python) finds `most_played_poker_hand` read only there; the other hits are the
state field, its default, the snapshot export/import and the Boss-end write (`round.rs:46-53`, from the public
`played` counts, which is why a simulated Boss end makes it exact). Among the worker-side project modules only
`round32_p2_map.py` touches it, to reconstruct it at rebuild (`:42-46`, `:251`, `:298`, `:431`); `round24_clear`,
`rust_score`, `round32_rr_bare`, `round32_rules` and `joker_order_rule` do not. At the pin, Chicot's `SettingBlind`
handler (`batch_d.rs:269-288`, called from `flow.rs:111-114` inside the blind's setup) queues the disable as an event,
and the step runs events until the game waits for input (`game.rs:300`), so the Ox is disabled before the first hand
decision. A draw whose Ox is disabled at SelectBlind therefore cannot depend on the value, and scoring it is faithful,
not a loosening. P32 sells nothing and no roster rule sells during a blind, so no Ox is
disabled mid-blind after the value was used. The fail-closed clause for an unestablishable enabled status never fires
in a modeled state and costs nothing. The test reference checks the scheduled key before SelectBlind (`:599`); it has
to move to the active blind (see "Test follow-ups").

### 12. AGREE
Opus's list matches B1 (pair: the map's own message), B6 (`prepare`: "reconstruction gap", "unsupported", "private
history") and stage 1's checker. Sol's last sentence (disposition before label) only orders the work. The two are
compatible. Non-blocking: item 21's relabel stop and item 22's unknown-target stop are new pair stops with no named
string; the catch-all covers only strings "the stage 2a reference defines". No score depends on them, so the builder
may name them; the table should list them.

### 15. AGREE
Sol's sentence fits B6: workers are separate processes started from `worker_argv`, reading stdin and writing stdout,
so "no inherited handles" means the spawn closes the dispatcher's other descriptors (subprocess's default
`close_fds=True`). Editorial, non-blocking: in v2 the numbered heading "15. **Worker file denial**" sits inside the
quote after Sol's sentence. Put Sol's sentence after Opus's paragraph so the item reads as one text.

### 16. AGREE
Sol AGREEd v1 in round 1 with reasoning ("each taking the recorded decision once through the control route") that is
the same as this text; it now also matches the test header's Q1 reading.

### 17. AGREE
Plan 9 ("terminates in-flight work at the earlier of the hard cap and 1.5 x the revised forecast"; "retries
included") and Phase 1's charge (`round31_dispatch.py:183-191`, active seconds from the first game, pauses excluded)
are what the joined text says. Sol's two sentences repeat Opus's diagnostics clause and add the missing-unit rule
(plan 6.5); no conflict. "A run stops" is read with plan 9's "terminates in-flight work", which stands unamended.
Time spent in `prepare` before the first spawn is outside a launch under this text, as Phase 1's pre-game setup was;
log it beside the ledger.

### 18. AGREE with v2's choice (Opus text, Sol's receipt sentences)
The conflict, judged on the merits:
- Faithfulness. Plan 6.6 times "the first 20 distinct *states*"; an anchor that fails `prepare` has no state to time.
  Timing the first 20 passing units in A4 item 8's order keeps A4's order and its frozen hash sampling among the units
  that can be timed. Sol's zero-second slot keeps the literal list but records a measurement that never happened.
- Cap risk. A refused unit costs about 0 in scoring as well, so Sol's forecast is unbiased, and v2's overstates the
  total by N / N_passing. The overstatement can only lower D or shrink the allocation, never raise the chance of a
  capped run that leaves allocated units missing. With the roster's rules all shop-anchored (no opened-pack rule in
  `ROSTER`), refusals should be a small share (inferred; no Phase 1 count was read), so the cost of the safe side is
  small.
- Precision. v2 always times up to 20 real units; Sol's batch could hold few real timings.
- Bound interfaces. B6 already binds v2's reading: UNITS.json carries `public` and `descriptor`, so it holds prepared
  units only, timing "plays the first 20" of it, and `choose_D` counts `work_units(allocation)`, every allocated unit.
  Sol's reading would need a receipt entry for a unit no worker ran.

Non-blocking wording: in the joined receipt sentence, "for that list" refers to Sol's timing list; read it as "for the
timing batch".

### 19. AGREE
Unchanged from round 1. Sol has not judged it yet.

### 20. AGREE
Plan 10 says "An `isolation_state` assert stops Phase 2" and that a resume under changed inputs refuses; plan 9 says
no cap rises without a reviewed amendment. The binding is that text applied to Phase 2. It conflicts with the Q8
kill/resume test, which changes a unit's descriptor, the cap and the unit list between launches on the same OUT (see
"Test follow-ups").

### 21. AGREE
Plan 6.4's relabel clause made checkable. No roster rule can move the ante (K11 excludes Hieroglyph and Petroglyph,
plan 4.2), so it should never fire; the check costs nothing and stops a repeated cell string from counting as a clear.

### 22. AGREE (note)
Sol's text is right on known absence vs unknown, and on K7's per-pick refit (it matches item 13). One reading could
collide with item 9: a face-down hand card (The House, The Wheel, The Mark, The Fish) at K4's try, whose face "could
change the selected action", treated as an unknown fact, so the draw becomes unsupported. The bound texts already
close that reading. Plan 4.3 K4 says "try U_T once on visible targets". The bound Q5 test checks `u_t` against U_T
"with A1 ... face-down cards never targeted", including a hand with a face-down card (`:1274-1279`), and expects a
tuple or None there, not a refusal. `round32_rules.resolve` defines U_T on "the row's visible dealt hand" (`:268`). A
face-down card's face is therefore not a required public targeting fact: the choice is among face-up cards, and K4
keeps the Tarot unused when no face-up legal preferred tuple exists (a pack pick skips). No text change is needed; the
builder should read item 22 with Q5.

## Test follow-ups (not amendment text; non-blocking, but needed before the build)

The build may not edit an assertion, so the tests-only child changes these, and shows them red, before stage 2a's
build starts:
- Item 11: the Ox reference (`:599`) checks the active blind after SelectBlind, not the scheduled key; add a
  disabled-Ox case.
- Item 17: B6's "The ledger's active seconds count against S across runs" and the Q8 kill test's third launch
  (`cap=spent * 0.99` over summed per-worker rows, after a two-worker launch) move to the launch wall charge.
- Item 20: the Q8 resume test's second and third launches change a descriptor, the cap and the unit list on the same
  OUT; under item 20 they must be refused, or the test must keep the binding fixed across launches.
- Items 2 and 5 (AGREED, Sol r1 notes): an equality case for the cap test; the K1 reference takes BuyAndUse first.
- Items 21 and 22: a cell-sequence check in the horizon reference, and a three-way (choice, known absence, unknown)
  result behind B4's `u_t`, keeping Q5's face-down case a choice or known absence.

Recommend one sentence in v3's Status naming these follow-ups.

A6: AGREE
