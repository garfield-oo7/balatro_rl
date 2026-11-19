AGREE

Fable 5.2 seat, shop26 freeze council of 19 Nov 2026. Read-only review of commit `0cd1275f5`, as briefed: the changes
since round 3 (`git diff 915f732a4 0cd1275f5`) in `scripts/`, `tests/` and `shop26/stageB_prereg.md` (B below).

**This AGREE covers `0cd1275f5` only. It is not an agreement to freeze the branch head.** While I reviewed, the branch
moved: `shop26_check.py`, `shop26_readout.py`, `shop26_stage_b.py` and `tests/test_shop26.py` were edited in the worktree
at 19:43-19:46 SGT, and commit `1eb9e2757` ("today's council (Sol r4) fixes", 19:47 SGT) also changes
`rust_shop_panel.py` and B. I did not read that commit's diff or Sol's round-4 file: the diff is the other seat's
findings turned into code, and the brief keeps the seats apart. No seat has looked at `1eb9e2757` on my evidence. It
needs its own look before a freeze (see should-fix 1).

How the checks were kept on the briefed commit: every file I read had the committed line count when I read it. Every
diagnostic in this report was run on the `0cd1275f5` blobs, loaded from git in memory (one core, no file written). One
earlier run that had imported the edited worktree was discarded and repeated.

## 1. Round-3 items against the code at 0cd1275f5

| Item | Status | What I checked |
|---|---|---|
| Sol 1 resume | CLOSED | `run_job` (`rust_shop_panel.py:304-334`): an s26 line with other thresholds or identity stops the run (316); a cached game with recorder rows or labels and no side file stops it (325), so no second line for a deal; the label count is compared with `k_labels` (332). `pin_manifest` pins `chunks` and `offer_log` (820). B section 5 states the policy |
| Sol 2 / Opus N1 `pairs` | CLOSED | `shop26_check.pairs` (199-273): baseline against its own list; summary against first-eligible rows; K list = baseline's eligible games on the partition; Kk and Kf hold exactly the K list. In memory: an empty K list with no eligible game gives 0 fails and "NOT EXERCISED"; with one eligible game it fails. `deal_list` on an empty file returns `{}` |
| Sol 3 readout inputs, control streams | CLOSED | `scan_rows`, `union_controls`, `ao2_rows`, `family_rows`, `k_cells` (`shop26_readout.py:261-307, 422-430`). In memory: a K out missing from `gate` stops with the missing keys; family AO2 without `--ao2` stops. `control` requires the 11 `CONTROL_STREAMS` as lists on both sides; `run_job` and `merge_chunks` give every s26 cell all 11, so the requirement can be met |
| Sol 4 / Opus S-a power | CLOSED | `nct_power` (122-138), run on the committed blob: size 0.05000 at df 1, 2, 29 and 800; 80% factors 16.334 (df 1), 5.6535 (df 2), 2.8987 (df 29), 2.805 (df 800) |
| Sol should-fix 1 / Opus S-e | CLOSED | Stone gate at `joker_order_rule.py:625-634`: after terminal `protect_live`, before `need` and the permutation loop; status `stone`, `unsupported` empty, both idle counts set. `ao2_exit` logs a hidden Antes 1-2 copier board (`shop26_stage_b.py:298-301`). `o2_readout` stops on a held-copier row with no status or a public one with no idle counts (370-378) |
| Sol should-fix 2 | CLOSED | `execute` (`copier_trade_rule.py:309-344`): one `try` holds the sale, the refresh, the buy lookup, the buy and all five post-conditions; `sold` is set before the sale step; any exception after it becomes `HalfSwap` with the deal and both sort ids. B section 4 names `pairs` |
| Sol should-fix 3 | CLOSED | `exit_order` `-` for an empty board (`rust_scripted_shop.py:1647`); `rank_order` ranks by `n_trades > 1` and fails a ranked trade with no saved order; `validity` prints the INFO round count; B section 9 defines the trace replay |
| Sol should-fix 4 / Opus S-c, S-d | CLOSED, see should-fix 4 | `cmd_gate` prints the short floors (HOLD), interval, sales, Kf removals and no-trades (STOP), the AO limit and 0.11; `coverage` breaks down by copier, path and fullness, exit target and validity; `bank` exists and requires the full Kk set |
| Sol should-fix 5 | CLOSED | "interval unavailable, fewer than two clusters" (574) |
| Opus N2 | CLOSED | `arm_streams` splits `ao_log` for `ao2` arms (122-131); the control test builds both cells through `run_job` and `merge_chunks` |
| Opus S-b | CLOSED | `family_rows` stops without `--ao2` for family AO2 (confirmed in memory) |
| Opus S-f, S-g | CLOSED | B section 7 step 4 (one block, its own lists and checks); B section 6 defines a probe path, and `coverage` counts exactly that |

