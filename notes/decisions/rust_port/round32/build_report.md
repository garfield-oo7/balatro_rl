# Round 32 Phase 1 build report

Branch `t3/round32-build`, from `round32` at `fce05df88`; head is the commit that adds this report (the branch tip). Brief: `build_brief.md`. Spec: `../round32_plan.md` (v4,
FROZEN). Built on the Linux box; no Mac access, no training, and no games outside the frozen lists. Times are SGT.

## What was built

| Item | Files | Commit |
|---|---|---|
| 1. Admission and route S | `scripts/rust_scripted_shop.py` (`ROUND32_*`, `round32_admits`, `check_round32_deal`), `tests/test_ao_rule.py` (route constants scanned) | `04995a398` |
| 2. Capture | `scripts/round32_capture.py`; `capture=None` hooks in `rust_scripted_shop._play_seed`; panel side files in `scripts/rust_shop_panel.py` | `04995a398` |
| 4. Checker | `scripts/round32_check.py` (archive replay, on/off, coverage) | `a62ebb411` |
| 3. Panel and dispatcher | `scripts/round32_dispatch.py` (caps, resume binding, identity mode, launchers, prefix acceptance) | `2132887a6`, `aaf4307d1` |
| 5. Rules | `scripts/round32_rules.py` (T\*, preferred targets, fits, U_T, K1-K13, the walk, the K13 label, Phase 1 numbers, mask classes, readouts) | `b1ef053c2` |
| 6. Tests | `tests/test_round32.py`, `tests/test_round32_dispatch.py`, `tests/test_round32_rules.py` | with each item |

### 1. Admission and route S
- `ROUND32_ARMS = ("LHF2RR78AOa4",)` (AO2-era arm with the reorder: `test_ao_rule` scans the new route constants and
  passes). Route S admits a copy-deal only when the `ROUND32_ADMISSION` environment names route S, the `sample` list
  and its sha256 pin, the deal is in 980000-980999, and the (copy, deal) pair is in `sample.tsv`. The three list pins
  (`sample`, `identity30`, `rr78_replay20`) are checked on every read.
- Under the admission, anything else is refused (`Round32ReservedDeal`), including the reserved ranges, and a second
  admission (Round 29, 30 or 31 environment set at the same time) is refused. Without the admission, the Round 29
  refusal of 980000-980999 stands unchanged.

### 2. Capture
- Hooks are `capture=None` by default; every hook runs inside `_captured`, which asserts `isolation_state(rw)` is
  unchanged around the call (read neutrality). The capture module calls only `Game.to_dict`, `state_hash` and
  `consumable_target_info`; an AST test fails if it calls `check`, `preview_play`, `step`, `clone` or any `debug_*`.
- Kinds (a) network shop and pack decisions, (b) RR78 post-reroll shelves, (c) post-scripted exits, keyed
  (copy, deal, step, order, kind), each with its boundary hash (trace post-hash of step s-1, or the reset hash at s=0).
- Each record is split into a public part (the plan section 2 allowlist) and a hidden part, reassembling losslessly to
  the boundary hash; deck and discard are public as sorted multisets with the order hidden; per-round targets are public
  only while their joker is held. Parts are deduplicated within a game (content-addressed blobs).
- R's pairs are read from `q_fired` after `fire_rr` returns (scalar fields only); no rule module was changed.
- Private replay fixtures for the `rr78_replay20.tsv` anchors: the lossless pre-firing snapshot, its hash and the
  helper trace with each step's post-hash.
- Offer fates per offer (bought, opened, redeemed, picked, rerolled away, left at exit, not picked, unknown).
- The panel writes the parts before the line and binds them in the line (`round32.parts`: file, sha256, bytes); resume
  refuses a mismatched capture flag or a missing part. The scorer loader `load_public` refuses any non-public part.

### 3. Dispatcher
- Production order is `sample.tsv` run order as one block; identity mode runs the `identity30.tsv` games capture off,
  then capture on (a barrier between cells), with `--walk` to pick games by walk index for the smoke.
- Caps: a host-time ledger per machine (`deadline = min(hard, 1.5 x forecast) - prior active`, hard 6 h Mac, 22 h
  Linux), the 1 GB disk cap (checked every 30 s; closing dispatch terminates in-flight games), and an archive mismatch
  closes the pass. Resume binds mode, head, capture cells, model pins, arm, list pins and platform.
