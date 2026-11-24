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
8. **Kind (c) rows** (amended in Fix A, review point 8): the network mask is not applicable at the post-scripted
   exit, so `net_mask` is null and `masks.network` is "not_applicable"; the engine base mask and the wrapper mask are
   read and kept (`masks.base`, `masks.wrapper`). `interest_next_cashout` is filled retrospectively at every point kind
   from the next recorded CashOut, and is "unavailable" only for a game that ends before one.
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
- `masks`: `{"base": bits, "base_prefix": bool, "base_read": bool, "wrapper": bits, "network": bits |
  "not_applicable"}`. `base` is the engine base mask read at that state (`CompatGymEnv.action_masks`, the table
  prefix: every table entry is engine-legal), over the table's entries; `base_prefix` is True when the read mask is
  exactly the table prefix; `base_read` is False only on a hand-made row (a test that calls `Capture._row` without the
  loop's reads, where `base` is the table prefix by construction). `wrapper` is `RunWrapper.action_masks` (idle and
  forced-card masking: held by the loop at kind a, read at kinds b and c), `network` is the policy mask `m` at kind (a)
  and `"not_applicable"` at kinds (b) and (c). `base_mask` (= `masks.base`), `wrapper_mask` (None at kinds b and c)
  and `net_mask` (None at kinds b and c) stay.
- `scripted_exclusions`: None, or at a row that starts or continues an RR78 firing `{"rule": "RR78", "firing", "k",
  "outcome", "next", "inel": {class: count}}` (R's ineligible classes at evaluation k, and RR78's next decision: a
  reroll, a trade or `stop:<reason>`).
- `next_blind` (ordinal 1-24 of the next blind played) and `next_cell` (`A<ante>_<Small|Big|Boss>`), checked by the
  `values` coverage field against the archived blinds stream.

### Item by item

Each fix has a regression test that fails at `eabbfa947` (run against that commit's scripts in a scratch copy of the
tree) and passes at this branch's head.

**B1, identity as a required, durable launch gate** (`round32_dispatch.py`).
- Certification and smoke are separate. `run identity` without `--walk` is the certification of the frozen 30 pairs;
  `--walk` is a smoke whose report says `certification: false`. An empty `--walk` selection refuses.
- The `on` cell's gate compares each game with its accepted `off` line as soon as it arrives
  (`game_checker`). A mismatch, or a missing `off` line, fails the game; dispatch closes and `OUT/invalid.json`
  persists the invalidation before the ledger row. A resume and every reader refuse the pass.
- The identity report lists the keys, pairs, failures, archive acceptance (both cells through `accepted_games`), the
  run status, and coverage per field (`{"pass": n, "fail": [keys]}`) from the `on` cell's receipts. It passes only
  with every expected pair, no failure and a valid run; it certifies only for the frozen 30 keys.
- Production requires a receipt (`make-receipt`) that names the platform, hard cap, forecast, head, models, lists,
  host ledger, charged ledgers, reprice note and identity certifications by manifest sha256 (Linux; also the Mac for
  Mac production). `receipt_failures` reopens each manifest and recomputes: a passing certification of the frozen 30
  pairs at the launch head, models and lists, `walk` null, run status complete, its start and stop lines in the bound
  host ledger.
- Tests: `test_identity_pairs_are_compared_as_each_on_record_arrives`,
  `test_an_empty_or_partial_identity_report_never_certifies`, `test_the_receipt_binds_a_reopened_certification`,
  `test_a_certification_is_refused_when_it_is_not_the_frozen_run`, `test_jobs_in_run_order_census_first_and_identity_pairs`.

**B2, the public allowlist at write and read** (`round32_capture.py`, `round32_check.py`).
- The five `EXTRA_PUBLIC` paths are hidden. The rows keep `phase`, `joker_slots`, `consumable_slots`,
  `interest_amount` and the interest fields; each part file keeps its schema tag.
- `PUBLIC_TYPES` is the frozen schema; `public_schema_failures` checks only-allowlisted paths, the sorted deck and
  discard, the held-joker condition of the four per-round targets, and (readers) types and card sort_ids.
- At write the capture refuses a structurally invalid public record: the row's public part is left empty, the
  snapshot goes whole to the hidden part, and the row carries `public_schema_failures`. At read `load_public` refuses a
  file whose blob hashes or any expanded record fail. Coverage field `hidden` checks the schema, blob hashes of both
  parts, the partition (no allowlisted path in the hidden tree, held-joker targets) and the order permutations.
