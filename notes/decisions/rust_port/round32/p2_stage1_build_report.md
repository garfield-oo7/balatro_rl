# Round 32 Phase 2 build stage 1: build report

**Goal.** Build the pieces the replay gate needs, so that the frozen acceptance tests pass:
- a public-only rebuild of shop states (the reconstruction map);
- a separate scorability checker;
- a bare-Game RR78 adapter with AO v1;
- the replay-gate script.

Fidelity matters more than speed. If the gate fails, nearly every Phase 2 state is unscorable.

**Result.** All 40 acceptance tests in `tests/test_round32_p2_stage1.py` pass, unedited.

Development evidence, all on Round 24 states:
- The map's exact fields equal the hidden part on 2,850 of 2,850 rebuilt states.
- R's first evaluation on the public-only rebuild makes the same decision as on the raw state in 738 of 738 states.
- The bare adapter reproduces the wrapper's own recorded R result on 2,902 of 2,902 exits, including the chosen pair
  and both post-trade hashes on 153 of 153 swaps.
- An end-to-end gate run on a synthetic capture in the real file layout gives "equal" for every comparison.

Nothing was run on a Phase 1 production state, a saved smoke state or a fixture through the map. Nothing is frozen.

Written by the stage 1 build child (Opus 5.5, poteto-mode), 25 Nov 2026. Commits on `round32`: `feeccf175`,
`711ae737a`, and the commit that adds this report.

## 1. What each module does