- Launchers: Linux as a `systemd-run --user` unit with an exit file; Mac as the detached `caffeinate` script with
  `pmset` power-pause accounting and an exit marker (Round 31's pattern; not run, no Mac access).
- Prefix acceptance (3.1): the census of arrivals first, then the longest complete-deal prefix, weights 1000/k.

### 4. Checker
- (a) Archive replay against the Round 29 world: identity with `round29_check.want_identity`, the model pin, then
  `round31_check`'s trace, AO, end-to-end and termination comparators, with the route records stripped from both sides.
- (b) On/off: flags off/on, the reset hash, the trace, and every field except `seconds`, `round32` and `file` after
  the shop25 timing strip.
- (c) Coverage (plan 5(c)): decisions, offer ids, shelves, packs, reconciliation, the hidden split (lossless at the
  boundary hash), boundary hashes, firings, and fixtures against the trace.

### 5. Rules
- Pure functions of the public state: T\*, preferred rank and suit, the straight window, fits T\*, U_T over the
  engine-legal tuples (`legal_tuples` from the recorded `card_mask`, `consumable_target_info` and forced card), L_T,
  L_S, L_V.
- Triggers K1-K13: purchase and open rules at shop points of every kind, opened-pack rules at kind (a) pack decisions,
  K12 at the network's own shop actions.
- The qualifying walk (4.1): last legal selection per offer, unknown state or fate supersedes to "possible", certain
  and possible bounds, the K13 retrospective free-slot label.
- Phase 1: the D2 conversion table recomputed from the archive (`round30_check.world()`), E_max within the horizon and
  over all later cells, appearance (copies, deals), recurrence, the winner ledger, W_1 and the statuses; mask classes
  from reads; the 3.4 readouts.

## Tests

`notes/minimum_tests.md` item 1 (unit tests of the changed files) on Linux, `nice -n 10`, 4 cores, Python
`py-rust023`. Item 5 (`tests/test_ao_rule.py`) is in the set.

- Baseline before any change (`fce05df88`): 289 passed, 3 skipped (748 s) over `test_ao_rule`, `test_round31`,
  `test_round31_check`, `test_round31_dispatch`, `test_round30`, `test_rs_shop_panel`.
- Full set at `b1ef053c2` (those six files plus `test_round32`, `test_round32_dispatch`, `test_round32_rules`):
  362 passed, 1 failed, 3 skipped (782 s; log `runs/round32_smoke/suite_b1ef053.log`). The failure was
  `test_round31.py::test_route_p_turns_hand_event_steps_on`: `route_records()` had gained a `reset_hash` key on every
  route, and the Round 31 test asserts the exact two-key dict. Fix: the key is added only under route S, so the Round
  29-31 routes keep their shape. Under route S the function returns the same three keys as before, and one identity
  pair was replayed at the fixed head (see the smoke section).
- **Final code (`b3342bdca`), all nine files: 389 passed, 3 skipped, 0 failed** (842 s, 13:58-14:12 SGT; log
  `runs/round32_smoke/suite_b3342bd.log`). 389 = the baseline's 289 + 40 + 14 + 46 new tests. The commit that adds
  this report changes no code.
- Skips: `test_round31_check.py:331` (archive sweep, opt-in `ROUND31_SWEEP=1`) and two `test_rs_shop_panel` tests
  that need `runs/shop02_s1/final.zip`, which this checkout does not carry.
- New tests: `test_round32.py` 40 (admission, read neutrality, on/off identity on the fixture game with RR78 rerolls,
  trades and AO swaps, coverage with each planted defect, the lossless split, fixtures, fates, interest, the on/off
  comparator, and the rule module run on the captured fixture game through `load_game`); `test_round32_dispatch.py` 14 (order, caps, deadline, disk cap, archive mismatch, resume, launchers,
  prefix weights); `test_round32_rules.py` 46 (T\*, preferred targets, the straight window, fits, each resolver, each
  trigger, K12's threshold, the walk with unknowns, K13's label, the conversion table on synthetic outcomes and
  against Phase 0 D2 from the archive: A8 Boss 7.867, sum 12.490; exposure bounds, statuses, and the mask classes and
  legal tuples on a real engine shop and Arcana pack, with the Strength, Magician and K6 results pinned; and, for each of
  the 25 L_T and L_S keys held at an opened Arcana pack, the resolver's legal tuples equal the table's card tuples).

## Smoke (item 7)

Command (13:26 SGT, head `aaf4307d1`). After it, `102370b54` changed `route_records` and `run_job` (the Round 31 shape
fix), which the smoke exercises, so one pair was replayed at that head (below). `b3342bdca` changed only the rule
module and tests, which the smoke does not run.

```
nice -n 10 taskset -c 0-3 .../py-rust023/bin/python -u scripts/round32_dispatch.py run identity \
  --out runs/round32_smoke/identity --platform linux --workers 3 --hard-hours 22 --walk 1 4 13
```

Games from `identity30.tsv` by walk index: 1 = 980052 copy 1 (control fill), 4 = 980254 copy 1 (control fill with an
RR78 reroll, trade and AO), 13 = 980607 copy 1 (played treatment, 13 RR78 anchors, an Ante 8 Boss loss). The run
closed `complete` with exit 0 at 13:45 SGT (1,198 active seconds).

| Check | Result |
|---|---|
| Archive replay (checker a), capture off | 3 of 3 pass |
| Archive replay (checker a), capture on | 3 of 3 pass |
| On/off identity (checker b) | 3 pairs, `pass: true`, no failures |
| Coverage (checker c), all nine fields | no failure in any game |

Decision rows per game: 980052 has 34 kind (a) and 14 kind (c) rows; 980254 has 33 (a), 16 (b) and 17 (c); 980607 has
59 (a), 28 (b) and 23 (c). Offers tracked: 82, 121 and 206.

Bytes per game (gzip parts; the line is the uncompressed checkpoint line):

| Game | records | public | hidden | parts total | fixtures | line off | line on |
|---|---|---|---|---|---|---|---|
| 980052 | 11,845 | 34,047 | 17,943 | 63,835 | - | 125,728 | 126,186 |
| 980254 | 21,425 | 44,239 | 27,215 | 92,879 | - | 197,581 | 198,041 |
| 980607 | 34,968 | 62,839 | 44,146 | 141,953 | 61,200 | 261,167 | 261,783 |

The parts average 99.6 KB per game. At that rate the 1,655 games in `sample.tsv` need about 165 MB of parts, inside
the plan's 150-480 MB estimate. The uncompressed lines average 195 KB, about 323 MB before `finalize_panel.py`
compresses them. Together that is about 0.5 GB under the 1 GB cap. These three games run longer than the average
game (one reaches the Ante 8 Boss), so the projection leans high. Turning capture on adds 458-616 bytes to a line (the
`reset_hash` and `round32` part bindings).

Seconds per game (one worker each, 3 workers on 4 cores):

| Game | off | on | on / off |
|---|---|---|---|
| 980052 | 587.1 | 603.4 | +2.8% |
| 980254 | 474.3 | 436.1 | -8.1% |
| 980607 | 461.4 | 420.1 | -8.9% |
| total | 1,522.8 | 1,459.6 | -4.2% |

The machine's load average was 11-13 on 8 cores throughout, from other work, so the spread between paired games is
larger than any capture overhead. The smoke shows only that the overhead is small next to that noise. The paired
identity batch reprices it under controlled load.

**Replay at the fixed head.** 13:55-14:08 SGT, head `102370b54`, `--walk 4` (980254 copy 1, off then on, 2 workers,
`runs/round32_smoke/identity_102370b`): closed `complete`, exit 0; the archive gate passed in both cells; on/off
identity passed (1 pair); coverage had no failure in any field. The public part is byte-identical to the first smoke's.
The records part differs only in the `seconds` timing fields that RR78's evaluations carry in `rr_firings`, and is
identical without them (open point 19).

**The rules on the three captured games** (one-off read of the smoke's capture-on parts with `load_game` and the
`sample.tsv` labels; not a result, since three games of weight 1 are no panel). Every decision row has a public state
whose T\*, preferred rank and preferred suit resolve (0 missing of 224 rows); no rule evaluates to "unknown"; every
offer has a fate. Certain qualifying points per window (early, mid, late), no possible-only points:

| Game (end) | Rules with points |
|---|---|
| 980052 (A5 Boss) | K2 2/5/0, K4 0/1/0, K5 3/4/0, K7 3/2/0, K11 0/3/0 |
| 980254 (A6 Boss) | K2 4/7/0, K4 0/8/0, K5 1/5/0, K7 2/5/0, K9 1/1/0, K11 1/5/0 |
| 980607 (A8 Boss) | K1 0/1/0, K2 2/4/4, K3 1/1/0, K4 6/2/2, K5 3/4/3, K7 2/5/4, K11 2/9/6 |

K6, K8, K10, K12 and K13 have no point in these games. `phase1_table` and `readouts` ran over the three. The fixture
file of 980607 holds 13 fixtures at visits 9-21, the same visits `rr78_replay20.tsv` lists for that game.

## Open points and deviations

Each is a reading the frozen plan leaves open, or a choice the build made; none changes a frozen rule. The reviewer
should confirm or reject each.

1. **Public paths the plan does not name** (`round32_capture.EXTRA_PUBLIC`): `schema`, `phase`, `game/joker_slots`,
   `game/consumable_slots`, `game/interest_amount`. The decision rows and K1, K4 and K13 need the slot counts; the
   interest fields need `interest_amount`. Everything else not in the section 2 allowlist goes to the hidden part.
2. **U_T ties read lexicographically.** "Remaining ties by the tuple of displayed hand positions" is built as the
   smallest position tuple in lexicographic order. A tuple can then carry cards that do not serve the rule: Strength on
   the hand [K, 7, K, 2, Q] with preferred rank K has count 1 for both (4,) and (0, 4); the rule picks (0, 4), which
   also turns the first King into an Ace (`test_resolver_enhancer_strength_hanged_death`). Reading "ties" as "fewest
   cards first" would pick (4,). The frozen text was not reinterpreted.
3. **Suit Tarots** ("the preferred output suit, targets outside it"): a Star, Moon, Sun or World is usable only when its
   output suit is the preferred suit, and is otherwise **unavailable**. Targets are cards outside that suit, maximizing
   the count.
4. **Seal Spectrals** (Talisman, Deja Vu, Trance, Medium): the plan gives no U_T requirement, so the first legal tuple
   by position is taken.
5. **Death**: the engine's donor is the rightmost highlighted card, so a tuple qualifies when its right card has the
   preferred rank and its left card does not. The rightmost such donor is taken, then the lowest-rank receiver.
6. **Recurrence** has no number in the plan; built as a game with at least two qualifying points (certain: two certain
   points; possible: certain plus possible points at least two).
7. **K12** is evaluated at kind (a) rows only (the network's resolved action), not at RR78's helper steps.
8. **Kind (c) rows** record `wrapper_mask` and `net_mask` as null: the post-scripted exit has no network mask read.
   `interest_next_cashout` is recorded as "unavailable", because no read gives it without simulating.
9. **The archive reference** for checker (a) is the world game read from the checkpoint file that `sample.tsv` binds,
   checked against the bound sha256, rather than a fresh `round30_check.world()` call. The rules' conversion table does
   use `world()`.
10. **Coverage failures** are written per game (`<cell>/coverage/<agent>_<deal>.json`) and do not stop the pass
    (plan 10: "a coverage failure stops that field"); only an archive or identity mismatch closes dispatch.
11. **The identity batch runs capture off, then capture on**, with a barrier between the cells, so the paired games never
    play at the same time.
12. **The disk cap** counts every output under the run folder, crash captures included, checked every 30 s.
13. **The smoke has its own host-time ledger** (`runs/round32_smoke/round32_host_time.jsonl`), so its active time does
    not count against the production deadline. Plan 9 says timing work counts against its phase's cap; the
    coordinator decides whether to fold the smoke's seconds into Phase 1's ledger.
14. **Mask classes confirmed on a real shop** (`test_mask_classes_on_a_fixture_shop`): a held Magician has no shop-phase
    table entry and type 11 is off in the shop's type mask (engine-illegal there), as Phase 0 expected; BuyAndUse
    (type 22) is engine-legal for a Planet on the shelf but absent from the table (legal but absent); swaps right are
    wrapper-masked; a swap left of the leftmost joker is engine-illegal. At an opened Arcana pack, the resolver's legal
    tuples equal the engine table's card tuples for every targeted card (`test_legal_tuples_match_the_engine_table_at_an_arcana_pack`).
    Checked for all 25 L_T and L_S keys, this found one build bug, now fixed: the engine reports Aura as untargeted
    (`consumable_target_info` gives needs False), while the project's table (`compat_env` AURA_EXPAND) offers it on each
    hand card without an edition. `legal_tuples` returned only the untargeted tuple, so `resolve` would have called
    Aura "untargeted" and skipped its preferred-rank requirement. It now returns the table's tuples for Aura.
15. **The Mac launcher was not run** (no Mac access in this build); only its script text is tested.
16. **Smoke timings are noisy and biased**: the Linux box's load average was 11-13 on 8 cores during the smoke. Part of
    that load was this build's own test suite on cores 4-7, which ran through the whole capture-on cell and only the
    last minutes of the capture-off cell; the smoke itself was pinned to cores 0-3. The on/off seconds are therefore not
    an overhead measurement; the paired identity batch reprices it.
17. **Hanged Man takes as many cards as allowed**: among tuples of cards outside the preferred rank, the resolver
    prefers more cards first, then the lowest ranks. The plan says only "eligible cards outside the preferred rank,
    lowest ranks first".
18. **Aura also requires a card with no edition**, because the table offers Aura only on unedited cards (see 14).
19. **The records part is not byte-reproducible**: `rr_firings[].evals[].eval.seconds` (wall-clock time of each RR78
    evaluation, read from `q_fired`) changes between runs, so its sha256 does too. The on/off comparator compares the
    lines, not the parts, so identity is not affected. If the reviewer wants reproducible parts, the capture can drop
    `seconds` from the firing records.

## Fix A (code review r1: capture, checker, dispatch)

Branch `t3/round32-fix-a` from `t3/round32-build` at `eabbfa947`. Brief: `fix_brief_A.md` on `round32`. Review:
`advisor/round32_code_review_sol_r1.md`. Fix B owns `scripts/round32_rules.py`; this branch does not edit it.

### Contract for fix B (fixed first, so the rule module can read it)

**Coverage fields** (`round32_check.COVERAGE_FIELDS`): `decisions`, `offer_ids`, `shelves`, `packs`, `reconcile`,
`hidden`, `boundary`, `firings`, `fixtures`, plus two new ones: `masks` (type, entity and card masks, targeting facts
and the base, wrapper and network masks of every row, checked against the table and the resolved actions) and `values`
(cash, slots, held counts, interest inputs and the next-blind ordinal and cell, checked against the reassembled state
and the archived blind progression). A failing field is blocked for that game; the game keeps its design weight.

**The prefix file** `OUT/prefix.json` (written by `round32_dispatch.py prefix OUT`; schema `round32-prefix-v1`), read
with `round32_check.read_prefix(path)`, which validates it and returns game keys as `(copy, deal)` tuples:

```
{"schema": "round32-prefix-v1", "out": "<OUT>",
 "run": {"status": "complete" | "capped" | "incomplete", "closed": ..., "ledger_sha256": ...},
 "fields": {"<field>": {"census_complete": bool,
                        "census_missing": [[copy, deal], ...],      # arrivals not accepted or failing the field
                        "k": int | null,                            # complete-deal prefix of the 500 deals
                        "prefix_deals": [deal, ...],                # those deals in hash order
                        "combined_gate": bool,                      # census complete and k > 0
                        "weights": {"copy:deal": w} | null,         # arrivals 1, prefix non-arrivals 1000 / k
                        "blocked": {"copy:deal": 1 | 2}}}}          # accepted games failing the field, design weight
```

An invalid run (an archive, reference or identity mismatch) writes no prefix file, and `read_prefix` refuses one whose
status is not readable. A capped run keeps its accepted census and prefix.

**Accepted games.** Every reader of a dispatcher OUT goes through `round32_check.accepted_games(out, cell)`, which
refuses an invalid run and re-verifies each game's line, capture parts and coverage receipt against its ledger row
(the acceptance record). It returns `{(copy, deal): {"line", "ledger", "capture_dir", "coverage"}}`; pass `line` and
`capture_dir` to `round32_rules.load_game`.

**Mask fields on decision rows** (added; the old keys stay with their old meaning for the rule module):
- `masks`: `{"base": bits, "wrapper": bits, "network": bits | "not_applicable"}`. `base` is the engine base mask read
  at that state (`CompatGymEnv.action_masks`, the table prefix: every table entry is engine-legal), `wrapper` is
  `RunWrapper.action_masks` (idle and forced-card masking), `network` is the policy mask `m` at kind (a) and
  `"not_applicable"` at kinds (b) and (c). `base_mask`, `wrapper_mask` and `net_mask` (None at kinds b and c) stay.
- `scripted_exclusions`: None, or at a row that starts or continues an RR78 firing `{"rule": "RR78", "firing", "k",
  "outcome", "next", "inel": {class: count}}` (R's ineligible classes at evaluation k, and RR78's next decision: a
  reroll, a trade or `stop:<reason>`).
- `next_blind` (ordinal 1-24 of the next blind played) and `next_cell` (`A<ante>_<Small|Big|Boss>`), checked by the
  `values` coverage field against the archived blinds stream.