- The review's probe (the `rng` object moved public, reference hash updated) now fails coverage field `hidden`, and
  `load_public` refuses the file.
- Tests: `test_public_part_holds_only_allowlisted_paths`, `test_public_schema_refuses_a_record_outside_the_frozen_schema`
  (6 cases), `test_load_public_refuses_a_part_that_moves_hidden_data_public`,
  `test_the_write_boundary_enforces_structure_and_the_readers_enforce_types`, coverage case `_rng_public`.

**B3, coverage reconciles what Phase 1 uses** (`round32_check.py`).
- Two fields are new: `masks` and `values` (see the contract above).
- Coverage never raises. An unreadable capture (missing part, other bytes, bad gzip) fails every field
  (`CaptureUnreadable`); each field's check runs under its own guard, so malformed or missing data fails that field
  and the game keeps its weight. The maps a game needs (trace hashes, trace indexes, expanded states) are built once
  per game (should-fix 2).
- What each field now reconciles, beyond the build: `decisions` checks record counts, keys and order, resolved and
  proposed descriptors against the table, and each action's type and key against its event; `offer_ids` checks target
  cards' sort_ids; `shelves` checks each shelf row against the shelf of its decision row's state; `packs` checks every
  row (pack present or absent, contents, kind, picks, return phase); `reconcile` checks that each shown offer has a
  fate record whose points are the rows that show it, whose last event is its fate, and whose events each match an
  executed action and the shelf, and that no row shows it after its fate; `firings` checks the evaluation count, each
  payload against its rr_log row, R pair rows against `preflight_attempts`, links to decision rows and their
  `scripted_exclusions`, and the helper range (consecutive steps from the firing step, reroll count, trace);
  `fixtures` checks one fixture per visit, its game, its firing, and its helper trace equal to the firing's complete
  helper sequence.
- The review's five mutations and a missing referenced record now fail: tests `_drop_helpers`, `_zero_type_masks`,
  `_empty_shelves`, `_all_bought`, `_rng_public`, `_empty_rr_payloads` in `test_coverage_catches_each_planted_defect`
  (25 cases), `test_malformed_or_missing_capture_data_is_a_coverage_failure_not_a_crash` (5 cases),
  `test_an_unreadable_capture_fails_every_coverage_field`.

**B4, quarantine and coverage attached to the accepted run** (`round32_dispatch.py`, `round32_check.py`).
- Workers play into `<cell>/staged/<attempt>/`. Only a passing game is published to `ckpt/`, `capture/` and
  `coverage/`, and its ledger row (sha256 of the line, each part and the coverage receipt) is the acceptance record.
- `round32_check.accepted_games` is the one accessor. It refuses an invalid run and re-verifies every bound file and
  the receipt's line hash. The resume, the identity report, the prefix report and the checker's command line use it
  (`--raw` for an ad-hoc folder).
- `run_status` is "invalid" (archive, reference or identity mismatch: `invalid.json` or a failed row), "capped"
  (deadline or disk cut-off), "complete" or "incomplete". A capped run stays readable.
- The gate returns at once on an archive mismatch, with no coverage. A refused archive reference (`SystemExit` from
  the bound-file check) is an archive failure, never a dispatcher crash. A coverage defect is a field failure and the
  game is accepted.
- Tests: `test_a_passing_game_is_published_with_its_acceptance_record`, `test_accepted_games_reverifies_every_bound_file`
  (5 cases), `test_an_archive_failure_returns_at_once_and_invalidates_the_pass`,
  `test_a_refused_archive_reference_is_an_archive_failure_not_a_crash`, `test_a_coverage_failure_is_accepted_and_kept_apart`,
  `test_an_unreadable_capture_is_a_coverage_failure_of_every_field`, `test_resume_refuses_another_binding_or_a_failed_pass`.

**B5, budget bound to the run, and census-first dispatch** (`round32_dispatch.py`).
- One host ledger per machine, `~/personal_projects/balatro_rl/runs/round32_phase1/host_ledger.jsonl` (the default,
  bound in `launch.json` and the receipt). Each run writes a start line before its first game, a heartbeat of active
  seconds every 60 s, and a stop line at exit. A start without a stop refuses the next launch until `settle` charges it
  (last heartbeat plus one interval, or wall time to the newest output file). `charge` imports an earlier ledger once.
