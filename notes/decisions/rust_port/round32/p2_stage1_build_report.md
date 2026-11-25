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
