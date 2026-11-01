# Advisor plan: jackdaw pin ca0c061 -> 42404f6 (JOB 1) and the Rust 0.2.2 speed measurement (JOB 2)

Written 31 Oct 2026 by a fresh Claude Fable advisor from `notes/decisions/jackdaw_upgrade_facts.md` (the agreed facts;
cited below as "facts §N"), the decision log `jackdaw_upgrade_campaign.tsv`, `notes/campaign_protocol.md`, notebook
entry 21 and the scripts named in each step. Read-only: nothing was run. Every number here is either quoted from the
facts or derived from them with the arithmetic shown; a derived number is a forecast until measured.

## 0. What the facts imply (the frame for every decision)

1. **For agents from run07 on, the two versions can differ only at the Ante 8 boss.** The three changes that are not
   claimed equivalent are: the Cerulean Bell filter and engine fix (facts §3), Amber Acorn's blanked joker rows
   (facts §4), and the base face-down hand features (facts §4). The first two are showdown bosses, so in our runs
   (ended at the win) they appear only at Ante 8 (facts §3, `blind.py:553-569`). The third is overwritten by our
   `hide_in_base_obs` for honest agents (facts §4, §5) and only reaches run01-run06. The golden walks (2,357 and
   2,353 states, jokers injected) and the 1,815-step tape are bit-identical (facts §5).
2. **So a replay can move an honest agent's mean by very little.** A game that reaches Ante 8 has 21 to 24 blinds; a
   change there moves it by at most 3 blinds. In `data/jackdaw_ca0c061/per_seed.csv` the +C rows have 4 to 8 games at
   21+ blinds per 300 (run07_sK+C 5 / 7 / 6, run08_sK+C 8 / 6 / 8, gapw01 5 / 4 / 6, slot01 5 / 5 / 4, run10_s1 5;
   counted from the file). Upper bound on the mean: 8 x 3 / 300 = **0.08 blinds**, against CIs of 0.45 to 0.75. No
   blinds-based conclusion in the README table can flip. What *can* change is the **win count** (up to the number of
   Ante 8 games per row) and the Ante 8 *outcome*: exactly the headline (AGENTS.md "Goals"). The +C replay is
   therefore a win-rate check, not a blinds check, and its scope should follow the wins.
3. For run01-run06 (plain rows only, no +C rows) the face-down hand features change at The Wheel, House, Mark and Fish
   at any ante (facts §4), so their plain replay is the real check and is unbounded a priori; entry 21's pattern
   (every row, paired per seed) applies to them in full.
4. ft01 owns the box (`ft01-eval1M.service` active at the time of writing; load 4.7-8.1). Its pre-registration may
   extend to 2M (`ft01_preregistration.md:60-66`), about 17 h of training plus evaluation. Everything CPU-heavy below
   is gated on that.

## 1. Steps

Phases: **P0** now, box busy (edits, tests niced single-process, downloads, writing). **P1** box has no `ft01-*`
unit but ft01 is not closed (jobs of at most about 1 h, each announced in the log). **P2** ft01 has written its
handoff and deleted its heartbeat (the long replays, the pin switch, the merge). The heartbeat (every 2 h) checks
`systemctl --user list-units 'ft01*'` and the last rows of `notes/decisions/ft01_campaign.tsv` for the extension
decision, and moves the phase. Our systemd units are named `jdu-*` so the ft01 thread sees them.