- Limits are finite and positive, the hard cap is at most the plan's, and the forecast is at most the cap: the review's
  23 h Linux receipt refuses.
- The disk cap counts every output the ledger names on the host, with its launcher log, exit marker and pmset text,
  and the ledger itself. Dispatch closes at `1 GB - 16 MB x workers`, and the disk is measured again before a game is
  accepted, so a game finishing over the cut-off is "disk_cap", not accepted.
- Production runs two cells, `census` (rows 1-341) and `rest`, with a barrier. A capped exit keeps the census and its
  prefix weights.
- `prefix OUT` writes `OUT/prefix.json`, read by `round32_check.read_prefix` (contract above). Each field carries
  `prefix_deals`, `combined_gate` and `blocked` (accepted games failing that field, with their design weight).
- Resume binds the walk, the host ledger and the receipt sha256 as well as the build's binding.
- Tests: `test_limits_are_finite_positive_and_the_forecast_within_the_cap` (12 cases),
  `test_host_ledger_charges_every_run_smoke_and_settlement`, `test_charge_imports_an_earlier_ledger_once`,
  `test_an_unaccounted_retry_refuses_the_launch`, `test_a_game_over_the_cut_off_is_not_accepted_between_samples`,
  `test_disk_cap_closes_dispatch_and_terminates_in_flight_games`, `test_census_first_no_rest_game_starts_before_the_census_passed`,
  `test_a_capped_exit_after_the_census_keeps_the_census`, `test_heartbeats_record_active_time`,
  `test_the_prefix_file_round_trips_through_the_reader`, `test_run_charges_the_host_ledger_and_skips_accepted_games_on_resume`,
  `test_stored_paths_are_home_relative_so_a_copied_certification_is_found`.

**B7, capture side** (`round32_capture.py`, `rust_scripted_shop.py`).
- The play loop binds two mask reads to the capture after reset: `rw.env.action_masks` (the engine base mask that AO
  and RR78 use) and `env.action_masks` (the wrapper mask the loop uses). Each call runs inside the hook's isolation
  assert. Every wrapper in the production stack (`CrashCaptureWrapper`, `ShopActionsWrapper`, `HandSummaryWrapper`)
  only forwards `action_masks`, and `RunWrapper.action_masks` masks idle types and the Bell's forced card from reads.
- `masks` holds the three layers apart; `scripted_exclusions` holds R's ineligible classes and RR78's next decision at
  each evaluation's row.
- Tests: `test_mask_layers_are_separate_read_facts` (swaps are base-legal and wrapper-masked; network "not_applicable"
  at kinds b and c), `test_scripted_exclusions_are_recorded_apart_from_the_masks`, and the on/off identity test, which
  passes with the reads bound.

**Review point 14** (engine-backed PickPackCard legality and identity), in `tests/test_round32.py`:
`test_pick_pack_card_legality_and_identity_on_the_engine`. At a real opened Arcana pack, each PickPackCard entry is on
in the recorded type and entity masks and within the engine's selection bounds. Strength's descriptor resolves the
pack card and the target cards to their sort_ids, and executing it raises exactly those cards' ranks.

**Review points 8, 10, 12, 13, 19 and should-fix 1-3.** Point 8: open point 8 above is amended (base and wrapper masks
kept at kind c; the interest wording). Point 10: B1, B3 and B4. Point 12: B5's disk. Point 13: the build smoke's two
runs (1,985.5 active seconds) are charged in the shared Linux ledger (`charge`, source sha256 `411faf60...`), and this
fix's smoke runs on that ledger. Point 19 and should-fix 1: parts are written with gzip mtime 0 and R evaluation
records carry no `seconds` (`test_parts_are_byte_reproducible`: two captures of the same game give identical sha256 for
every part). Should-fix 2: B3. Should-fix 3: rows carry `next_blind` and `next_cell` from the state's ante and blind
states (`next_blind_of`), joined by coverage field `values` to the archived blinds stream
(`test_next_blind_is_keyed_from_the_public_blind_progression`). A synthetic tag pack has no visit and its dealt hand in
order (`test_a_tag_pack_row_has_no_visit_and_its_dealt_hand_in_order`).

### Smoke on real captures (3 games of `identity30.tsv`, Linux, `nice -n 10`, cores 0-3)