| File | What it does |
|---|---|
| `scripts/round32_p2_map.py` | `rebuild(public, descriptor, draw_seed) -> Rebuilt` (`game`, `ids`, `approximations`, `descriptor`). It checks the exact-key allowlists of `public` (the frozen public schema, naming every unknown or missing key) and of the descriptor (A4 item 9). It refuses pack shapes and owned vouchers (`Unsupported`), and private history (`Unscorable`). It assigns canonical sort ids (A3 item 6) and rebinds the descriptor. It lays the public paths over a fresh Red Deck run, derives the game-level fields, draws the absent targets, permutes the deck and imports the result. It checks that the import splits back to the rebound public part. `EXACT_FIELDS` is the frozen exact list. `stream`, `permute` and `preview_deck` are the frozen draw algorithms. |
| `scripts/round32_p2_check.py` | `scorable(public, hidden, descriptor)` returns `{"ok", "reason", "mismatch_fields"}`. It applies the map with draw `round32-p2-A:0` and compares each exact path with the hidden part (`most_played_poker_hand` only right after a Boss). A missing input, a malformed input or an unequal exact field gives "reconstruction gap". |
| `scripts/round32_rr_bare.py` | `fire(game, deal, visit, rerolls=0, recorded=None, *, exact_history=False)` runs `fire_rr`'s loop on a bare `Game`. It calls `replacement_rule`'s `evaluate`, `reroll_stop`, `no_offer_guard`, `preflight` and `ineligible` unchanged, with R's and RR's frozen configs. Sellable jokers come from `SellCard(area='jokers')`, reroll legality from a legal `Reroll`, and the steps are engine actions. It also covers recorded decisions under plan 6.2's hard guards and the private-history guard. `run(..., policy, limit)` is the loop under an explicit policy. `ao_apply(game)` steps AO v1 as `SwapJokersLeft`. |
| `scripts/round32_replay_gate.py` | `compare_evaluation`, `compare_check1`, `gate_verdict`, `fresh_set`, `check2_fire` (A5's Check 2 mode, defined only here), `compute`, and `run` (the refusals, the start marker and the atomic verdict). It has a CLI. |
| `notes/decisions/rust_port/round32/phase2_map.md` | The map: refusals, analysis draws with pinned vectors, canonical ids, targets, one row per snapshot path with its source and engine citation, the `exact-fields` block, and the declared approximations. |
| `tests/test_round32_p2_map_vectors.py` | Two added tests. They pin the draw algorithms' outputs and check that `preview_deck` depends only on the public multiset and its seed. |
| `facts/phase2/stage1_exact_check.py`, `stage1_rehearsal.py`, `stage1_wrapper_check.py`, `stage1_synth_gate.py` (with `.out` files) | The development probes behind the evidence below. They read Round 24 states only. |

## 2. The map's declared approximations

These are in `phase2_map.md` section 7 and in `Rebuilt.approximations`:
- the deck order, drawn by `<draw>:deck`;
- fresh RNG streams under `<draw>:run`;
- `consumeable_usage` empty and `last_tarot_planet` unset (A3 item 2);
- empty `pool_flags`;
- fresh `bosses_used` and `orbital_choices`;
- fresh-run defaults for `unused_discards`, `last_hand_played`, `current_round.hands_played`, `game.skips`,
  `game.ecto_minus`, `sim.tag_history` and `sim.hand_last_poll_size`;
- each drawn per-round target, and Ancient Joker's suit drawn uniformly (the prior suit is not excluded);
- `most_played_poker_hand` at a shop that is not right after a Boss.

Each default the engine resets before any read is marked "inert" in the map, with its citation.

## 3. Evidence (Round 24 development states only)

1. **Exact fields** (`stage1_exact_check.out`). All 450 copy-2 files, 2,902 exits:
   - 2,850 rebuild, and every exact field equals the hidden part in all 2,850;
   - 52 are refused as "private history" (Fortune Teller or Satellite held).
2. **Check 2 rehearsal** (`stage1_rehearsal.out`). R's first evaluation, raw snapshot (exact history) against the
   public-only rebuild, with the same deal and visit; 120 files, 738 states:
   - outcome, eligible set (through `ids`), chosen pair and next decision are equal in 738 of 738;
   - pair means are equal in 731;
   - 6 of the 7 others offer a joker whose target was drawn (Idol 4, Ancient Joker 2);
   - the seventh is a Fortune Teller trial after a Tarot was used (A5's known approximation, facts section 12);
   - none of the 7 changed a decision.
3. **Adapter against the wrapper's own record** (`stage1_wrapper_check.out`). Each Round 24 exit ran R once through
   the RunWrapper and recorded its outcome, its choice and, for a swap, the engine hashes after the two live legs
   (`r_row.sale_hash`, `buy_hash`). The bare adapter ran on the raw snapshot with the recorded deal and visit (exact
   history, first evaluation). Over all 450 files and 2,902 exits:
   - the outcome is equal in 2,902 of 2,902;
   - of 153 swaps, the chosen pair and both post-step hashes are equal in 153.

   So the trade branch reproduces the wrapper. The P7 smoke fixtures cover only outcome, cap5 and floor stops.
   - **Limit:** no wrapper-recorded data exercises the `cash_joker` and `illegal` stops on a bare game. Their logic is
     `reroll_stop`, unchanged, and P7 covers the `cash_joker` refusal on a recorded reroll.
4. **Gate end to end** (`stage1_synth_gate.out`). The probe builds a capture of 6 Round 24 games in the real layout,
   with the capture writer's field names: records, public through `load_public`, hidden, and fixtures. Its archive
   comes from `replacement_rule.evaluate` and engine steps, not from the adapter. `run` at the current head then gives:
   - Check 1: 28 of 28 equal;
   - Check 2: 105 of 105 equal, 9 of them with the Fortune Teller exception;
   - fresh set: 1 of 1 equal;
   - no failure;
   - "incomplete" only because the synthetic list is not 49 evaluations and 20 firings.

## 4. Tests

| Suite | Result |
|---|---|
| `tests/test_round32_p2_stage1.py` (the bar) | 40 passed |
| `tests/test_round32_p2_map_vectors.py` (added) | 2 passed |
| `tests/test_ao_rule.py` | 11 passed |
| The other `tests/test_round32*.py` | all pass except the other child's allocator tests (section 7) |

Minimum list (`notes/minimum_tests.md`):
- Item 1 (unit tests) is the table above.
- Item 5 is `tests/test_ao_rule.py`.
- Items 2-4 (smoke of a training or panel job, start-model pins, panel validity) do not apply: this pass trains and
  plays no panel.

## 5. Judgment calls where the frozen texts are silent (for the reviewer)

### Map

1. **Exact list.** It holds A3 item 1's 18 paths, plus `round_resets/boss_rerolled` (every hidden `round_resets`
   field, as P5 requires), plus four voucher-only defaults that hold in every Phase 1 record (facts section 1):
   `game/discount_percent`, `base_reroll_cost`, `starting_deck_size` (AO reads it) and `shop_joker_max`. It leaves out
   `sets/used_jokers` (derived) and `sim/last_blind_was_boss` (default false). Neither feeds R, and each exact entry
   can only remove states.
2. **An owned voucher** raises `Unsupported`. No Phase 1 record owns one, and the map models no voucher effect.
3. **The Fool.** The check covers the rule's candidate action as well as the recorded first decision, since A3 item 2
   refuses either arm executing a Fool use. The use types are `UseConsumable`, `BuyAndUse` and `PickPackCard`.
4. **`most_played_poker_hand` away from a post-Boss shop.** It is set by the same Boss-end rule, as a declared
   approximation, rather than the fresh default "High Card". The Ox refusal stays stage 2's.
5. **Import check** (A3 item 6, "check visible areas, preserved references and legal actions at import"):
   - the rebuilt state must split back to the rebound public part;
   - the recorded first action's type must be among the legal action types, a type-level check only;
   - a failure is `Unscorable("reconstruction gap")`.
6. **Analysis RNG** (A3 item 6 leaves the implementation to the map):
   - a SHA-256 counter stream, `<seed>#<n>`;
   - Fisher-Yates from the last position, with draw mod (i + 1);
   - the deck is permuted from canonical-id order; the discard is not permuted;
   - the run seed is `<draw>:run`, with empty RNG streams.
7. **Preview (A4 item 6).** The unseen deck is sorted by card text without the sort id, ties by sort id, then permuted
   from `<draw>/P<t>`. The preview run and RNG seed is the same string. `preview_deck` implements it, but stage 1 does
   not call it.
8. **Targets.** The pool is the non-Stone cards with a `base` in deck, hand and discard, in canonical-id order. One
   stream serves all absent targets, and each absent target takes exactly one draw.
9. **Canonical ids** start at 1. A captured sort id that appears twice anywhere is refused, not only a referenced one.
10. **Descriptor value checks** beyond the key allowlist:
    - `visit` is at least 1;
    - `rr78.rerolls` is 0-5;
    - `next` is `reroll`, `trade` or `stop:<RR_STOPS>`;
    - a trade carries both sort ids, and any other decision carries neither.
11. **Checker reasons:**
    - every `Malformed` (missing and unknown keys alike) gives "reconstruction gap";
    - `Unsupported` gives "unsupported";
    - `Unscorable` gives its own reason.

### Adapter

12. **The private-history guard in scoring** returns "private history" in three cases:
    - a board holding Fortune Teller or Satellite, at any evaluation or at a recorded decision;
    - an R trial whose post-trade board holds Fortune Teller. This follows A5 v2's scoring text, which names only
      Fortune Teller for trials; Satellite trials run. The trial is detected by a flag set in `evaluate`'s `pre` hook
      and read after `evaluate` returns;
    - a committed trade, R's or recorded, that buys either joker.

    A refusal at k > 0 keeps the earlier evaluations and steps.
13. **Recorded-decision refusal names:**
    - `free_slot`, `hidden`, `stone`;
    - `reroll_stop`'s own reasons;
    - `unsellable`, `no_offer` (the buy identity is absent or not a joker offer), `negative`;
    - `ineligible`'s own reasons;
    - `preflight`.

    A recorded stop steps nothing, and `Firing.stop` is its reason.
14. **Additions to the `Firing` record:**
    - `evals[k]["stats"]` holds the pair statistics, for A5's diagnostics;
    - `Firing.private_trials` lists the evaluations whose trial boards held Fortune Teller or Satellite;
    - after each reroll the adapter checks that the phase is shop and that the debit equals the price, and raises
      `AssertionError` otherwise.
15. **AO v1.** `ao_apply` raises `ValueError` on a face-down joker, as `jor.fire` asserts. It leaves the Antes 3-8 scope
    check to its caller.

### Gate

16. **`check2_fire`** returns after the first evaluation and the trade it commits, and never rerolls onto
    fresh-RNG shelves. Its policy refuses a held Fortune Teller or Satellite, and allows trials and acquisitions.
17. **The Check 2 descriptor:**
    - `first_action` is `NextRound`, the exit proposal the firing serves;
    - `rr78` is null, because the archived next action is comparison data;
    - `kind` comes from the decision row and `visit` from the firing record;
    - `shape` is `shop`, or `pack_shop` when the row's phase is not shop.
18. **The checker runs first.** Check 2 and each fresh member run `scorable` before `rebuild`. A result that is not ok
    is "unscorable".
19. **The 49 expected evaluations** come from the frozen replay list (`rerolls` + 1 per firing), not from the records.
20. **Statuses for odd cases:**
    - an unexpected exception inside one comparison is "unavailable", with its type in `why`;
    - a fixture count other than 1 is "unavailable" (Check 1 has no "ambiguous");
    - two firing records for one key are "ambiguous";
    - a result not in the expected list is "unexpected" (incomplete).
21. **Accepted Phase 1 games** for the fresh set are every records file under `capture/records/`. `run` receives a
    capture folder, not the dispatcher OUT that `round32_check.accepted_games` needs. The verdict reports
    `records_files`. **The coordinator should confirm the folder holds only accepted games**, or pass one that does.
22. **The A5 exception flag** marks an evaluation where any R trial's post-trade board held Fortune Teller or
    Satellite. The diagnostics are the statistics of the pairs that buy either joker.
23. **Check 1** also compares the stop and requires no refusal, beyond A3 item 3's initial hash, actions and hashes.
24. **Loading comes first.** The gate loads the replay games' parts and every records file, and selects the fresh set,
    before the first comparison. A load failure therefore cannot stop a run after the checker has seen a Phase 1
    state.
    - A replay game's part that fails to load makes its comparisons "unavailable".
    - A records file that fails to load makes the verdict incomplete, because the fresh population is then unknown.
    - An exception outside the guarded comparisons still ends the run without a verdict. Under the pre-declared rule
      that run has shown nothing, and one rerun is allowed.
25. **Engine import refusals.** An engine refusal of the rebuilt snapshot is `Unscorable("reconstruction gap")`. Any
    other exception inside `scorable` is "reconstruction gap" too (A3 item 1, "missing checker result"), with
    `mismatch_fields` naming the exception type.

## 6. What could not be done

- Nothing in the bar is open.
- The fresh set's selector has run only on synthetic and Round 24 records (A5 Freeze reading 4). It first reads Phase 1
  records inside the gate run.
- The checker has never seen a Phase 1 state. The 6 mid-visit Chaos the Clown records of A3 item 5 are expected to
  fail `reroll_cost_increase`; that is by design.

## 7. Full suite run

At `0240da39c` the suites gave 406 passed, 28 failed and 6 skipped. The
suites were all `tests/test_round32*.py` and `tests/test_ao_rule.py`, run in 6 min 7 s.
- All 28 failures are in `tests/test_round32_p2_alloc.py`, the allocator acceptance tests. They belong to the other
  build child and are red by design (`8afffac59`).
- Every other suite passes.
- At the final code (`a1a3d0933`), `tests/test_round32_p2_stage1.py`, `tests/test_round32_p2_map_vectors.py` and
  `tests/test_ao_rule.py` were rerun: 53 passed. No other test or script imports the four new modules, so the
  `0240da39c` run of the other suites still holds.

`git diff 8afffac59 HEAD` shows no change to `tests/test_round32_p2_stage1.py` or to the six capture-head files
(`round32_capture.py`, `rust_scripted_shop.py`, `rust_shop_panel.py`, `round32_check.py`, `replacement_rule.py`,
`joker_order_rule.py`).

## 8. How to run the gate (for the coordinator)

`run` requires `git rev-parse HEAD` to equal the frozen `gate_head`. A commit made after the freeze moves HEAD: the
campaign-log commit, or the other child's allocator commit. So run the gate from a checkout at `gate_head`, with the
log path passed in:

```bash
git worktree add /tmp/round32_gate <gate_head>
cd /tmp/round32_gate
~/.cache/jdvenvs/py-rust023/bin/python scripts/round32_replay_gate.py \
  --verdict <out>/replay_gate_verdict.json --capture <phase1 capture folder> \
  --campaign-log <path to the campaign log that holds the freeze row>
```

The script refuses to run if the verdict or `<verdict>.started` exists. It prints one line with no firing key. The
gate runs 20 Check 1 firings, 49 Check 2 evaluations and up to 20 fresh members. Expect a few minutes on the Linux
box, plus the time to read every records file once.

## r1 fixes (code review r1, Sol)

**Goal.** Make the 11 blocking properties of `advisor/round32_p2s1_code_review_sol_r1.md` (M1, M2, R1-R3, G1-G6) hold
as families, not as Sol's examples, because the replay gate runs once at a frozen head.

**Result.** The bar, at the final commit (counts below are measured at that commit, clean tree):
1. `tests/test_round32_p2_stage1_r1.py`: 17 of 17 pass, unedited.
2. `tests/test_round32_p2_stage1.py` (40), `test_round32_p2_map_vectors.py` (2), `test_round32_p2_alloc.py` (28),
   the other `tests/test_round32*.py`, `tests/test_ao_rule.py` (11) and `tests/test_round30.py`: 482 passed, 10
   skipped, 1 failed, and the failure needs a model file this worktree lacks (see "Tests" below).
3. Sol's probe, `facts/p2s1_cr_sol1/probe.py`, rerun unchanged: 13 of 13 GREEN.

No test or probe was edited. `rust_scripted_shop.py` and the other capture-head files are unchanged: the pinned list
digest the tests bind (`ROUND32_LIST_SHA256["rr78_replay20"]`) was already there.

Written by the r1 fix child (Opus 5.5, poteto-mode), 25 Nov 2026.

### Commits

| Commit | Items |
|---|---|
| `7f2f27552` | M1, M2, R1, R2, R3 (map, adapter; Check 2 mode moved into the gate) |
| `e7fd2bce8` | G1-G6 (gate) |
| `09fe3578d` | map document: action legality, RR78 facts, empty-pool draws, `round_bonus` domain |
| `421c086a6` | development probes: writer-shaped `compute` rehearsal; the two stage 1 probes ported off the removed `run` |
| `419ea73fb` | a dead gate constant removed |
| `17178e0a1` | M1 untargeted uses (None targets); list-row reconciliation (call 19); `recorded_plan`'s `forbid` explicit; `stage1_synth_gate.py` marked retired (the final code) |
| (this report's commit) | this section only |

### Construction per item

**M1. One exact legal engine action.** `round32_p2_map.engine_action` builds the `jackdaw.engine.actions` value of the
rebound first action: the entity is looked up in the areas its type indexes (`ENTITY_AREAS`, `round32_capture.describe`'s
convention), each target must be a distinct hand card (`TARGET_FIELDS`), and a type with no entity or no targets must
carry none. A structural defect is `Malformed`. `_import_check` then requires that value to be in `legal_actions()`; a
targeted selection, which the table lists once with default targets, must instead match a listed action of the same
type and entity and pass the engine's own `Game.check` on a copy. The engine decodes an untargeted use as
`target_indices=None`, so selections compare as tuples with None read as empty. Anything else is
`Unscorable("reconstruction gap")`. `facts/phase2/r1_m1_legal_import.py` turns every legal action of 947 rebuilt
development shop states (150 files) into a first-action descriptor. All 19,047 import, including 299 BuyAndUse and
1 UseConsumable. Before the None fix, all 300 uses were refused; the r1 test asserts imports only for four types and
did not catch it.
The Fool check still runs first, in `_private_history`.

**M2. Complete, consistent RR78 visit facts.** The decision domain is defined once, in `round32_rr_bare`
(`count_failure`, `decision_failure`, `NEXT_DECISIONS` = reroll, trade, `stop:<RR_STOPS other than swap>`); the map,
`fire` and `check2_fire` all call it. `check_descriptor` refuses a kind (b) point without facts, a count other than 0
at kind (a) or 0 at kind (b), and facts at kind (c). `rebuild` refuses a sale leg that is not on `areas/jokers` or a
buy leg that is not on `areas/shop_jokers` (`_rr78_areas`). `scorable` inherits all of it through `rebuild`.

**Coordinator ruling on M2 (binding), for reviewer r2.** The frozen P5 test requires `scorable` to accept in-scope
Ante 4-8 kind (a) exits without RR78 facts. So the rule "an in-scope kind (a) exit proposal carries valid recorded
RR78 facts" is enforced where the firing key is joined: in the replay checker now, and in the stage 2 dispatcher
later. In the gate, every Check 2 request and every fresh member builds its descriptor's `rr78` from its own validated
archive row (`bound_decision`: count k, the archived next decision and trade legs), so `scorable` checks those facts
on every Check 2 state, kind (a) exits included. `scorable` enforces everything else in M2: kind (b) facts, the
domain of the fact set and the trade legs.

**R1. The Fortune Teller trial never reaches the estimator.** In `fire`, R's pre-flight hook computes the trial board;
if it holds Fortune Teller, the hook records the trial in its own list and raises `_ForbiddenTrial`, a
`BaseException`, so `evaluate`'s per-pair `except Exception` cannot turn it into a pre-flight failure and the
evaluation ends before the estimator scores that board. `fire` reads the refusal from the hook's list, not from the
exception. Satellite trials are still scored in scoring. `check2_fire` uses its own hook, which records and never
refuses.

**R2. No relaxed firing in the scoring modules.** `round32_rr_bare.run`, `Policy` and `SCORING` are deleted. `fire` is
the only function in the modules the scoring imports load that takes (game, deal, visit). Its one relaxation,
`exact_history=True`, still raises on a rebuilt game and must be a bool. The adapter's shared blocks hold no guard
policy (`check_inputs`, `holds_private`, `recorded_plan`, `apply_recorded`, `evaluation`, `trade`). `fire` composes the
scoring guards from them, and `round32_replay_gate.check2_fire` composes A5's Check 2 mode. Boundary, for r2: a block
makes no R decision by itself. `evaluation` runs whatever `evaluate` binding its caller passes, and `trade` and
`apply_recorded` step only engine actions a caller could step directly. The relaxed composition exists only in the
gate module, which no scoring module imports (frozen A5 test) and which the stage 2 worker is not given.

**R3. Fail closed before any step.** `fire` and `check2_fire` call `check_inputs(rerolls, recorded)` first. It raises
ValueError for a count that is not an int in 0-5 (bools refused) and for a decision outside the domain: keys not
exactly next, sell_sid and buy_sid, an unknown or empty stop, `stop:swap`, a stray leg, a trade leg that is not an
int, a non-dict. Valid but inadmissible decisions keep their frozen refusals (`cap5` for a recorded reroll at 5).

**G1. One validated archived-firing record.** `archived_firing(firing, r_pairs)` is the only reader of an archived
firing; `compare_evaluation` and `bound_decision` both use it. It checks the invariants of the record that
`round32_capture.Capture.after_rr` writes from `fire_rr` (`replacement_rule.py:1487-1545`):
- the key's copy, deal, visit and step equal any identity fields;
- evaluations k = 0..n-1 in order, with n = `evaluations` >= 1, `rerolls_before` = k, distinct decision rows;
- a decision in the domain that is "reroll" exactly before the last evaluation, with swap outcome if and only if trade;
- each R row carries its evaluation's outcome and integer `pairs_legal` and `inel_*` counts, and a swap row carries
  the chosen pair;
- `rerolls` = n-1, `stop` the last decision's ("swap" for a trade), `swap_k` the trade's k or -1;
- helpers: exactly one entity-free Reroll per reroll decision, then for a trade one sale and one buy whose entities
  are the chosen pair;
- the firing's r_pairs rows each name an evaluation of the firing, carry integer ids, are unique per k by (sale, buy),
  and number that evaluation's `pairs`.

Any defect is "unavailable" ("ambiguous" for a duplicated pair identity). The eligible-set completeness rule and the
comparison are unchanged, except that an id outside the canonical map is now "unavailable" instead of a -1 mismatch.

**Call 19 (CHANGE), list against archive.** Each replay row's `firing_stop` and `rerolls` must equal its fixture's
`stop` and `rerolls` (Check 1) and its archived firing's `stop` and `rerolls` (Check 2). On a mismatch, that firing's
comparisons are "unavailable" (`_listed`). The expected evaluations still come from the digest-pinned list, so an
archive with more or fewer evaluations than the list cannot compare equal. The row reaches `_check1` and `_check2` as
an optional last argument; fresh members have no row.

**G2. Check 2 bound to its own row.** `bound_decision(docs, key, k, deal)` binds:
- the records document to the key's game and the deal argument;
- a unique, valid firing record and its evaluation k;
- a unique decision row that is that firing's point at count k: same copy, deal and visit, step = firing step + k,
  phase shop, kind "a" with the NextRound exit proposal and no `rr_k` at k = 0, kind "b" with `rr_k` = k and no
  proposal at k >= 1, `rr_firing` = key, and `rr_next` and `scripted_exclusions` equal to the firing's where present;
- through `public_ref`, a public and a hidden record whose keys are the row's [copy, deal, step, order, kind], whose
  blobs hash to their names, and whose parts hash to the row's `public_sha256`.

`_check2` gives the checker the archived visit facts (in `rr78`). `check2_fire` gets the original deal, the firing's
visit and count k, and never the archived decision.

**G3. Acceptance-bound inputs.** `compute(capture, rows)` treats `capture.parent` as the production dispatcher OUT and
reads `round32_check.accepted_games(OUT, "census")`. It refuses an OUT whose acceptance rows bind another capture
folder. Each part is read only through `_accepted_part`: at the path the acceptance row binds, parsed from the very
bytes whose sha256 is checked against the row (public parts also through `public_doc_failures`, the scorer's read
boundary). Replay games and fresh members are loaded from accepted games only. A replay game that is not accepted
leaves its comparisons unavailable and a load-error line. The fresh population is drawn from the accepted games'
records alone, and the full accepted documents reach `_check1` and `_check2`.

**G4. Unknown population is incomplete; the verdict binds its members.** `selection_facts(doc)` validates every fact
the selection needs, for every evaluation of a non-excluded game, not only the qualifying ones:
- unique firing keys of this game, unique k;
- an integer `decision_row` naming exactly one row;
- an integer ante and a board of keyed cards;
- r_pairs rows with firing, k and buy_key of a known evaluation.

`fresh_set` lists each failure, a game's document seen twice, and every accepted game whose records part is bound
absent or unreadable (passed in by `compute`) under `incomplete`. `gate_verdict` passes only when the fresh set is not
incomplete and its members are unique and number min(population, 20) > 0. The verdict's `fresh_set` carries
`incomplete`, and every comparison is still listed.

**G5. Frozen list and implementation.** `run` first hashes the replay list's bytes against the pin and parses the rows
from those bytes. `_refuse_unless_frozen` then checks the head, and hashes every implementing file, the map and the
list as git blobs against `git ls-tree HEAD` at `ROOT`. It checks both the checkout at `ROOT` and the files this
process loaded. A missing, untracked or edited file refuses. The implementing files are the gate's static import
closure over `scripts/` (imports inside functions included; 72 files today) plus every `scripts/` module this process
loaded. That is a superset of the 47 files a fresh process loads. Untracked files elsewhere are ignored, since the
probe makes temporary folders inside the repository.

**G6. One execution per freeze.** The scope is the campaign log plus the frozen (gate_head, map_sha256). Its claims
are directories under `<campaign log>.gate-claims/<scope>/`: `attempt-1`, `attempt-2` and `published`. `mkdir` is
exclusive across threads and processes, so exactly one run wins. The winner writes `<verdict>.started` with `O_EXCL`,
holding its inputs (head, map, list digest, log, capture and verdict paths). It publishes through a temporary file
renamed onto the verdict, and refuses if a verdict appeared meanwhile. The retry needs four things:
- no published verdict;
- a `gate_retry` row naming the same gate_head and map_sha256;
- the first attempt's marker at the same verdict path with identical inputs;
- a free `attempt-2`.

It writes `<verdict>.retry.started`. A `.started` marker without this freeze's claim still refuses, as the frozen
gate test requires.

**Map document.** It now states:
- the action-legality and RR78-fact refusals;
- that an empty pool's Idol, Mail-In Rebate and Castle fallbacks take no draw, while Ancient Joker always does
  (checked: with an empty pool, Ancient Joker took the stream's first draw);
- that `round_bonus` is fixed at 0 on the map's domain, with the engine reason: jackdaw 0.2.3 writes it only at the
  fresh-run default (`jd:run.rs:151`) and the clears in `new_round` (`jd:flow.rs:101-102`), and reads it at the next
  blind start and at cash-out before clearing.

The status legend gains "fixed (domain)". The `exact-fields` block is unchanged.

### New judgment calls (for reviewer r2)

1. **M1 errors.** A structurally impossible action (wrong area, missing or spurious entity or target, SortHand, whose
   mode the descriptor cannot carry) is `Malformed`. A well-formed action the rebuilt engine refuses is
   `Unscorable("reconstruction gap")`. The checker reports both as "reconstruction gap".
2. **M2 count by kind.** A kind (a) point's count is 0, a kind (b) point's is 1-5, and kind (c) carries no RR78 facts
   (plan 6.2: kind (b) is the post-reroll point, kind (c) follows RR78). The frozen tests use only kind (a) at 0. A
   kind (a) descriptor with a non-exit first action and RR78 facts stays accepted, because the frozen A3.6 tests use
   one.
3. **The map imports `round32_rr_bare`** for the one decision domain. Every scoring module was already loaded with it.
4. **R1 abort.** The scoring hook ends R's evaluation at the first Fortune Teller trial, so no later pair is scored
   either; the result is discarded with the refusal anyway. What counts as a trial is unchanged: a pre-flight that
   succeeds.
5. **`recorded_plan(..., forbid)`** keeps R's original refusal order: "private history" sits between `no_offer` and
   `negative`. The argument is required, so the relaxation is explicit at each call: `fire` passes the private
   jokers (none under exact history), and `check2_fire` passes `forbid=()`. It steps nothing.
6. **G2 step binding.** Row step = firing step + k is enforced. It is a writer invariant: helper i runs at step + i
   (`rust_scripted_shop.py:2155-2166`), and the kind (b) row of k is written at the helper step after k rerolls or at
   `after_rr` (`round32_capture.py:651-675`). Helper steps are not checked, because the frozen P8 fixtures give every
   helper one step.
7. **G3 refusal timing (coordinator: run `round32_check.accepted_games(OUT, "census")` on the production OUT
   before launching the gate, because an invalid OUT now spends the first attempt).** An invalid OUT, a part changed after acceptance, or an OUT whose rows bind another capture
   folder raises inside `compute`, after the claim. The attempt then publishes nothing, so the one retry applies once
   the inputs are valid again. I chose this over an incomplete verdict because `accepted_games` refuses the whole OUT,
   and a part must be read as the bytes the acceptance row binds. An OUT with no ledger is an OUT with no accepted
   games, which the frozen "one atomic verdict" test needs.
8. **A5 open interpretation (Sol's note).** An accepted, non-excluded game whose records part is bound absent or
   unreadable leaves the fresh set `incomplete`, so the gate cannot pass. No alternate frame is used; any proposal for
   one goes to council.
9. **Incomplete fresh set.** Members are still selected from the known part of the population and compared, so the
   other comparisons are kept. The verdict cannot pass.
10. **G5 scope.** The verified files are the repository files only. The interpreter and the jackdaw wheel are outside
    this check; engine provenance stays the dispatcher's.
11. **G6 scope and claim.**
    - The scope does not include the capture path: a second capture under the same freeze is refused.
    - The claims are directories, not files. That keeps the frozen "writes only its marker and one atomic verdict"
      test true (it records file opens and renames), and `mkdir` is the exclusive operation.
    - They live beside the campaign log, so the log's folder must persist between an attempt and its retry.
12. **G6 publication window.** The frozen gate test requires the verdict to arrive by one final rename. So
    publication is "check, then rename". Another gate run cannot race it: the freeze claim and the `O_EXCL` marker
    per verdict path stop that. A writer outside the gate could still race the moment between the check and the
    rename.
13. **Exit-row visit.** The kind (a) row's visit and the firing key's visit are the same expression,
    `len(ctrl.visits)` (`rust_scripted_shop.py:2085` for `capture.decision`, `:2170` for `before_rr`), so binding
    the row's visit to the key holds on writer data.
14. **Development probes.** `facts/phase2/stage1_rehearsal.py` and `stage1_wrapper_check.py` called the removed `run`.
    They now call `fire(exact_history=True)` on raw snapshots and `check2_fire` on rebuilds. A run on files 0-3 gave
    the same counts as before. Their `.out` files are the earlier full runs and were not regenerated.

### Development evidence (Round 24 states only)

`facts/phase2/r1_synth_compute.py` (`.out`) builds a synthetic production OUT in the capture writer's shape, accepts
every game with ledger, line and coverage receipt, and runs `compute`. This probes the r1 validators for false refusals
on writer-shaped records:
- 6 games: Check 1 28 of 28 equal, Check 2 105 of 105 equal (9 with the Fortune Teller exception), fresh 1 of 1
  equal, no load error. These are the stage 1 rehearsal's counts, now through the acceptance reader and the row binding.
- 8 games: Check 1 38 of 38, Check 2 135 of 135 equal (10 exceptions); the last two games held no qualifying
  evaluation.

The old `stage1_synth_gate.py` rows put every k at the firing step and lack `proposal` and `rr_firing`, so the r1
binding would mark them unavailable. It is marked retired in its docstring and kept for its `.out`; deleting it is
the owner's call.

### Tests

At `17178e0a1` (the final code), with a clean tree except this report, which is outside the gate's verified files.
The same counts held at `419ea73fb`:

| Run | Result |
|---|---|
| `tests/test_round32_p2_stage1_r1.py` | 17 passed |
| `facts/p2s1_cr_sol1/probe.py`, unchanged | 13 of 13 GREEN, exit 0 |
| all `tests/test_round32*.py` (r1 17, stage 1 40, vectors 2, alloc 28, and the Phase 1 suites), `tests/test_ao_rule.py` (11), `tests/test_round30.py` | 482 passed, 10 skipped, 1 failed, in 8 min 14 s |
| `facts/phase2/r1_synth_compute.py OUT 6` (rows now carry `firing_stop`) | Check 1 28/28, Check 2 105/105 (9 exceptions), fresh 1/1 equal |

**The one failure is environmental.** `test_round30.py::test_worker_checks_admission_before_reset_and_before_cached_rows`
stops at `rust_shop_panel.py:224` because `runs/jackdaw_0.2.3+scoreapi.597d581/shop13c_s1/manifest.json` is missing.
`runs/` is git-ignored, and this worktree has no models. The test imports none of the four stage 1 modules, and this
fix changes no file it loads besides the three stage 1 scripts. It was not rerun at the base commit. `rust_scripted_shop.py` is unchanged, so the
pinned-file checks pass.

Minimum list (`notes/minimum_tests.md`): item 1 is the table above, and item 5 is `tests/test_ao_rule.py`. Items 2-4 do
not apply, because this pass trains and plays nothing.

**How to run the gate (replaces section 8's paths).**
- `--capture` is the `capture/` folder of the production dispatcher OUT; its parent must hold `ledger.jsonl`.
- `--campaign-log` is the log that holds the freeze row. Its folder receives `<log>.gate-claims/` and must persist,
  because the one retry reads the first attempt's claim.
- Run from a clean checkout at `gate_head`, as in section 8. Every loaded `scripts/` file, the map and the list must
  be that commit's bytes.
- After an attempt that wrote no verdict, append a `gate_retry` row naming the same `gate_head=` and `map_sha256=`,
  then rerun with the same `--verdict` and `--capture`.


## r2 fixes (code review r2, Sol)

**Goal.** Make the gate items of `advisor/round32_p2s1_code_review_sol_r2.md` (G1, G2, G3, G4, G5, G6a, G6b, G6c, and
the CHANGE rulings on calls 7 and 11) hold as families. Review r2 passed the map, checker and adapter; only
`scripts/round32_replay_gate.py` changed. Written by the r2 fix child (Opus 5.5, poteto-mode), 25 Nov 2026.

**Result** (gate code final at `f5b764cd6`):
1. `tests/test_round32_p2_stage1_r2.py`: 11 of 11 pass, unedited.
2. At `5bb776436` (final gate code plus the evidence script), r2 11, r1 17, stage 1 40, vectors 2, alloc 28 and
   `test_ao_rule.py` 11 gave 109 passed in 4 min 36 s. At `497566bea` (the gate before `f5b764cd6`, which changes only
   the gate), every `tests/test_round32*.py` plus `test_ao_rule.py` gave 462 passed, 6 skipped and 35 failed. All 35
   failures are in `test_round32_p2_stage2a.py`, which is red by design; its imports still load. The Phase 1 suites
   load no gate code.
3. Sol's probes, rerun unchanged at `5bb776436`: r2 `facts/p2s1_cr_sol2/probe.py` 9 of 9 GREEN, exit 0; r1
   `facts/p2s1_cr_sol1/probe.py` 13 of 13 GREEN, exit 0.

### Commits

| Commit | Items |
|---|---|
| `491c53cb6` | G1-G4 (helper shape, one artifact record per full key, records joined to acceptance, complete pair evidence) |
| `8ac5ff399` | G5, G6a, G6b, G6c (loaded-code check, source-only CLI imports, content-keyed locked claim, OUT verified first) |
| `446fa1c0e` | G5: the `__main__` script under its multiprocessing alias `__mp_main__` |
| `f5b764cd6` | G5: bytecode of implementation files not yet loaded; G6b: the start marker before the attempt is spent (final code) |
| `5bb776436` | evidence: `facts/phase2/r2_claim_copy.py` (`.out`) |

### Construction per item

**G1. Full helper shape.** `HELPER_KEYS` = type, entity_sid, cards, card_sids. `archived_firing` requires all four on
every helper, `cards` and `card_sids` None, and keeps its entity rules (a Reroll has none, a sale and a buy are the
chosen pair). `compare_check1` makes a fixture helper lacking a shape field "unavailable" and compares
(type, entity, cards, card_sids) with the adapter's (type, entity, None, None), so a selection, an entity on a Reroll
or a sale or buy without one is a mismatch. `index`, `trace_index` and `step` are not compared.

**G2. One record per full key.** `bound_decision` counts the records under the decision's full key
[copy, deal, step, order, kind] in the public and in the hidden document before it reads `public_ref`; more than one
is "ambiguous", for fixed and fresh comparisons alike.

**G3. Records joined to their acceptance key.** In `compute`, before slimming and exclusion, `_foreign(doc, key)`
requires the document's integer copy and deal, every firing key, and every decision row's copy and deal (where the
row carries them) to name the accepted game. Otherwise the game goes to `unknown`, the fresh population is
incomplete, and none of the document's evaluations is selected.

**G4. Complete pair evidence.** `selection_facts` now returns `(game, qualifying, gaps)`. An evaluation's r_pairs rows
must number its archived `pairs` and carry distinct integer (sell_sid, buy_sid) identities; `_slim` keeps those
fields. Each evaluation that fails is a gap, so `fresh_set["incomplete"]` is truthy and the verdict cannot pass.

**G5. Only verified code runs.**
- The CLI: when the gate runs as `__main__`, `_source_only_imports` installs a path hook for `scripts/` before the
  first `scripts/` import. Its loader's `path_stats` raises, so `SourceLoader.get_code` compiles every `scripts/`
  module from its source bytes and never reads or writes a `.pyc`, whatever the prefix or invalidation mode. The
  script itself always runs from its source.
- Any other process: `_refuse_unless_frozen` (after the blob check) calls `_stale_loaded_code`. For each loaded
  `scripts/` module it refuses a non-source loader, and refuses when a bytecode file at `__spec__.cached` or the
  current cache path is one the source loader would accept (CPython's magic, timestamp and hash rules,
  `check_hash_based_pycs` included) but its code differs from `compile(source)`. The same test covers implementation
  files not yet loaded (imports inside functions: 27 files at import time), since `compute` could load them later.
  The gate module is checked like the others, so a stale gate built from this source refuses itself.

**G6a, G6b. Content-keyed claim (coordinator ruling).**
- Key: sha256 of (gate_head, map_sha256, pinned list digest, `input_snapshot`).
- Location: `<git common dir>/round32-gate-claims/inputs/<key>/` (for this repository,
  `~/personal_projects/balatro_rl/.git/round32-gate-claims/`). It is outside every caller-chosen path and shared by all
  worktrees. A copied or moved log, verdict path or OUT therefore resolves to the same claim, and removing the log's or
  verdict's folder frees nothing.
- `input_snapshot(capture)`: `_verified_out` (`accepted_games(OUT, "census")` plus the capture-folder binding), then
  sha256 of the schema tag and the sorted `[game, acceptance row]` list. The row binds the line, every part or its
  absence, and the coverage receipt by sha256. Files outside the receipts do not enter it.
- Exclusive ownership: the run takes a non-blocking `flock` on the claim folder and holds it from the claim decision
  through `compute` and publication. A thread or process that finds it held is refused, and the lock ends when the
  attempt returns or raises (`finally`) or its process dies.
- State under the lock is made only with `mkdir`, so the frozen "only its marker and one rename" test still holds:
  `attempt-1/<digest of verdict, capture, log paths>`, `attempt-2` and `published`.
- The retry needs, in order: attempt 1 ended (the lock is free), no `published`, a `gate_retry` row, and the same path
  digest. The same snapshot is implied by the key.
- A second index, `outs/<freeze, list, resolved OUT path>/<key>`, records each snapshot claimed at an OUT location. A
  run over the same OUT whose snapshot differs from an earlier attempt's is refused at any verdict path. This closes
  "change the OUT in place, rerun at a new verdict path", which the content key alone would admit as a new attempt 1.
- After `compute`, the run re-takes the snapshot and refuses to publish if it changed.

**G6c. Verify before claiming.** `run` computes `input_snapshot(capture)` after the freeze checks and before
`_claim`. An OUT that does not verify, or a capture folder its rows do not bind, raises ValueError with no marker and no
claim. Once the OUT is restored, the same freeze runs as attempt 1. A bound-absent part is admissible.

### New judgment calls (for the reviewer)

1. **Deviation from the binding ruling: path in the key for two cases.**
   - An OUT that accepted no game has no content, so its snapshot names its capture folder's resolved path.
   - The `outs` index is keyed by the OUT's path.

   The r2 tests force the first. G6a builds several empty OUTs at one head and needs each to run as attempt 1. Under a
   pure content key they would share one claim, and the second `published()` would be refused. A production OUT is
   never empty. With games accepted, the key is content only: `facts/phase2/r2_claim_copy.out` shows a copy made after
   publication, a copy made before attempt 1, and a moved OUT all refused.
2. **The registry is persistent, shared, and makes reruns depend on temporary paths.** Test runs leave claim folders
   beside the future production claim (about 200 per suite run), and nothing should clear them without care. A rerun at
   the same head that reuses the same temporary paths finds its own claims. Measured: `pytest --basetemp=<fixed> -k G6a`
   passed, then failed on the second run ("attempt 1 gave refused"). `/tmp` is tmpfs here, so pytest's
   `pytest-of-<user>/pytest-N` numbering restarts after a reboot. Repeating the bar at the frozen head after a reboot
   can therefore collide with claims from before it. The production claim cannot collide, because its snapshot is the
   production OUT's rows.
3. **Write access.** `run` needs write access to `<git common dir>/round32-gate-claims/`, which lies outside the
   worktree. A reviewer sandboxed to the worktree gets a `PermissionError`, not a refusal.
4. **The claim is per repository and per machine.** A clone on the Mac has its own registry, so the gate must run on
   one named machine.
5. **macOS `flock` is unverified.** `flock` on a directory works on Linux (measured by the tests). The Mac was
   unreachable (ssh timed out), so the same check there was not run.
6. **G5 limits.**
   - The non-CLI check infers the loaded code from the bytecode on disk, so it cannot see a `.pyc` removed or replaced
     after import. Only the CLI's source-only loader closes that.
   - A valid stale `.pyc` beside a closure file the CLI never imports also refuses the run. This is conservative.
   - Modules outside `scripts/` (jackdaw, the standard library) are not checked; the review does not raise them.
7. **G4 keeps qualifying members under a gap.** A missing or contradicting pair count makes the population incomplete.
   An evaluation whose present rows already show a Fortune Teller or Satellite buy is still selected, because rows only
   add private buys. The r1 probe's minimal document (no `pairs`, no ids) must still yield its member. Under a gap the
   verdict cannot pass anyway.
8. **G1 mismatch or unavailable.** A fixture helper with a selection or a wrong entity is a Check 1 mismatch (a
   failure). A missing shape field is "unavailable". In Check 2, any malformed archived helper is "unavailable",
   because `archived_firing` validates the archive record before any comparison.
9. **Marker before claim.** The start marker is written before `attempt-1` or `attempt-2` is made. A verdict folder
   that cannot take the marker then spends nothing. A crash between the two leaves a marker without a claim, and that
   verdict path refuses later runs (the frozen marker rule).
10. **Snapshot recheck after `compute`.** A run whose OUT changed during `compute` spends its attempt and publishes
    nothing. Its retry is then refused, because the OUT's snapshot differs from the claimed one (`outs` index), until
    the OUT is restored.

**How to run the gate (replaces the r1 notes on the claim).** The claim no longer lives beside the campaign log. The
log may move. After an attempt with no verdict, add a `gate_retry` row and rerun with the same `--verdict`,
`--capture` and `--campaign-log` paths, over an unchanged OUT, on the same machine and repository.

## r3 fixes (code review r3, Sol, last round)

**Goal.** Make the r3 required fixes of `advisor/round32_p2s1_code_review_sol_r3.md` hold as families: G1, G2, G4
(four probes), G5, G6a, G6b (two), G6c, and the CHANGE rulings on calls 1, 6 and 10. The binding route ruling is
`advisor/round32_gate_r3_route_{sol,opus}.md` with the coordinator's campaign-log row: Q1 (b), Q2 keep all members.
The coordinator's later ruling on K7 against three earlier probe members is below. Only
`scripts/round32_replay_gate.py` changed in production code. Written by the r3 fix child (Opus 5.5, poteto-mode),
25 Nov 2026.

**Result.** The gate code is final at `fcb3e1c64`. `f410c390a` (stage 2a's dispatcher, a new file the gate does not
load) sits on top.
1. `tests/test_round32_p2_stage1_r3.py`: 8 of 8 pass, unedited.
2. At `fcb3e1c64`: r3 8, r2 11 (registry setup changed only), r1 17, stage 1 40, vectors 2, alloc 28 and
   `test_ao_rule.py` 11 gave 117 passed in 6 min 12 s. The stage 2a child committed `f410c390a` near the end of that
   run. `pytest --collect-only tests/test_round32_p2_stage2a.py` collects 40 tests (its imports load).
3. Probes:
   - r3 through `run_isolated.py`: 15 of 15 GREEN, exit 0.
   - r1 unchanged and run directly: 12 of 13. `run_once` is RED because its capture folder is missing (K7).
   - r2 unchanged and run directly: 7 of 9. `retry_while_running` and `duplicate_freeze_log` are RED for the same
     cause.
   - Through `run_prior_isolated.py`: 22 of 22 GREEN (r1 13, r2 9), exit 0.
4. Second pass: at `f410c390a`, the G6 tests of r1, r2 and r3 (`-k G6`, 13 tests) and `run_isolated.py` (15 of 15)
   ran green twice in a row, at the same commit.

### Commits

| Commit | Items |
|---|---|
| `23e8d86b7` | G1 helper identity domain (both checks); G2 one decision row per full capture point; G4 unestablished qualification is a gap |
| `6fa9150a8` | G5 provenance at import and source-only imports for every process; G6a canonical snapshot; G6b compute over the claimed snapshot, durable publication; G6c capture directory required |
| `63e9ff82e` | test setup: per-scenario claim registry in the two named r2 tests; `facts/p2s1_cr_sol3/run_isolated.py`; `run_prior_isolated.py` |
| `fcb3e1c64` | G6c: the missing directory refusal is GateRefused, not ValueError (final code) |
| (this report's commit) | this section |

### Construction per item

**G1. Identity domain.** `_helper_domain` requires the four shape fields, an int (not bool, float or string) `type`
naming Reroll, SellCard or BuyCard, and `entity_sid` None for a Reroll and an int for a sale or buy. Check 1 calls it
on every fixture helper, and a helper outside the domain is "unavailable". `archived_firing` calls it on every
archived helper, so Check 2 holds the same domain.

**G2. One row per point.** `bound_decision` counts the records document's decision rows at the bound row's full
point [copy, deal, step, order, kind]. Any count other than one is "ambiguous", whatever the row numbers or artifact
references.

**G4. Qualification must be established.** `selection_facts` reports a gap, so the population is incomplete and the
verdict cannot pass, for each of these:
- a firing whose evaluations are not exactly k = 0 .. `evaluations` - 1;
- a pair whose `buy_key` is not a nonempty string;
- an evaluation in scope on its own row (Ante 4-8, neither private joker on the board) whose present rows show no
  private buy and whose eligible set is short of `pairs_legal` minus `inel_*` (`_eligible_count`). R's
  `current_fail` leaves the set short, because R stops before recording the pairs it counted;
- r2's count and identity rules, as before.

An evaluation whose present rows show a private buy is still selected and compared (call 7, ACCEPT). `compute` also
sends a non-excluded accepted game whose verified coverage receipt fails `firings` or `values` (`SELECTION_FIELDS`) to
the unknown list. Its evaluations are not selected, and the other games' members are kept. Q2 kept both
qualifying-game members, so this holds even when the game's rows would qualify. `_slim` now keeps `evaluations` and
the R row's pair counts.

**G5. Provenance at import (call 6, CHANGE).** At the top of the gate, before any other `scripts/` import:
- `_provenance` records, for every `scripts/` module already loaded (the gate itself included), whether a bytecode
  file at its cache path that the source loader would accept holds other code;
- `_source_only_imports` installs the source-only path hook, so every later `scripts/` import compiles from source
  and never reads or writes a `.pyc`. Before r3 only the CLI did this.

`run` (through `_refuse_unless_frozen`) then refuses when a module's recorded provenance was not its source, or when a
module was loaded later by anything but the source-only loader (`_unverified_code`). Bytecode moved, deleted or
replaced after the import changes nothing. A stale gate built from this source records its own provenance as stale
and refuses.

**G6a. Canonical claim identity (call 1, CHANGE).** `_snapshot` hashes only what `accepted_games` reads, per game:
- the key;
- the line's basename and sha256 (the line binds every part's path, sha256 and size);
- the parts bound absent;
- the coverage receipt's basename and sha256.

A rebased, relative or bare line path, or another JSON layout of the ledger, gives the same claim. Different accepted
sets give different claims. The empty-OUT path discriminator and the OUT-path index stay, as call 1 rules.

**G6b. Claimed snapshot and durable publication (call 10, CHANGE).**
- `run` verifies and claims `(games, snapshot)`, then runs `compute` inside a context (`_PINNED`, a ContextVar) in
  which `_verified_out` returns the claimed games. Selection and both checks read the claimed acceptance rows, and
  every part read from disk must still hash to the claimed row (`_accepted_part`), or the run raises before
  publishing. The recheck after `compute` stays.
- `_publish` makes `publishing` before the rename and `published` after it. A retry that finds `publishing` with the
  temporary file gone records `published` and is refused. If the temporary file is still there, the stop came before
  the rename and the one retry runs.

**G6c. Capture directory.** `_snapshot` refuses with GateRefused when `capture` is not an existing directory, even
with no ledger, before any claim or marker. Once the directory exists, attempt 1 runs.

### Test setup changes (route ruling Q1)

In `tests/test_round32_p2_stage1_r2.py`, the only change is claim-registry setup:
- a helper `_fresh_registry(gate, base)` patches `gate._claims_root` with a fresh `claims-<uuid4>` folder under the
  test's `tmp_path`;
- `test_G6b_retry_binds_the_verified_input_snapshot` gets one registry per case, shared by its attempt and retry;
- `test_G6c_an_invalid_out_never_spends_the_claim` gets one per broken-OUT scenario (refused run and restored run),
  one for the wrong-capture scenario (both runs) and one for the bound-absent scenario;
- `import uuid` was added.

No assertion, case list or docstring changed.

`facts/p2s1_cr_sol3/run_isolated.py` follows the Opus ruling text:
- it imports `probe.py` unchanged and runs each `PROBES` function in order;
- each function runs with `gate._claims_root` replaced by `tempfile.mkdtemp(prefix=f"claims-{name}-{uuid4().hex}-")`
  in the probe folder, shared within the probe;
- it imports only the standard library before `probe`, prints `probe.py`'s GREEN/RED format and exits nonzero on any
  RED. Run it with `python -B`.

`probe.py` sha256 is `80839f92fad920c7cb6198b3a3e16d3f3f42d9680caebbf0478d3574b1325cb2`, both at `f5b3eea54` (its only
commit) and in the working tree.

**K7 against the r1 and r2 probes (coordinator ruling, logged).** Three earlier probe members call `run` on a capture
folder they never create: r1 `run_once`, r2 `retry_while_running` and r2 `duplicate_freeze_log`. K7 refuses that, so
they fail when run unchanged and directly. `facts/p2s1_cr_sol3/run_prior_isolated.py` imports both probe files
unchanged and runs all their functions with a fresh registry each. For the three members only, it makes
`tempfile.TemporaryDirectory` return its folder with an empty `capture/` inside. Those three count as passing only
through that runner.

**Freeze-row wording (Sol ruling, verbatim):**

> Reran the original Sol r3 probe functions with the probe source and assertions unchanged. The test runner supplied a
> fresh scratch claim registry per claim-bearing probe it invoked in process. All runs within each such probe shared
> that registry. The two r2 tests used the same scenario-level isolation.

### New judgment calls (for the coordinator; r3 was the last review round)

1. **`current_fail` makes the fresh population incomplete in production.** Any in-scope evaluation whose R stopped at
   `current_fail` now has an unestablished qualification, because no r_pairs row records its counted pairs. One such
   evaluation in any non-excluded accepted game makes the verdict incomplete. That is what r3 requires, but it may
   decide the production verdict. How often it happens in the Phase 1 OUT is unknown: the firewall keeps me out of
   that data.
2. **A failed `firings` or `values` coverage field drops the whole game from selection.** The receipt names no pair
   or value, so none of the game's evaluations stays established. If production receipts often fail these fields,
   the verdict is incomplete.
3. **The pin is per thread of control (a ContextVar)**, set only around `compute` inside `run`. `compute` called
   directly (tests, rehearsal) still reads the ledger, as before.
4. **The source-only hook is process-wide once the gate is imported.** In a test process, later `scripts/` imports
   compile from source and write no `.pyc`. A module loaded before the gate whose bytecode was already gone at that
   moment is accepted (K4's stated scope; the r3 tests leave it unencoded).
5. **Publication evidence leans on the temporary file.** `publishing` with the temporary file gone counts as
   published. Deleting the temporary file by hand after a crash before the rename would turn an allowed retry into
   a refusal. That is the conservative direction.
6. **The missing-directory refusal is GateRefused.** K7 allows GateRefused or ValueError. The r1 probe's loop catches
   only AssertionError, so a ValueError would have aborted that probe file at `run_once` and skipped
   `fresh_verdict_membership`. With GateRefused, the direct run reports `run_once` RED and runs the rest.
7. **Leftover synthetic folders.** The r3 probe and both runners make folders in the `facts/p2s1_cr_sol3/`,
   `p2s1_cr_sol1/` and `p2s1_cr_sol2/` folders (`claims-*`, and the probe's own `copy-*`, `transient-out-*` and
   others; the probe keeps them by design). They are untracked. Removing them is the owner's call.

### How to run the gate (production; replaces the earlier notes)

Run it on the Linux box, against this repository, whose git common directory is
`/home/lostcase/personal_projects/balatro_rl/.git`. The claim registry is `round32-gate-claims/` inside it. Use a
worktree of this repository, not a separate clone: a clone has its own registry. Run the one authorized retry from the
same repository and at the same verdict, capture and campaign-log paths.

```bash
cd /home/lostcase/personal_projects/balatro_rl
git worktree add /tmp/round32_gate <gate_head>
cd /tmp/round32_gate
git rev-parse --git-common-dir            # must print /home/lostcase/personal_projects/balatro_rl/.git
~/.cache/jdvenvs/py-rust023/bin/python scripts/round32_replay_gate.py \
  --verdict <verdict folder>/replay_gate_verdict.json \
  --capture <production dispatcher OUT>/capture \
  --campaign-log /home/lostcase/personal_projects/balatro_rl/notes/decisions/jackdaw_rust_upgrade_campaign.tsv
```

- `--capture` must be an existing directory: the `capture/` folder of the production OUT, which must be on the Linux
  box.
- The campaign log needs the freeze row (`phase` freeze, `gate_head=` and `map_sha256=`). The gate reads the log and
  never writes it.
- After an attempt with no verdict, add a `gate_retry` row naming the same `gate_head=` and `map_sha256=`. Then rerun
  the same command over the unchanged OUT.