## 2. Defects introduced after round 3

None that makes a result wrong or blocks a step. Notes per file:

- **`shop26_readout.py`.** Input validation is exact-set (`require_keys`) before any number in every command. `k-lists`
  writes one list per partition, each inside one block (tranche, rest, extension; tranche only under `--smoke`). The
  gate order matches plan 3.5: coverage, then V's point estimate, then the interval. On synthetic data I reached HOLD,
  STOP and "C1: value confirmed", and the smoke path (`lists`, `k-lists`, `o2`, `tranche`, `gate`, `bank` with the
  smoke block). The two "not confirmed" branches I read only. `bank` hashes a canonical order and gave a stable value.
- **`shop26_check.py`.** As in the table. `control` compares row fields, final hash, chain, then each required stream
  per deal. The recorder and AO log columns hold no timing field besides `seconds`, which is skipped.
- **`rust_shop_panel.py`.** Resume fails closed in each case Sol named. The restart no longer compares `git` and
  `git_dirty`; identities (with the code sha256s) are still compared, so pinned code cannot change under a restart.
  The dirty check reads `git status` unstripped, so the 3-character offset is right on the first line too.
- **`copier_trade_rule.py`.** A label or event callback that raises just before the sale step is also reported as
  `HalfSwap` although nothing was sold yet. The run stops either way; the label is conservative.
- **`joker_order_rule.py`.** The Stone row leaves `n_cands` empty, which the shadow passes through.
- **`shop26_stage_b.py`.** All 38 `CODE_FILES` exist in the commit. Project modules a pinned file imports that are
  not pinned: `machine.py` and `raw_files.py` (tools, no game logic) and `spectral_layer.py` (imported only under
  `pack_rules`, which no s26 arm sets). The hidden log row does not raise `ao2_firings`; nothing compares the two.

## 3. Walk of section 7 and the smoke

| Step | Commands | Runs at 0cd1275f5? |
|---|---|---|
| 0 | `shop26_expected_identity.py` | The expected-identity file is not in the commit. That is planned (B section 8), but nothing starts until it is generated on Linux at the frozen code, in a checkout that has the three models, and committed |
| 1 scan | `scan-list --block initial`; runner with `--arms AO26 --deal-list --expect --out --fresh`; `validity` | Yes. Risk: memory, should-fix 2 |
| 2-3 | `lists`; runner `--arms AO2` on `ao2_list_initial.txt`; `validity`; `control` with `controls_initial.txt` | Yes. Every lineage has controls, so no list is empty |
| 4 | `extension`; if taken, the same four commands on the extension block with `lists --extension` | Yes. `lists --extension` rewrites the initial lists with the same bytes |
| 5 | `o2 [--extension]` | Yes |
| 6 | `k-lists FAMILY`; runner with the two K arms on `k_FAMILY_tranche.txt`, `--agents` from the printed list; `validity`; `pairs ... --partition 922000-922999`; `rank-order`; `tranche` | Yes. `tranche` cannot run if the tranche has no eligible game at all (`--kk` needs an out); not expected at 3,000 games |
| 7 | the same on `k_FAMILY_rest.txt` and `k_FAMILY_extension.txt`, one out and one `pairs` per partition | Yes. `pairs` and `control` take exactly one baseline out per block |
| 8 | `gate FAMILY ... --kk <all partitions> --kf <all>`; `bank` | Yes on synthetic data. First real run of `coverage` and of a rebuilt probe path would be here: should-fix 3 |
| Smoke | the above with `--smoke` on 972000-972009; restart of one out | Yes. AO2's smoke list is all 30 games (union plus every other deal as a control). A K list names only lineages with games; none at all is "not exercised" |