The capture code (`round32_capture.py`, `rust_scripted_shop.py`, `rust_shop_panel.py`) last changed at `32dd53bb6`; no
later commit touches those files. Both runs used the shared host ledger.

| Run | Head | Games | Workers | Active s | Closed |
|---|---|---|---|---|---|
| `runs/round32_fixa_smoke/walk4` (14:56-15:04 SGT) | `32dd53bb6` | 980254 copy 1, off then on | 1 | 482.9 | complete, exit 0 |
| `runs/round32_fixa_smoke/walk1_13` (15:05-15:22 SGT) | `1026c82c3` | 980052 and 980607 copy 1, off then on | 2 | 995.1 | complete, exit 0 |

- Archive replay: 6 of 6 games pass (the gate, and `round32_check.py archive OUT --cell on` again on the accepted
  games).
- On/off identity: 3 of 3 pairs pass in the gate as each `on` game arrived, and again in the report.
- Coverage: all 11 fields pass on all 3 games (980607 holds the 13 RR78 replay fixtures of visits 9-21).
- The review's five mutations and a missing referenced record, applied to each real accepted capture
  (`round32_check.coverage_failures` on a copy): every one now fails. Empty helpers and evaluations fail `firings`
  (and `fixtures` on 980607); zeroed type masks fail `masks`; emptied shelves fail `shelves`; every fate set to bought
  with no events fails `reconcile`; the `rng` object moved public fails `hidden`; emptied RR78 payloads fail
  `firings` (and `fixtures`); a missing public record fails `decisions`, `offer_ids`, `shelves`, `packs`, `hidden`,
  `boundary` and `values`, with no exception.
- Bytes per game (gzip parts): 980052 64,229; 980254 93,318; 980607 203,682 with fixtures. The public parts are
  about 1 KB smaller than the build's (the five paths now hidden). The three games' outputs take 1.55 MB in all.
- Seconds per game, off / on: 980052 417.8 / 571.2, 980254 217.4 / 260.1, 980607 313.8 / 358.3 (on 14-37% slower).
  Measured on the fixture game with no other job of mine (3 repeats, cores 0-3): the capture hooks, isolation asserts
  included, take 30-34 ms per decision row (0.30-0.34 s on a 9.2-9.3 s game). At that rate 980607's 110 rows cost
  about 3.5 s and 980052's 48 rows about 1.6 s, under 2% of either game (inferred). The paired slow-down is load, not
  capture: the load average on 8 cores was about 11 at 14:50 SGT and 26 at 15:34 SGT from other work, the off and on
  cells ran at different times, and the regression suite shared cores 0-3 from 14:55 to 15:05 SGT (walk4's on cell and
  the first minute of walk1_13). These numbers do not price the capture; the paired identity batch reprices it.
- Host ledger `~/personal_projects/balatro_rl/runs/round32_phase1/host_ledger.jsonl` (host `linux:lostcase`): the build
  smoke charged (1,985.5 s), then these two runs (start, heartbeats, stop). Charged Phase 1 time on Linux so far:
  3,463.5 active seconds (0.96 h).

### Tests

- At `93977da` (the capture, checker and dispatcher fixes; later commits change only the dispatcher's identity report
  status, its tests and this report): `test_ao_rule`, `test_round31`, `test_round31_check`, `test_round31_dispatch`,
  `test_round30`, `test_rs_shop_panel`, `test_round32`, `test_round32_dispatch`, `test_round32_rules`: **457 passed,
  3 skipped, 0 failed** (570 s; log `runs/round32_fixa_smoke/suite_93977da.log`). The skips are the build's: the
  opt-in archive sweep and two tests needing `runs/shop02_s1/final.zip`.
- Fix B's module `tests/test_round32_rules.py` at `eabbfa947` passes unedited against the new capture (46 passed).
- Fix B's branch (`origin/t3/round32-fix-b` at `066e53222`): its `round32_rules.py` and `test_round32_rules.py` with
  this branch's capture, checker and dispatcher, in a scratch copy: `test_round32_rules` and `test_round32` 137 passed,
  1 skipped. Its `load_game` and every rule and window's `walk` run on the three accepted smoke games read through
  `accepted_games`.
- Next-blind join over the archive: every one of the 1,655 sample games ends on a blind (1,550 lost, 105 beaten, the
  105 wins; no dead end), so every shop or pack row has a later blind to join and the `values` field cannot fail on a
  game that ends in a shop.
