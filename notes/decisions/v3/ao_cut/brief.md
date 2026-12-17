# Brief: cut the AO and scripted-shop code (thread brief, 18 Dec 2026)

Read /Users/garfield007/.claude/plugins/cache/cursor-plugins/pstack/0.15.51/skills/poteto-mode/worker.md before anything
else, then work in poteto-mode. This thread runs on Opus 5.5 at high effort with ultracode on.

## Why this exists

The owner's rule (16 Dec 2026): "There should be no scripts at all anywhere ... that dictates game being played in any
way." The scripted joker reorder (AO) and every other scripted shop rule are retired for new work. The rule holds
today only because switches are off:

- `scripts/v3_eval.py` plays every no-AO (arm `V3`) evaluation game through `rust_shop_panel.run_job`. That builds a
  `rust_scripted_shop.ShopController` and calls `rust_scripted_shop.play_seed`. `rust_scripted_shop.py` (about 2,550
  lines) and `rust_shop_panel.py` (about 2,660 lines) hold dozens of old rules (AO, lookahead hand play, reroll and
  swap rules, shop07-26 and round 28-33 checks), each switched per arm. Arm `V3` is
  `dict(scripted=False, money=False)`.
- `scripts/v3_train.py` trains through the native engine. It imports `joker_order_layer.JokerOrderLayer` only in
  `capture` and `restore` (checkpoint bundles).

Goal: training and evaluation of no-AO arms run on code that holds no scripted rule, and the retired files go.
This is step 3 of the owner's order. It comes after the `main` clean-up (done, `main` 74bd800b) and after a2 was
combined with that `main`, and before the Neon performance pass and the No-AO baseline's night 1. The performance pass
will tune the evaluation loop this thread produces, and the baseline will be measured on it, so the cut lands first.

## Where to work

- Base: `a2-two-step-tarot` at its pushed head (the merge of the cleaned `main`). Make a T3 worktree on a new branch
  `ao-cut` from it. Never work in `~/personal_projects/balatro_rl` (the home checkout stays on `main`) or in `jobs/`.
- Python: `.venvs/py-j130` (jackdaw 1.3.0). Never create, change or reinstall any venv.

## What to read first

- `notes/decisions/disk/main_cleanup/README.md` and `decisions.tsv`: the 73 rows marked `second-pass` are the files the
  clean-up deferred because the v3 code still imports them (`held_by` names the importer). `remove-1c.txt` lists 60
  tests the clean-up retired by judgement and also deferred; decide each with the cut.
- `notes/decisions/v3/decisions.md` (the latest rows), `notes/decisions/v3/noao_baseline/hypothesis.md` (the pre-registration
  approved on 17 Dec), and `AGENTS.md` sections "Joker order", "The network learns everything", "Tests".
- `scripts/v3_eval.py`, `scripts/panel_valid.py`, `scripts/export_rows.py`, `scripts/ao_check.py`,
  `scripts/native_eval.py`, `scripts/v3_train.py`, and the job scripts in `notes/decisions/v3/noao_baseline/` that call them
  (`supervisor_v3noao.sh`, `install_night.sh`, `night2_check.sh`, `dryrun.sh`, `fake_eval.sh`).

## What to build

1. **A no-AO evaluation path of its own.** The play loop, job chunking and result merge that `v3_eval.py` needs, with
   no `ShopController`, no arm flag tables and no import of any rule module. Same outputs: `results.json`, per-game
   rows, identity, the mechanics counts and end flags that `panel_valid` and `ao_check` read.
2. **Training without AO support.** `v3_train.py` refuses `--joker-layer ao1` with a clear message and no longer
   imports `joker_order_layer`. Resuming the No-AO baseline's own bundles must still work (it has not started, so
   there are none yet; the dry run's fake bundles must pass).
3. **Old results stay readable.** v3.0, A, A2 and v3.1 were trained and evaluated with AO. Their recorded panels must
   still read with `--summary-only`, still pass `scripts/panel_valid.py`, and still export identical CSV rows (on 17 Dec
   the re-export of v3.0, A and A2 gave their 12 rows identical in columns 1-29; repeat that). Constants that old
   records need (column names, arm names, `ao_check`'s AO arm list) move into one small module. `tests/test_ao_rule.py`
   keeps passing.
4. **Remove the retired files** once nothing kept imports them: the 73 `second-pass` rows plus whatever the cut
   frees, and the 1c tests you judge retired. The old code stays in git history and the `archive/` tags.

## What must not change

- The 12 files in `public_view.V2_SOURCES` and everything under `native/`: `public_view.digest()` must still give
  ba50e1b7. Never regenerate `native/crates/balatro_native/tests/data/E_inject.json`.
- The reward, the observation, the action masks and the training recipe.
- `data/`, `jobs/` (keep `jobs/v3a2`), `archive/`, other venvs.
- No new script that decides anything in the game.

## The proof that behaviour did not change

Old path and new path, same model, same deals, must give identical per-game rows (every column except timing).
Use a small no-AO model (for example one saved by the dry run's short training, or a freshly initialised V3 model
saved with a V3 manifest) on about 50 non-panel deals from a test block. Keep it within 2 cores and about 10 minutes;
that counts as a test. Anything larger is evaluation: it runs only between 23:00 and 08:00 SGT with the owner's
approval for that night, so ask first.

Then at the final code, once: the unit tests (compare with the merged a2 baseline; the 19 tests that already failed
on `main` may still fail, nothing else may newly fail), `scripts/gzip_data_csv.py check`, `tests/test_ao_rule.py`,
the No-AO dry run (`dryrun.sh`, 19 scenarios, 117 CHECK lines, all ok), and the digest check.

## Approvals and reviews

- **Deleting files:** no file is removed before the owner approves its path list. Put the list, with the reason for
  each group and what imports it today, on a decision page
  `~/scratch/visuals/balatro_rl/ao-cut.html` (self-contained, light and dark), opened with `open -a Safari`. Never
  `html_render`.
- **Reviews at checkpoints** (after the design, after the code, after the deletions): GPT-6.3-Astra
  (`codex/gpt-6.3-astra`, reasoningEffort high) and Gemini 4 Neon (`antigravity/gemini-4-neon`), blockers only.
  No Sol. Check every reviewer claim against the code or data before relaying it. Reviews go in
  `notes/decisions/advisor/ao_cut_*.md`.
- **Push only when the owner says so.** Commit as you go.
- Record decisions as rows in `notes/decisions/v3/decisions.md`.

## Limits

- Mac only. Never the Linux box.
- No training or evaluation launches, no `launchctl` changes.
- State the expected memory and cores in every sub-agent brief. No `git grep` across all refs (on 17 Dec one read about
  55 GB and hit the memory limit); search the working tree or one ref.
- Times in SGT (`TZ=Asia/Singapore date`; the Mac clock is IST).
- Replies to the owner: "Decision needed" first, plain language, terms explained.

## Done means

Branch `ao-cut` committed, the equivalence proof and final checks recorded under `notes/decisions/v3/ao_cut/`, both
reviews passed with no open blockers, the owner's approved path list applied, and a short report to the owner with
what changed, what was checked, and anything left.