## MUST-FIX

None at `0cd1275f5`.

## SHOULD-FIX

1. **Review `1eb9e2757` before freezing, and write the expected identities after it.** It changes two `CODE_FILES`
   modules (`shop26_stage_b.py`, `rust_shop_panel.py`), so identities made at `0cd1275f5` would be refused. The round-3
   lesson was the same: the fixes to a round were the unreviewed part.
2. **Project memory before the production scan (not measured; could block steps 1 to 8).** The runner's parent merges
   every chunk and writes one `results.json`; `validity`, `control`, `pairs` and every readout command parse the whole
   scan out, and `gather` (222-246) keeps every stream of every out alive. B section 11 puts the scan's per-game files
   at about 2.5 GB; the Linux box has 14 GB and showed 7 GB available during this review. Add to the smoke report: bytes
   of `results.json` per game and the peak memory of `validity` on the smoke out, scaled to 15,000 and 24,000 games.
   If that does not fit, have `gather` keep only `rows`, `k_log` and `s26_exits`. Splitting the scan by lineage is not
   a way out at this commit, because `pairs` and `control` take one baseline out.
3. **Run every readout command in the smoke, and test `coverage` from a side file on disk.** No test at `0cd1275f5`
   calls `cmd_lists`, `extension_counts`, `o2_readout`, `cmd_gate`, `coverage` or `bank` (`git grep` on the commit's
   tests is empty); I ran them with the side files and `Rebuilt` faked. Add `extension`, `o2`, `tranche`, `gate` and
   `bank` with `--smoke` to section 10. The side file itself is also untested: both `run_job` calls in the tests pass
   no checkpoint folder, so the gzip JSON is never written, and both `Rebuilt` tests use labels still in memory. The
   smoke will exercise the write, and `validity` reads only counts. A rebuild from a record read back from disk first
   happens in `coverage` at step 8, and under `--smoke` the probe range is empty. The failure to expect there is not a
   crash: a rebuild that does not reproduce the saved buy decision sets `ok` false, lowers `probe_paths` without a
   message, and can turn the route into HOLD. Add one test that plays 972018 as KkAO2 through `run_job` with a
   checkpoint folder, loads the written side file, and calls `coverage` with `PROBE` set to hold that deal; it must
   count one probe path. Have `coverage` print the deals whose rebuild failed.
4. **STOP text (before step 8).** "Kf copier removed" sums `k_copier_removed`, which counts any removal. Plan 3.5 asks
   for resale: also print the games with `k_removed_sold == 1`. Add the plan's sentence that the benefit of teaching is
   unresolved when the interval's upper end is above 0.
5. **Resume messages.** A checkpoint line cut short by a kill reaches `json.loads` (`run_job`, 307) and ends in a
   traceback, not "use a new --out". Catch it and raise the same refusal. Say in B section 5 that a rerun replaces the
   whole out, not one cell.
6. **Readout output.** Each readout prints the checker's "PASS ... cell once" lines before its JSON (`gather` calls
   `c26.cells`). Harmless to read; it breaks anything that parses the output.

## What I did not verify

- Commit `1eb9e2757`, the worktree edits that became it, and Sol's round-4 file. Not read.
- Any game, the smoke, pytest (the tests on disk moved with the worktree, so I ran none), a build or a live resume.
  The test results are the build thread's.
- `gate`'s coverage, `bank` and the probe rebuild on real side files; whether a side record survives the JSON round
  trip well enough to rebuild from; the control check on a real game.
- Memory and run time at production size; model, wheel and dependency bytes; whether the engine raises only
  `IllegalActionError` for an illegal clone step.
- Advisor: the built-in Claude Code advisor tool (set to Fable in the owner's settings, per `AGENTS.md`). Its call
  before I wrote this file timed out. Its call on the finished file answered: it agreed with the scoped verdict and
  asked for three corrections, which I checked against the commit and made (the test grep rerun on the commit, this
  line, and the probe-rebuild wording in should-fix 3). It is not independent of my reasoning.