- At `c14da5d49` (the last code change): `test_round32`, `test_round32_dispatch`, `test_round32_rules`, `test_ao_rule`: 181 passed, 0 failed (56 s).

### Open points (Fix A)

1. **A file outside this worktree.** The shared Linux host ledger lives at
   `~/personal_projects/balatro_rl/runs/round32_phase1/host_ledger.jsonl` (git-ignored `runs/` of the home checkout).
   This fix wrote it: the build smoke's charge and the two smoke runs. Production and the identity certification
   should use the same file (the default). On the Mac, the Mac's own ledger at the same home-relative path.
2. **Constants introduced, for review:** `DISK_MARGIN` 16 MB per in-flight game (the largest capture-on game here wrote 0.47 MB: line and parts),
   `HEARTBEAT_EVERY` 60 s, and the settle rule (last heartbeat plus 60 s, or wall time from start to the newest output
   file when no heartbeat was written).
3. **A worker error invalidates the pass.** As in the build and Round 31, a game whose worker crashes or refuses is a
   failed game: dispatch closes and `invalid.json` is written. The plan names only archive and identity mismatches.
   The conservative reading is kept; a reviewer may prefer to treat a crash as a capped game.
4. **No reprice formula in code.** The plan gives none. The receipt binds a reprice note (file and sha256) that the
   coordinator writes from the paired identity timings, and `make-receipt --reprice` requires it.
5. **The mask reads are calls.** The capture calls `rw.env.action_masks` and `env.action_masks` through callables the
   loop binds, so the module's AST ban on the name does not see them. Plan 3.2 says the recorder takes the masks the
   loop and helpers "already hold". The base read is the function RR78 and AO call at the same states (it returns a
   copy of `_MASK_TABLE[n]`, pure), the wrapper read is the loop's own `RunWrapper.action_masks` (reads only); every
   wrapper in the production stack forwards it; both run inside the isolation assert; on/off identity holds on the 3
   real games. Holding the masks without a call would need edits to `replacement_rule.py` and `joker_order_rule.py`,
   which the brief forbids.
6. **Mac production is untested.** The receipt stores home-relative paths, so the Linux certification output and the
   Linux host ledger must be copied (rsync from an explicit list, sha256 checked) to the same paths under the Mac's
   home before `make-receipt` and the Mac launch. No Mac access in this fix.
7. **Identity certification and coverage.** A certification passes on archive acceptance and on/off identity;
   coverage is per-field evidence in the report (`coverage: {field: {pass, fail}}`). Whether a certification with a
   failing coverage field may authorize production is the coordinator's call; the prefix file blocks that field in
   production either way.
8. **Type checks at read only.** The capture refuses a public record at write only for structure (paths, sorted pools,
   held-joker targets). A value of an unexpected type is written, refused by `load_public`, and fails coverage field
   `hidden`, so its bytes survive for an offline recheck.
9. **The build smoke's outputs are not reusable.** They lack `masks`, `next_blind` and `scripted_exclusions` and carry
   the five old public paths, so the new coverage fails them on `hidden`, `masks`, `values` and `firings`.
10. **Fix B's side.** B6, B8 and the rule-module half of B7 (`mask_class` on the separate facts) are fix B's. It reads
    the contract above: coverage field names, `read_prefix`, `accepted_games`, the `masks` and `scripted_exclusions`
    fields.
11. **The identity certification and production must be at the same head.** `certification_failures` requires the
    certification's head to equal the launch head, as the review asks; any commit after the certification needs a new
    certification.
12. **A corrected checker cannot change an accepted game's coverage.** The receipts are bound in the acceptance
    records and the prefix reads them, so a checker fix after the 30-pair certification needs a new certification (point
    11) and, in production, a new pass. The 30-pair batch is the first test of the new checks at scale (3 games so far).
13. **The forecast must be at most the cap on the Mac too.** The plan states the refusal for Linux; `limit_failures`
    applies it on both platforms.
14. **The receipt trusts the certification's report.** `receipt_failures` reopens the manifest (bound by sha256), its
    run status and its ledger lines, but takes the on/off result from the manifest's identity report rather than
    comparing the 30 pairs again.
15. **A coverage error never invalidates the pass.** Any exception in the gate's coverage half (a `SystemExit` from a
    list pin included) is a failure of every coverage field for that game, and the game is accepted
    (`test_an_error_in_the_coverage_checks_is_a_field_failure_not_a_pass_failure`).
