# AO cut design review — Gemini 4 Neon (18 Dec 2026)

Reviewed: `notes/decisions/v3/ao_cut/design.md` and `notes/decisions/v3/ao_cut/brief.md` against checkout `/Users/garfield007/.t3/worktrees/balatro_rl/ao-cut-4b506ae77a274321` at commit `a4ea3eaa` (`ao-cut`).

## Verdict: BLOCKERS

The core architecture — `v3_play.py` reproducing the V3 native path (22-key row, 22-field `VisitStats`, 9-key native `identity`, same wrapper order and checkpoint/merge schema with `native_eval.py` and `joker_order_check.py` untouched), `arm_records.py` keeping historical V3AO1 panels readable through `--summary-only` / `panel_valid.py` / `export_rows.py`, and keeping `native/` and all 12 `public_view.V2_SOURCES` untouched (`digest() = ba50e1b7`) — is sound. Three blockers need fixing in the design before code lands.

---

## Blockers

### 1. Equivalence proof isolation fails on `public_view.digest()` and macOS `spawn` workers (can fail or silently run new-vs-new)

- **Evidence:**
  - `notes/decisions/v3/ao_cut/design.md:96-98, 102-103`: runs the old path from a `git archive` export of `50f606de`'s `scripts/` into a scratch folder, and drives both legs through `v3_eval.play`.
  - `scripts/v3_eval.py:321, 369` calls `public_view.digest()`, which (`scripts/public_view.py:631-637`) resolves `here = Path(__file__).resolve().parent` (`<scratch>/scripts`) and globs `(here.parent / "native/crates/balatro_native/src").glob("*.rs")`, raising `FileNotFoundError` if `native/crates/balatro_native/src` is not present beside the exported `scripts/`.
  - `scripts/v3_eval.py:446-448` runs worker jobs through `ProcessPoolExecutor(workers, mp_context=mp_context, initializer=cap_torch_threads, initargs=(worker_threads,))`. On macOS `.venvs/py-j130/bin/python`, `multiprocessing.get_start_method()` is `"spawn"`. Spawned workers start fresh interpreters that do **not** inherit a parent process's `sys.path.insert(0, ...)`: they either fail with `ModuleNotFoundError` (`machine`, `rust_shop_panel`, `v3_play`), or—if `PYTHONPATH` points to the worktree's `scripts/`—silently import the worktree's modules during the old leg, turning the old-vs-new comparison into a self-comparison that would not catch a real difference in `v3_play.py`.
- **Fix:**
  1. Export both `scripts` and `native/crates/balatro_native/src` from `50f606de` into the scratch folder (or symlink `native` next to `<scratch>/scripts`).
  2. Run each leg in its own subprocess with `PYTHONPATH=<that leg's scripts dir>` (and `-P` / `PYTHONSAFEPATH=1` so the CWD/worktree is not on `sys.path`), and assert the loaded module's `__file__` inside the worker process (plus confirm the old leg runs `rust_shop_panel` while the new leg runs `v3_play` with `rust_shop_panel` and `rust_scripted_shop` absent from `sys.modules`).

### 2. Contradiction on `--joker-layer` refusal in `check_args` vs `tests/test_v3_trainer.py` breaks `prelaunch_check.sh:21`

- **Evidence:**
  - `notes/decisions/v3/ao_cut/design.md:76-77` (§2.4): "`--joker-layer` stays as an option so old manifests' args still parse, and `check_args` refuses it with a clear message (AO retired 16 Dec 2026)."
  - `notes/decisions/v3/ao_cut/design.md:142-144` (§4): "the recipe lists that record A2's command lines keep ao1 as history and only parse, so the refusal sits in `check_args` behind a separate check they do not reach, or they assert the refusal."
  - `tests/test_v3_trainer.py:212-216`: `parse(argv)` calls **both** `p.parse_args(argv)` and `tpb.check_args(p, args)`.
  - `tests/test_v3_trainer.py:274-295, 302-305`: `test_recipe_command_lines_parse`, `test_no_ao_recipe_is_a2_without_the_joker_layer`, and `test_v31_recipe_is_a2_with_the_policy_and_hand_cap` all call `parse(...)` on historical lists containing `--joker-layer ao1` (`RECIPE`, `ABLATION_A`, `ABLATION_A2`, `V31`).
  - `notes/decisions/v3/noao_baseline/prelaunch_check.sh:21` runs `pytest -q -p no:cacheprovider tests/test_v3_trainer.py -k "recipe_command_lines or no_ao"` (which `install_night.sh:31` gates every No-AO launch on).
  - The first option in §4 ("in `check_args` behind a separate check they do not reach") is impossible because `parse()` invokes `check_args()` directly: refusing `--joker-layer` in `check_args` without updating those tests breaks `prelaunch_check.sh:21`, whereas moving the refusal out of `check_args` violates §2.4.
- **Fix:**
  - Keep the `--joker-layer` refusal directly in `train_ppo_baseline.check_args`.
  - In `tests/test_v3_trainer.py`, parse the historical AO1 command lists (`RECIPE`, `ABLATION_A`, `ABLATION_A2`, `V31`) with `tpb.build_parser().parse_args(...)` for their historical diff assertions, assert that `tpb.check_args(p, ...)` refuses them, and keep `parse(NO_AO)` passing (so `prelaunch_check.sh:21` passes while proving AO1 is refused). Also remove `--joker-layer ao1` from `tests/test_v3_trainer.py:383` and `JokerOrderLayer` from `tests/test_v3_trainer.py:505, 511, 521`.

### 3. Minimum test 6 (`tests/test_data_csv_gz.py:308-312`) fails or becomes vacuous under the stated edit

- **Evidence:**
  - `notes/minimum_tests.md:21-22`: `tests/test_data_csv_gz.py` is minimum test 6 (required to pass before and after recording a panel).
  - `notes/decisions/v3/ao_cut/design.md:134-136`: "the stream-list guard reads `v3_play.py` instead of `rust_shop_panel.py`; the two tests of `rust_shop_panel.record` ... retire with it".
  - `tests/test_data_csv_gz.py:308-312`:
    ```python
    def test_guard_stream_list_covers_every_recorded_stream():
        src = (gd.ROOT / "scripts" / "rust_shop_panel.py").read_text()
        import shop26_stage_c as sc
        written = set(__import__("re").findall(r'"(\w+)\.csv\.gz"', src)) | {n for v in sc.STREAMS.values() for n in v}
        assert written and written <= set(gd.STREAMS), written - set(gd.STREAMS)
    ```
  - `v3_play.py` drops `record()` and writes no `*.csv.gz` files, and `shop26_stage_c.py` is deleted (§5A). Pointing this regex at `v3_play.py` yields `written = set()`, which immediately fails `assert written` — and dropping `assert written` would silently turn the guard into a vacuous `set() <= set(gd.STREAMS)`.
- **Fix:**
  - Replace the regex scan of `rust_shop_panel.py` with a check over the actual committed `data/**/shop_baseline/*/*.csv.gz` files (asserting the set of stream stems on disk is non-empty and `<= set(gd.STREAMS)`), rather than pointing the `.csv.gz` regex at `v3_play.py`.