| # | Phase | Step | Done when |
|---|---|---|---|
| 1 | P0 | Accept the `install_fast_enumeration` fix and `tests/test_fast_enumeration.py` as written (reviewed in §2 below); add one assertion: on a jackdaw with `_cached_card_actions`, after `install_fast_enumeration()`, `_jw._card_combos is bw._orig_card_combos` (the patch was not installed, not merely harmless). | Test green in both venvs (`/home/lostcase/.cache/jdvenvs/py-{ca0c061,42404f6}`), niced, one process. |
| 2 | P0 | Decision A: keep the full table. Test-first in `tests/test_forced_card.py` (new test, §A below), then the seam `install_full_card_table()` in `scripts/balatro_wrappers.py`, called from `make_base_env` beside `install_fast_enumeration` (line 123). | New test red on 42404f6 without the seam, green on 42404f6 with it and on ca0c061; the existing `test_mask_keeps_only_combos_with_the_forced_card` still green on both. |
| 3 | P0 | Decision C tooling, each test-first: missing-model skip (`reevaluate.select_rows`), comparison base (`reevaluate.py:147,161,174`), the data-dir helper for the nine scripts, `test_slot_head.py:64`, `build_results_page.UPGRADE`. | Each new test red then green on 42404f6; full suite on 42404f6 has only the two missing-fixture failures left. |
| 4 | P0 | Record `tests/fixtures/42404f6/` (`py-42404f6/bin/python tests/test_pure_score.py` and `tests/test_honest_view.py`, from the worktree). Light: 2,357 states, one core; output is independent of load. Then compare the arrays with `tests/fixtures/ca0c061/*.npz` (`np.load`, `array_equal` per key) and log the result: the facts predict identical. | Both golden tests pass on 42404f6; **full suite green on 42404f6** (JOB 1 deliverable) and still 154 passed on ca0c061; the array comparison is in the log. |
| 5 | P0 | Rust toolchain and source (JOB 2 prep, no CPU-heavy build): `rustup` into `~/.rustup`, `~/.cargo`; fresh local clone `git clone /home/lostcase/personal_projects/jackdaw-balatro /home/lostcase/.cache/jdrust/src && git -C ... checkout a9604a6` (a clone, not a worktree: the owner's clone's working tree and `.git/worktrees` stay untouched; `a9604a6` is present there, `git cat-file -t` says commit). Download the release wheel `jackdaw-0.2.2-cp312-abi3-manylinux_2_28_x86_64.whl` into its own empty dir `~/.cache/jdrust/wheel/`, record its sha256, `uv venv ~/.cache/jdvenvs/py-rust022 --python 3.13` and install the wheel **file** (never `jackdaw` from PyPI, facts §8). Write the benchmark script under `~/.cache/jdrust/bench/` (outside the source tree, run with `python -I`). | `python -c "import jackdaw._core"` works in py-rust022; `cargo --version` prints 1.98.1 inside the source tree; nothing built yet. `/tmp` is a 7.3 GB tmpfs: never put the cargo target there. |
| 6 | P0 | Draft the notebook entry ("The simulator moves to jackdaw 42404f6") with the Why, What changed and Command sections, the README note and the TSV rows; numbers left as placeholders. | Draft committed on the branch, marked interim. |
| 7 | P1 | **Speed smoke**, both venvs, same box, idle (`uptime` load under 1, no `ft01-*` unit), same `nice`: 20k steps of random play on `make_base_env()` and 20k steps on the run07 recipe env (`evaluate.make_env(honest_menu=True)`) and the run10 recipe (`discard_menu=True, actions=640`), interleaved A B A B A B (3 repeats each), one process, `taskset` to one core. Report median and range per venv and the ratio; benchmark-checklist items in the log (limiter, warm-up, variance, load). About 30 min. | Six numbers per env kind in the log with the load line before and after; a ratio with its spread. |
| 8 | P1 | **Rust measurement** (JOB 2, §E): `cargo build --release` + `cargo test --release -p jackdaw-core --test perf -- --ignored --nocapture`; `pytest -m benchmark` in the source tree with py-rust022; then the comparable-board micro-benchmark (Python 0.1 in py-ca0c061 and py-42404f6 against Rust). About 1 h of box time. | `notes/decisions/rust_speed_measurement.md` has every number with its command, repeats, load, and the estimate section (§E). |
| 9 | P1/P2 | **Plain replay** into `data/jackdaw_42404f6/`: `reevaluate.py` in chunks by recipe (`--agents ... --modes greedy sampled n/a`), one `jdu-replay` unit running a queue script, 6 workers, merge-on-write per chunk so a crash loses one chunk. Then `baselines.py --policy greedy --out data/jackdaw_42404f6/baseline_greedy.json` and `greedy-discard` (minutes). Start it in P1 only if ft01's log says 1M is final; otherwise P2. Cost: 121 rows at <= 3.6 min per row (facts §6: 5 run10-style rows in 18 min at 6 workers) = **<= 7.3 h**, likely 5-7 h (run01-run04 have no scorer). | `eval_summary.csv`, `eval_histogram.csv`, `per_seed.csv` in `data/jackdaw_42404f6/` with 120 model rows + random; a paired per-seed file `notes/decisions/reevaluate_42404f6_paired.txt` (as entry 21's); the skipped rows listed in the log. |
| 10 | P2 | **+C replay, minimum set** (§B): `scripted_shop.py --run R --arms A C --versus run07 --record --out runs/jdu_R_shopC_panel --workers 6` for R in run07, run08, gapw01, slot01 (12 model-panels x 30 min = 6 h, plus arm A about 1 h). One CSV writer at a time (after step 9). Then ft01's final rows (plain + C, about 1.7 h) once ft01 has named them. | 12 (+3) `+shopC` rows in `data/jackdaw_42404f6/eval_summary.csv`; per-row paired comparison with ca0c061 (seeds that differ, Ante 8 games, wins before/after); the escalation rule of §B applied and logged. |
| 11 | P2 | Write-up: finish the notebook entry (per-agent comparison, the Ante-8 bound of §0.2 stated, what is not replayed), the README note (line 40's sentence gets a 42404f6 clause; every "jackdaw ca0c061" row stays), rebuild the results page (`build_results_page.py`), republish, give the owner the two tailnet URLs (README lines 30-31). | Owner has the URLs; entry, README, page, data and TSV committed together on the branch. |
| 12 | P2 | Pin switch and merge: ft01's handoff written and its heartbeat deleted, no `ft01-*` unit, ft01's data committed on main (its `data/jackdaw_ca0c061/*.csv` are modified-uncommitted there now). `requirements.txt:9` -> `42404f6...` with the comment "from 2026-10-31; results before that used ca0c061". `git rebase main` in the worktree, resolve notebook/README conflicts, fast-forward main (a normal commit, never beside ft01's writes), then in main: `uv pip install --python .balatro/bin/python -r requirements.txt`, check `direct_url.json` says 42404f6, run the suite in `.balatro`. Re-link the worktree `runs/` first if ft01 added files (2M checkpoints). Close out: delete our heartbeat, write the TSV close row. | `.balatro` imports jackdaw 42404f6; suite green in main; `git log main` shows the merge after ft01's last commit; heartbeat deleted. |
| 13 | P2, after | Follow-up the brief missed (§F.2): the step-0 lookahead panel on 42404f6 (`lookahead_shop_panel.py --players lookahead greedy --arms A C --record`, about 6 h at 6 workers), needed before any 42404f6 agent's `failure_analysis` / `board_matched` readout. Not part of JOB 1's close; proposed to the next campaign's pre-registration. | Logged as an open item in the handoff to the next thread. |

## 2. Review of the fix and its test (JOB 1 deliverable "done test-first; check it")

The fix (`git diff`, `balatro_wrappers.py:97`): `install_fast_enumeration` returns when `_jw` has `_cached_card_actions`.
Correct for the two facts in §2 of the facts file: upstream caches the same actions itself and the `_card_combos`
signature changed (inclusive max -> exclusive stop), so adapting the patch would gain nothing and risk an off-by-one.
The test (`tests/test_fast_enumeration.py`) plays 300 steps with the same seed and the same random actions twice,
patched and unpatched, budgets 218 and 200, clears upstream's cache before each walk, and requires equal tables
entry for entry. It was red on 42404f6 (TypeError) and is green on both (facts §2). One gap: on 42404f6 it passes
trivially (both walks use upstream's functions), so it does not assert that the patch was *not* installed; step 1
adds that assertion. `monkeypatch` restores the patched state at teardown, which is the state every other test
expects. Approved.

## 3. Decisions

### A. Cerulean Bell: keep our full table plus mask; take the engine fix. Recommended.

**Why.** Every network's logits are per index and were trained on the full 218-combo blocks (facts §3). Under
upstream's filtered table the Discard block and every later type move up, and `slot_head.slot_layout` (keyed on
hand size only, `slot_head.py:39-75`) describes the wrong slots for slot01, slot01both, gapw01 and ft01. This lands
on the Ante 8 boss, the blind the win rate depends on. The engine fix (flags cleared after a play or discard) is a
rules fix that costs us nothing: our `forced_card_index` reads the live flag (`balatro_wrappers.py:175-182`), and in
our runs the stale flag could never matter anyway (a Bell blind ends the episode by win or loss; "dealt again in a
later round" needs a later round). Accepting the filter would make 42404f6 a new encoding for every trained
network, which is a retraining decision, not a pin bump.

**Seam.** `_enumerate_actions` calls `_card_actions(...)` by module-global lookup with `mask.forced_card` as the 7th
positional argument (42404f6 `gymnasium_wrapper.py:355-358`); `_card_actions` is the only place `required` is
consumed (lines 127-153). So:

```python
_orig_card_actions = _jw._card_actions
def _unfiltered_card_actions(action_type, entity_target, legal_cards, min_select, max_select, rng, required=None):
    return _orig_card_actions(action_type, entity_target, legal_cards, min_select, max_select, rng)   # wrapper note 6: the mask, not the table
def install_full_card_table() -> None:
    if "required" in inspect.signature(_orig_card_actions).parameters:   # 42404f6+; ca0c061 has no filter
        _jw._card_actions = _unfiltered_card_actions
```
called from `make_base_env` (line 123). Lookup is at call time, so the order against env construction does not
matter; `_cached_card_actions` is keyed on `required`, so passing none just shares cache entries. The alternative
seam (`_card_combos` ignoring `required`) is one level deeper and also under the lru cache; prefer `_card_actions`.
Document it as note 6's second paragraph in the module docstring.

**Test that proves it** (new, `tests/test_forced_card.py`): after `reset` and `SelectBlind` on an 8-card hand, set
`hand[3].ability["forced_selection"] = True` **and force a re-enumeration through the real path**: step the base
env with a `SortHandRank` action (legal, the hand is already rank-sorted, so the table is rebuilt from the engine's
mask with `forced_card = 3`). Assert: the PlayHand block has 218 entries and equals the lexicographic combos of
`range(8)` sizes 1-5 in order (index k means the k-th combo); the Discard block likewise; `action_masks()` keeps 99
of each; stepping a legal one does not raise. Red on 42404f6 without the seam (99 entries), green with it and on
ca0c061. Optional: assert our `forced_card_index()` equals jackdaw's `game.forced_card_index(hand)` where it exists
(42404f6 `game.py:849`).

**Filtered-table variant in the replay: no.** The networks never saw that encoding; a number for it describes a
mismatch, at 30 min per panel. The §0.2 bound says at most 4-8 games per row are at stake. Instead, if cheap, one
readout in the entry: how many 42404f6 +C panel games met Cerulean Bell at Ante 8 and their outcomes (from the
`shop_baseline/<agent>/runs.csv` boss field if recorded, else `run_endings.py`).

### B. Replay scope and order

Costs on this box (facts §6): plain discard-menu row about 3.6 min at 6 workers; one model's 300-seed shop C panel
about 30 min at 6 workers; lookahead + C about 448 s per game (`step0_lookahead_shopC/summary.txt:6`), so 300 games
at 6 workers about 6.2 h.

| Part | Rows | Hours | Verdict |
|---|---|---|---|
| Plain rows, `reevaluate.py` (120 + random) | 121 | <= 7.3 (likely 5-7) | **Yes, all** (the JOB 1 deliverable; the only full-depth check for own-shop play, and the only check of #30's hand-feature change for run01-run06). |
| Baselines greedy, greedy-discard | 2 JSON | about 0.1 | **Yes** (`lookahead_shop_panel.py:109` and the scripted arm-A check read `baseline_greedy.json`). |
| +C, run07_s1-3 | 3 | 1.5 (+A) | **Yes**: every published +C conclusion is "minus run07_sK + C"; 7 of the 11 headline wins. |
| +C, run08_s1-3 (final) | 3 | 1.5 | **Yes**: 10 wins in 900, the largest win count. |
| +C, gapw01_s1-3 and slot01_s1-3 | 6 | 3 | **Yes**: ft01's comparison partners and the current recipe line; needed on 42404f6 before the next experiment. |
| +C, ft01 final rows | 3 | 1.7 | **Yes, after ft01 names them** (@1M or @2M). |
| +C, the rest (B, D, C2, C2s, D2, E2; run08 @2M/@3.35M; run09m x10; run09_s1; run10 x10; teacher01bc/bca x6; slot01both; ft01 @500k) | about 47 | about 24 | **No by default**; escalate only by the rule below. Declared "not replayed; recorded on ca0c061; comparisons stay within one version", as entry 21 did. |
| Lookahead + C (and greedy + C) | 1-2 | about 6.2 | **Not in JOB 1** (entry 21 precedent). Needed later for readouts (§F.2); propose it to the next campaign. The teacher conclusion (+1.35 to +1.88, CI about 0.5) cannot flip under the §0.2 bound. |

**Escalation rule** (pre-stated): after step 10, for each replayed +C row compute the paired per-seed difference,
the number of seeds that differ, and wins before/after. If every differing seed is an Ante 8 game (21+ blinds on
either version) and no row's win count moves by more than its Ante 8 game count, the minimum set answers the
question and the rest is not replayed. If any seed below 21 blinds differs for an honest agent, that is an
unexplained divergence: stop, diagnose (`diagnosing-bugs`), and only then widen the replay. Minimum total: plain
5-7 h + baselines + 12 panels 7 h + ft01 1.7 h = **about 14-16 h** of box time.

**Order.** Plain rows first (also because `scripted_shop.py --record` aborts when the agent has no plain rows on the
installed commit, `scripted_shop.py:1061-1062`, once C.4 points it at the installed commit's directory); then
baselines; then +C in the order run07, run08, gapw01, slot01, ft01. Never two CSV writers at once (plain queue and
+C queue are sequential in one unit script).

### C. Tooling before the replay (each test-first where behaviour changes)

1. **Missing-model skip** (`reevaluate.select_rows`, `reevaluate.py:88-93`): drop rows whose `model_path` is absent
   under `ROOT/runs`, print them as `skipped (no model)`, keep `random`. Test: a fake ROWS entry with a missing path
   is excluded and reported; present ones kept. Without it a bare run fails on 17 rows (facts §6).
2. **Comparison base** (`reevaluate.py:147,161,174`): compare with the *previous* version's file, `PREVIOUS =
   "ca0c061"` beside `jackdaw_commit()`, falling back to `data/eval_summary.csv` when the agent has no ca0c061 row
   (run01's sampled rows exist in both; ft01@2M in neither). The note text names the base it used. Test: the note
   string for a row with a ca0c061 row names ca0c061 and that mean.
3. **`build_results_page.UPGRADE`** (`build_results_page.py:23`): the upgrade card currently pairs e66de78 with
   `UPGRADE`. Make it a list of upgrades `[("e66de78", "ca0c061"), ("ca0c061", "42404f6")]`, each pair rendered as
   its own table (old version's file vs new version's file, paired by agent and mode), and change the note at line
   219 to say which rows live on which version. `paired_table` (line 47-51) reads `jackdaw_<UPGRADE>/per_seed.csv`
   for the pre-registered pairings of entries 27, 31, 32: those pairings were measured on ca0c061 and must keep
   reading ca0c061 (not the newest). Test: the page builder produces both upgrade tables from fixture CSVs.
4. **The nine scripts reading `data/jackdaw_ca0c061/`.** Add one helper (in `reevaluate.py`, already imported by
   `scripted_shop.record`: `data_dir(commit: str | None = None) -> Path` = `ROOT/data/jackdaw_<installed commit>`).
   Must follow the installed commit (they compare live play with recorded play, which is only valid within one
   version): `scripted_shop.py:929, 940, 1060` (recorded rows, stage-2 report, arm-A check), `lookahead_shop_panel.py:109`
   (greedy baseline for the harness check), `failure_analysis.py:54-55` (OUT, RUNS), `board_matched.py:55`,
   `shop_sample_size.py:28`. Keep ca0c061 explicit: `failure_analysis.py:58` STEP0 (the step-0 lookahead games are
   only on ca0c061 until §F.2 runs; add a stated cross-version caveat to its summary output), and the docstring
   usage lines of `run_endings.py`, `shop_log.py`, `shop_analysis.py` (arguments, no behaviour). Tests reading
   ca0c061 paths: `test_scripted_shop.py:172` and `test_lookahead_shop_panel.py:19` compare live play with recorded
   rows, so they move to `data_dir()`; `test_hand_pool.py:107` and `test_recipe_readouts.py:140` use recorded ca0c061
   data as inputs and stay explicit. Test for the helper: it returns the installed commit's directory.
5. **Fixtures `tests/fixtures/42404f6/`**: step 4; no code change.
6. **`test_slot_head.py:64`**: the test's intent is "slot_head's layout equals jackdaw's own enumeration", so keep
   calling jackdaw, with the right signature per version: if `"stop" in inspect.signature(jw._card_combos).parameters`
   then `jw._card_combos(tuple(range(h)), 1, 6)` else `jw._card_combos(np.arange(h), 1, 5)`. The current failure is
   the red; replacing jackdaw's call with `itertools.combinations` would make the test tautological with
   `slot_head.py:48`.

### D. Ordering against ft01

- **Now (P0):** steps 1-6. Unit tests niced and single-process (the facts' suites ran that way). Fixture recording is
  load-independent. rustup and the wheel are downloads; the source clone is I/O. No build, no timing, no panel.
- **Box free, ft01 open (P1):** steps 7 and 8 (about 1.5 h in all), each announced with a TSV row and started only
  after `systemctl --user list-units 'ft01*'` shows nothing active and `uptime` load is under 1. Step 9 may start in
  P1 only when ft01's log carries a row that 1M is final (no extension); otherwise it waits.
- **ft01 closed (P2):** steps 9-12. The pin switch last, after ft01's handoff and heartbeat deletion, and after
  ft01's modified `data/jackdaw_ca0c061/*.csv` are committed on main (they are uncommitted there now).
- **Why ft01's comparisons survive the switch:** every ft01 row is in `data/jackdaw_ca0c061/` and its entry says so;
  nothing rewrites those files. After the switch any new comparison with ft01 uses its 42404f6 rows from step 10,
  recorded with the same agent names in `data/jackdaw_42404f6/`. The main `.balatro` is rebuilt only when no ft01
  process can import from it.
- If ft01 extends to 2M, our P1 jobs still fit in the gap between its 1M evaluation and the extension launch only if
  that gap exists; otherwise everything waits about a day. The heartbeat makes that cost idle time, not attention.

### E. JOB 2 method (measurement only, `notes/decisions/rust_speed_measurement.md`)

1. **Wheel and source, both.** The release wheel is what we would install (abi3, manylinux_2_28, glibc here 2.43,
   facts §8; tag v0.2.2 differs from a9604a6 by one docs line). The source build gives `cargo test perf` and a check
   that the wheel's build flags match a local release build (compare one micro-benchmark, wheel vs `maturin build
   --release` installed into a second venv). Source tree: a fresh clone under `~/.cache/jdrust/src` (step 5), target
   dir on disk, not `/tmp`.
2. **Upstream's benchmarks as published:** `cargo test --release -p jackdaw-core --test perf -- --ignored
   --nocapture` (best of 5, `clone_from` subtracted, mimalloc; `perf.rs:1-35`) and `pytest -m benchmark` in the
   source tree with py-rust022 (best of 3, policy excluded). Report beside upstream's table (`docs/api.md:212-228`:
   play five jokers 2.1 us, clone 0.3 us, Gym env about 180k steps/s) with the CPU model and governor.
3. **Comparable boards.** Build the same position in both engines, not a random walk: Red Deck, stake 1, the same
   five jokers by key (a shop C-like board: e.g. `j_joker`, `j_greedy_joker`, `j_jolly`, `j_zany`, `j_half`, none
   random), an Ante 3 Small Blind, hands 4, discards 3, and the same 8-card hand by rank and suit. Rust:
   `GameBuilder(seed).ante(3).select_blind().joker(k)... .card("H_A")... .build()` (`builder.py:30-121`;
   `card()` adds to the hand during a round). Python 0.1: play a panel seed to `selecting_hand`, then set the hand
   and inject the jokers with `card_factory.create_joker` as the golden walks do (`tests/test_pure_score.py`
   `inject`), through `pure_score.scoring_view`. **Sanity:** the two engines must agree on the score of the same
   combo (`Score.total`, `views.py:113-133`, against `ScoreResult.total`); a disagreement is a finding to report
   upstream, and the timing is still valid. Repeat with a second board holding one RNG joker (e.g. `j_bloodstone`)
   to show which path Rust cannot serve (item 6).
4. **What to time.** Python 0.1, shop C's exact path (`scripted_shop.py:217-224` -> `pure_score.Scorer(gs, hand)` then
   `scorer.total(c)` per structural combo; `Scorer.total` is `_score_frozen` = `pickle.loads(blob)` + `score_hand`,
   `pure_score.py:189-199`): (a) `Scorer(gs, hand)` construction (the `_freeze` pickle), (b) `pickle.loads(blob)`
   alone, (c) `score_hand` alone on thawed objects, (d) `total(combo)`, (e) `bounds(combo)` (two scores), (f) one
   whole board evaluation as `_eval` does it (N_HANDS draws x structural combos). Rust, py-rust022: (a') `game.clone()`,
   (b') `game.preview_play(indices)` (clone + real play with jokers, `game.py:334-342`; strictly more work than
   scoring, so Rust's number is conservative), (c') `game.check(action)`, (d') the same whole-board loop with
   `preview_play`. Include the Python-side cost of the call (`encode_action` + `json.dumps`, `game.py:124`): it is
   what we would pay. Time in both Python venvs (ca0c061 is the version ft01's profile was taken on; 42404f6 is the
   version we move to).
5. **Benchmark checklist.** Box idle (no `ft01-*` unit, load under 1, logged before and after); `taskset` to one
   core; warm-up 200 calls; 5 repeats of n calls with each repeat at least 0.2 s; report best and median and the
   spread (perf.rs reports best only; we show both); timer floor measured with an empty loop; same Python 3.13 in
   every venv; note mimalloc in the Rust wheel and that Python's result includes our pickle. One table per operation
   with us per call and the ratio s = t_py / t_rs.
6. **From measurements to an estimate, with the Amdahl bound stated.** ft01's profile (facts §8): learn 172 s, shop C
   136.1 s (79%, 228k scored hands, so about 0.60 ms all-in per scored hand; `pickle.loads` 15.9 s), discard menu
   22.2 s (13%). Overall speedup = 1 / (1 - p + p/s). Report three lines: (i) the ceilings, shop C free 4.8x and shop
   C plus discard menu free 12.6x (facts §8); (ii) the **engine-only** estimate: p_engine = 228k x (c + b) / 172 s
   from the measured per-hand `score_hand` + `pickle.loads` cost, s from item 4, so the gain from swapping only the
   scorer while our Python board construction, sampling and loops stay; (iii) the "all of shop C in Rust" estimate
   at p = 0.79 and the measured s, labelled as requiring a port of our valuation. For the lookahead: count its
   `Scorer.total` calls per decision with one cProfile of about 20 decisions on a shop C board (`baselines.py:58-66`,
   `Lookahead` draws 8 depth 2; light, one core, box idle), then per-decision time saved = calls x (t_py - t_rs)
   against the measured 6.502 s on shop C boards (facts §8), again as a ceiling. Every estimate is labelled an
   **upper bound** because the Rust API has no `score_hand` on arbitrary cards and no stand-in RNG for
   `Scorer.bounds` (used by the honest menus, the discard menu and shop C's "independent" mode; facts §8), so a port
   needs snapshot editing (`to_dict` / `replace_state`, RNG seed in the schema) or new upstream API, whose cost is
   not in these numbers; `preview_play` rolls the copy's real RNG (entry 20's leak). Also state the non-speed cost
   the facts give: the Rust version removes the engine modules we import, replaces `raw_state` with a `Game`,
   changes the action set (version 2, 22 types) and the seeds' runs (facts §8): a port is a new simulator and a new
   encoding for every network, not a pin bump.

### F. What the facts imply that the brief missed

1. **+C rows depend on plain rows on the same version**: `scripted_shop.py --record` aborts if the agent has no
   recorded plain rows (line 1061-1062), and today it reads ca0c061's file (C.4). Order fixed in §B.
2. **The step-0 lookahead panel is an input to readouts, not only a result.** `failure_analysis.py:58` and
   `board_matched.py` pair every agent's fatal blinds with the lookahead's games on ca0c061. After the switch, a
   42404f6 agent's failure analysis would pair across versions. Either the lookahead + C panel is replayed on 42404f6
   (about 6 h; step 13) before the next campaign's readouts, or that pre-registration states the cross-version caveat.
3. **ft01's rows must be replayed too** (step 10) or the next experiment has no same-version baseline for its
   closest predecessor; the brief's "every recorded agent" implicitly includes them once ft01 names its final rows.
4. **Main checkout state**: `data/jackdaw_ca0c061/{eval_summary,eval_histogram,per_seed}.csv` are modified and
   uncommitted on main (ft01's writes). Our branch must not touch those files; the merge waits for ft01's commit.
   The worktree `runs/` links were made on 31 Oct and will miss ft01's 2M checkpoints if the extension runs: re-link
   before replaying ft01@2M rows.
5. **The engine fix in #31 is near-neutral for us** (§A): worth one sentence in the entry so the owner does not read
   the Cerulean Bell change as a rules change that moved results.
6. **Upstream note (goal 3):** the filtered table changes action indices under a trained policy; a short write-up
   under `notes/upstream/` and an upstream issue proposing a flag (filter in the mask, not the table) is a reusable
   piece. No code in this job.
7. **The 42404f6 speedup is for the env, not for ft01.** PR #27 speeds enumeration and encoding; ft01's 15 steps/s per
   lane is 79% shop C. The smoke (step 7) therefore also runs the run07 and run10 recipe envs, where the gain would
   show; the random-play number alone would overstate what training gets.
8. **Nothing in the facts looked wrong.** Two wordings to tighten in the entry: "replay of every recorded agent"
   means the 121 `reevaluate.py` rows plus the §B minimum of +C rows (the other 47 +C rows stay on ca0c061, stated),
   and entry 21's "lookahead (over an hour)" is now about 6 h.

## 4. Risks

- **ft01 extension**: adds about a day of waiting; no plan change, the heartbeat carries it.
- **An unexplained divergence below Ante 8 for an honest agent** (the escalation rule): would mean an equivalence
  claim of #27-#29 fails on a path the tape and walks missed. Then the upgrade stops until diagnosed; the pin does
  not move on a divergence we cannot name.
- **Win count moves at Ante 8**: expected to be possible (Amber Acorn rows, Bell flag). The entry reports it as a
  version difference, paired per seed, and the README's headline stays "11 of 3,600 on ca0c061" with the 42404f6
  count beside it; the first 42404f6-trained agent will be compared only with 42404f6 rows.
- **Merge conflicts** in `site/lab_notebook.html`, `README.md`, `data/runs.csv` with ft01's close-out: rebase in the
  worktree, resolve by keeping both entries, re-run the page builder before the fast-forward.
- **Rust build size/time**: the workspace plus dependencies may take 10-20 min and several GB; under `~/.cache` with
  348 GB free that is fine; never on the 7.3 GB `/tmp`.
- **Comparable-board drift**: if `GameBuilder.card()` cannot place a given hand (e.g. duplicates), fall back to a
  hand both engines can hold and report the exact cards; never compare different hands.
- **Two CSV writers**: the queue script runs plain then +C in one unit; the ft01 thread has stopped writing by P2.

## 5. Verdict

APPROVED WITH CHANGES: (1) keep the full action table through the `_card_actions` seam with the re-enumeration test (A);
(2) replay scope = all 121 `reevaluate.py` rows + baselines + the +C minimum set (run07, run08, gapw01, slot01, then
ft01's final rows), with the pre-stated escalation rule, the Ante-8 bound (0.08 blinds) written into the entry, and the
other 47 +C rows and the lookahead explicitly not replayed (B); (3) plain rows before +C rows, because the arm-A check
must read the installed commit's directory (C.4, F.1); (4) the results-page upgrade card becomes a list of version
pairs and the entry-27/31/32 pairings keep reading ca0c061 (C.3); (5) the lookahead step-0 panel on 42404f6 is logged
as a required follow-up before the next campaign's failure analysis (F.2).
