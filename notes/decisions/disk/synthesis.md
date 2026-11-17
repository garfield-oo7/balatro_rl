# Disk review synthesis, 17 November 2026

Inputs: `review_A.md` (Linux box), `review_B.md` (Mac `~/jru`), `review_C.md` (git history and the scripts that
write files). This synthesis checked their main numbers against the disks (section 2), resolved where they
disagree (section 3), and turns them into one plan. **Nothing was deleted, moved or changed.** The only file written
is this one, plus one throw-away read-only measuring script in the session scratchpad. The shop21 Stage B job in
`~/jru/shop21_work/run_b` was not touched. Sizes are decimal GB (1 GB = 1,000,000,000 bytes).

## Decision needed

1. **Make an off-machine copy of the irreplaceable models first?** Options: external SSD / cloud drive / not now.
   Recommend **external SSD, before anything else** (about 3–5 GB; see action 1).
2. **Lift "no cleanup of `~/jru`" and "keep, read-only" for a staged clean-up after shop21 closes?** Options: yes,
   staged, one action at a time, each approved / not yet / never (buy more disk). Recommend **yes, staged**.
3. **Where do closed experiments live?** Options: inside the 20–30 GB working folder (compressed, milestones only) /
   on the external drive (everything, uncompressed) / both. Recommend **both**: a lean copy on the Mac, the full
   archive on the drive.
4. **From the next campaign on, keep only the latest two recovery checkpoints plus named milestones?** Options: yes /
   keep every checkpoint. Recommend **yes**, for new experiments only; frozen ones keep what their plan names.
5. **Build the four process changes in section 7 before the next campaign?** Recommend **yes**, as one small
   reviewed change after the shop21 write-up.

### Why these recommendations
- The shop13c finals (the frozen reference agent) and every later model exist **only on this Mac's one disk**. The
  run09, run09m and run10 models exist **only on the Linux box**, which was unreachable yesterday. Neither GitHub
  nor the git history holds any model. A second copy is needed whatever the size question.
- About 180 GB of the Mac's `~/jru` is repeated copies, compressible text or rebuildable build output. The evidence
  the project needs fits in about 20–30 GB once it is stored once and compressed.

## 1. The short answer

| | Mac `~/jru` | Linux checkout + its worktrees |
|---|---:|---:|
| Size as `du` reports it | 239.8 GB | 24.7 GB |
| Real space it holds (APFS "private" bytes, see below) | about 195–216 GB | 24.7 GB (no clones on Linux) |
| Can be retired after the preservation steps | about 180 GB | about 15–20 GB |
| Lean working set afterwards (estimate) | about 20–25 GB | about 5–10 GB |

Two terms: an **APFS clone** (`cp -c`) is a copy that shares the original's disk blocks until one side changes, so
`du` counts it twice but it costs almost nothing. A file's **private bytes** are what deleting it would actually free.

**The bloat is a Mac problem.** The Linux box is already inside the 20–30 GB goal (19.0 GB checkout).
Git and GitHub are small (about 0.25 GB) and need no change: rewriting history would save almost nothing and break
the commit IDs that manifests and frozen plans cite.

## 2. Spot-checks of the reviewers' numbers

| Claim | Reviewer | My check | Result |
|---|---|---|---|
| shop10–20 `*_work` folders, du | B | `du -sk`: 129.4 GB total | matches B's rows |
| Old scratch is private, not shared | B | private-size walk: `shop17_work` 5.126 alloc / 5.126 private; `shop20_work/run/data` 3.713 / 3.713 | confirmed |
| `main` costs nothing extra | B | `main/data` 3.767 alloc / **0.000 private** (shared with shop21 clones) | confirmed |
| 25.7 GB of `data/` in production copies matches main | B | `du` of the 12 production `data/` folders: 28.5 GB; B's matched subset 25.7 GB fits inside | consistent (match itself not re-hashed) |
| Panel JSONL 5.69 GB vs `results.json` 5.60 GB | C | `stat` sums: shop19 3.127 / 3.081, shop18 2.091 / 2.059, shop20 0.474 / 0.464 | exact match |
| Linux checkpoints 13.55 GB, 3,557 files | A | `find … ppo_*_steps.zip`: 3,557 files, 13,554,888,704 bytes | exact match |
| Linux 11.83 GB retention saving | A | not re-run | treat as a **ceiling** |
| `.git` about 0.25 GB | C | `du -sk .git`: 0.247 GB; no garbage | confirmed |
| Checkpoint every 50k steps, never expired | A, C | `scripts/train_ppo_baseline.py:262` `MILESTONE = 50_000`; save at `:297`; fallback `CheckpointCallback(save_freq=max(50_000 // n_envs, 1))` at `:801`; no deletion anywhere | confirmed |
| Panel writes JSONL and then `results.json` | B, C | `scripts/rust_shop_panel.py:324-327` appends each game to `ckpt/*.jsonl`; `:624-626` dumps the merged `results.json`; JSONL is left in place | confirmed |
| Bundle heads are on GitHub | A, B | `git ls-remote` tips equal cached refs; 4 sampled Mac project bundles are ancestors of `origin/jackdaw-rust-upgrade`; `native_obs/jd_cb107f4.bundle` is **not** (separate jackdaw history) | confirmed |
| Linux bundles `e8533f31`, `cf993c33` pushed | A | `git bundle list-heads` over ssh; both heads are ancestors of the GitHub branch | confirmed |
| Raw `results.json` in the 12 production copies | (new) | `stat` sum: 41 files, 8.45 GB | |
| Training checkpoints in the production copies | (new) | 840 files, 6.24 GB | |
| `final.zip` on the Mac | B: 149 under `runs/` | 177 files anywhere in `~/jru`, 1.28 GB including copies | |

New measurement: a 20 MB slice from the middle of two raw `results.json` files compressed about **46 times** with
gzip (shop20 and shop18). That is two samples, not a census; full-file ratios may differ.

## 3. Where the reviewers disagree, resolved

- **Linux `runs/` 14.8 GB vs the earlier "14 GB".** Same thing in different units: 14,795,034,624 bytes is 14.8 GB
  decimal or 13.8 GiB, which `du -h` prints as "14G". No real difference.
- **B says the Mac scratch is mostly private, not shared clones.** Confirmed above, and the cause is now known: those
  copies were made with `git clone` from a bundle or from another local copy (`git remote -v`: `shop19_work/run` ->
  `shop19_work/run.bundle`, `shop10_work/devA` -> `shop10A.bundle`, `shop18_work/build` -> `shop17_work/build`).
  Such a clone writes every working file afresh,
  so each copy paid for the whole 3–5 GB `data/` again. Only the shop21 folders, made with `cp -c`, share blocks.
  Consequence: deleting `main` alone frees almost nothing today; deleting an old scratch copy frees nearly all of it.
- **Savings lists overlap.** B's action 1 (scratch) already contains many of C's bundles and checkpoints; A's numbers
  are Linux only. Section 6 gives one de-duplicated total.
- **C "did not verify every bundle"; B verified 98 of 99.** B's check stands (and my sample agrees). The 99th,
  `jd_cb107f4.bundle`, must be kept.
- **The Linux disk dropped about 60 GB during review A.** That was other projects (BalatroLLM `runs/` folders)
  shrinking, not this project and not savings from the review.
- My `du` for shop17/shop18 differs from B's by ±0.09 GB. A local `git clone` hard-links git objects between copies
  (e.g. `shop18_work/build` from `shop17_work/build`), and `du` charges a hard-linked file to whichever folder it
  meets first. Not real change.

## 4. What caused the bloat

1. **`~/jru` was meant to be temporary.** The Linux coordinator created it on 9 November as scratch space when the
   Mac became a second worker over ssh. The port branch could not be pushed then, so code travelled as **bundles**
   (a single file holding git history) and each Mac job was a `git clone` of a bundle. `mac_setup.md` says to remove
   `~/jru` "when done". On 16 November the Linux box went down, the Mac became the only machine, and the takeover
   cloned GitHub into `~/jru/main`. The scratch area became the permanent home.
2. **Every job copied the whole history of results.** Each clone carried all of `data/` (3.77 GB now, grown by
   about 3.7 GB in two weeks). shop18–shop20 alone made about 15 source copies. `blinds.csv` (one row per blind,
   including a full JSON description of the joker board on entry and exit) is **90.6 GB across the tree**, 5,204
   files, mostly the same files repeated.
3. **The panel stores every game twice, uncompressed.** Once as resumable JSONL (one line per finished game, so a
   crashed panel can restart), then again merged into `results.json`. Closed shop18–20 panels: 5.7 + 5.6 GB. The
   text compresses about 46 times.
4. **Training keeps every checkpoint.** A checkpoint is a saved copy of the network so a crash loses at most 50,000
   steps. They are never thinned: about 20 files (about 150 MB) per copy per million steps on the Mac; 13.55 GB on Linux.
5. **Build output and transfer files pile up.** 23 Rust build folders (`target/`, rebuildable) 11.5 GB private;
   99 bundles 6.6 GB.
6. **Nothing ever retires anything.** The protocol has no storage step at close-out, the owner's "no cleanup of
   `~/jru`" rule froze the scratch, and each campaign marked its production copy "keep, read-only".

Python environments are **not** a real cost: 24 venvs add up to 17.3 GB in `du` but only 1.1 GB private (shared blocks).

### Where the Mac's 195 GB of private space sits

| Group | Private GB | What it is |
|---|---:|---|
| shop10–20 scratch (build, dev, smoke, page and test copies) | 78.8 | repo copies; a few hold unreconciled edits |
| Kept parts of shop10–20 `_work` (`run`, `aov`, `money`, `facts`, `games_951000`, `shop10_work/module`) | about 49 | production evidence **plus** 3 full repo copies: `shop20_work/facts/{run,build}`, `shop19_work/money/build` |
| Frozen production copies `shop10_run`–`shop17_run` | 21.5 | about 12.9 GB of it is `data/` (mostly repeated from main) |
| Older work: `shop04`–`08_work`, `native_obs`, `wt_sapi`, `wt_launch`, `attic`, small `wt*`, `upstream_jackdaw`, `tmpdata` | about 44 | port-era scratch; `wt_launch/runs` holds ft01 and shop02 models |
| Root bundles, venvs, `main`, shop21 (excluding the active `run_b`) | about 2.5 | |

## 5. Required vs unnecessary

| Keep (one canonical copy, plus an off-machine copy) | Unnecessary once preserved |
|---|---|
| Code, notes, frozen plans, campaign log, data CSVs: `main` + GitHub | Repo copies in scratch and production folders |
| Every `final.zip` used by a result, its manifest and sha256 (Mac 1.28 GB including copies, Linux 0.43 GB) | Exact-duplicate finals (at least 0.3 GB on the Mac) |
| Checkpoints named by a result, test, warm start or crash note (e.g. `reevaluate.py:46` 2M, `:61` 3.35M; `tests/test_ft01_tooling.py`, `tests/test_rs_first_campaign.py`) and the latest two of a running job | All other intermediate checkpoints of closed runs |
| One complete raw record per closed panel (`results.json`, compressed), with its original sha256 | The JSONL resume files of closed, validated panels |
| Labels, banks, `native_obs/data` (about 0.3 GB together), pinned wheels and the shop10 module hash `a6471310…` | `target/` build folders, uv cache surplus |
| Unique source edits in dirty scratch copies (B's list: `shop08_work/{am1,a5,lanes,dev,check,mig}`, `shop12_work/check_build`, `shop18_work/build`, `shop17_work/dev`, etc.) | The rest of those copies |
| `native_obs/jd_cb107f4.bundle` (jackdaw history not on GitHub) | The other 98 bundles |
| Smoke references still cited: `shop17_work/smoke17`, `shop16_work/smoke_out` | Other smoke and dev outputs |

## 6. Proposed actions (for approval; nothing done now)

All Mac actions wait until shop21 Stage B is closed and written up; `shop21_work` is excluded throughout. Each
action is its own approval, with a written list of paths and hashes before anything is removed.

| # | Action | Real GB freed | Risk | Preserve first |
|---|---|---:|---|---|
| 1 | **Copy irreplaceable items off-machine** (external SSD): all finals + manifests + sha256 from Mac and Linux, cited milestones, labels, banks, pinned wheels/modules, `jd_cb107f4.bundle` | 0 (uses 3–5 GB on the drive) | none | read-back hash check on the drive |
| 2 | Retire closed shop10–20 scratch copies (B action 1) | about 79 | losing unreconciled code | save the dirty-copy diffs and untracked scripts as patches in `notes/`; keep cited smoke refs |
| 3 | Retire the 3 repo copies inside kept folders (`shop20_work/facts/{run,build}`, `shop19_work/money/build` + its 5 bundles) | about 10 | `facts/build` has dirty source; `facts/run` contents not inspected beyond a listing | save the `facts/build` diff; copy `facts/games` and any non-repo outputs into the archive |
| 4 | Retire port-era scratch (`shop04`–`08_work`, `native_obs` except data, `wt_sapi` except reference sources, `attic`, `tmpdata`, small `wt*`) | about 35–40 | losing parity evidence | `native_obs/data` and reference engine sources into the archive; `attic` (not inspected) compared with `wt_launch` first |
| 5 | Shrink the 12 production copies to their evidence: drop the repeated `data/` (25.7 GB, full-hash check first), compress raw `results.json` (8.45 GB measured, about 8 GB saved at the sampled ratio), retire JSONL of validated panels (5.7 GB), keep milestone checkpoints only (of 6.24 GB; C measured 3.2 GB saved for shop18/19 alone) | about 40–45 | a sampled match that is not a full match; compression changes file hashes | full sha256 of every file retired; record old and new hashes in a manifest |
| 6 | Remove the 35 root bundles | 1.9 | none known (heads on GitHub) | keep `jd_cb107f4.bundle` |
| 6b | Collapse what is left of the production copies, `wt_launch` and `shop10_work/module` into `~/jru/archive/<exp>/` (finals, milestones, compressed raw, labels, pinned wheel, manifest) and retire the repo shells | about 13–15 | the copy instructions point at the old folders | first update `handoff.md:38-40` and the pipelines (`notes/decisions/rust_port/shop{19,21}/results/pipeline.sh`) that copy shop13c finals from `shop18_work/run` / `shop20_work/run` |
| 7 | Linux: thin checkpoints (at most 11.8), retire 11 old agent worktrees + 4 T3 worktrees (3.2), Rust `target/` (5.1), two bundles (0.4) | up to about 20 | run09/run09m/run10 models live only there | action 1 done; resolver/test/warm-start paths added to the keep list; the 3 review commits and the broken `agent-a9b3…` folder preserved |
| 8 | Mac `~/personal_projects/balatro_rl` (old checkout, 6.3 GB) | about 6 | it is today the **only second copy** of run01–run08 models (two finals hash-matched with Linux) | action 1 holds those models |
| 9 | uv cache trim (supported `uv cache` command) | about 1.5 | slower installs | pinned wheels saved |

De-duplicated Mac total for actions 2–6b: **about 180 GB**, leaving roughly 10–15 GB of private space (archive,
venvs, leftovers) plus `main` and shop21. Without action 6b the Mac stops near 40 GB, above the goal.
Order: 1, then 6 and 2 (safest, biggest), then 5, 3, 4, 6b; 7–9 independently.

## 7. How to run experiments from now on

1. **Job copies: `cp -c` of `main` only, never `git clone` of a bundle.** Already the rule
   (`notes/decisions/handoff.md:33-34`); add "one build copy and one run copy per experiment, retired at close-out".
2. **Checkpoint retention in training** (`scripts/train_ppo_baseline.py:268-302` milestone callback, save at `:297`,
   `:801` fallback):
   add an opt-in `--keep-ckpt` that keeps the latest two complete saves plus the milestones the plan names, and
   removes an older save only after the newer one and its sidecar are written. Crash recovery is unchanged (still
   every 50k). Default off, so frozen experiments behave as before.
3. **Compressed panel output** (`scripts/rust_shop_panel.py`): write `results.json.gz` at `:624-626`
   (deterministic gzip, `mtime=0`); add a `--finalize` step that checks every expected game is in the result, then
   compresses the `ckpt/*.jsonl` (keep it while a panel runs; it is the resume record). Write `blinds.csv` as
   `blinds.csv.gz` in `_write_csv` (`:431`) for the stream list at `:474`. Readers to update: `shop07_check.py`,
   `shop16_check.py`, `shop20_facts.py` (`shop20_board_facts.py` already reads gzip). This is the main brake on
   `data/` growth.
4. **A storage step in the protocol.** Pre-registration (`notes/campaign_protocol.md:17`): estimate disk use
   (copies × checkpoints, games × recorder output). Close-out (`:63`): write a retention manifest (finals, milestones,
   raw record, hashes, archive location), copy it to the archive drive, retire the build/run copies, and run a
   read-only size report. A new read-only script (`scripts/disk_report.py`) prints `du` **and** APFS private bytes,
   because with clones `du` overstates the real cost.

Lower priority: `scripts/sync_machines.sh:33` syncs all of `runs/` and `logs/`; switch to a manifest of required
files when the Linux box returns (no `--delete`). `.gitignore` lacks generic `venv/`, `.venv/`, `*.bundle`.
"No bundles" stays.

## 8. Target layout and whether everything fits

| Location | Holds | Budget |
|---|---|---:|
| `~/jru/main` | code, notes, CSV data (gzipped blinds), pages | 4 GB now, about 2 after gzip |
| `~/jru/venvs` + pinned wheels | the four reference environments | 3 GB (`du`; about 0.3 private) |
| `~/jru/active/<exp>/{build,run}` | the one running experiment, `cp -c` clones | 10 GB (mostly shared) |
| `~/jru/archive/` | per closed experiment: finals, milestones, compressed raw results, labels, manifest | about 5–8 GB for shop02–shop21 plus legacy run01–run10, ft01 |
| Build caches | one live `target/`, uv cache | 2–3 GB |
| **Total** | | **about 20–25 GB** |

**Can the whole history fit?** All the evidence that results depend on, yes: one copy, compressed, milestones only,
comes to about 5–8 GB. Keeping **every** checkpoint of every run (about 8 GB of model files on the Mac, 13.6 GB on
Linux) and every raw file uncompressed (about 11 GB of `results.json`) would take roughly 35–45 GB and does not fit.
That full version belongs on the external drive. Either way the drive is needed: one copy on one laptop disk is not
a backup.

*Estimates rest on two gzip samples, B's sampled data match and A's retention ceiling; each action re-measures its
own paths before anything is removed.*

## Owner decision (17 Nov 2026, about 02:45 SGT)

Approved all eight clean-up steps and the four process changes, to run after shop21 Stage B closes. No fixed size
target on the Mac: the concern is repeated data and bundle transfers. Proposed by the owner: retire `~/jru` as the
working home and move back to `~/personal_projects/balatro_rl` on the Mac (same path as Linux); code, notes and CSVs
through GitHub; files git cannot carry (models, raw results) through ssh. Open: where the second copy lives (no
external drive connected), and whether job copies live inside the project.

### Owner answers (17 Nov 2026, about 02:48 SGT)
- Second copy of the models: on the Linux box over ssh (Mac-only models to Linux; run09, run09m, run10 to the Mac). External drive later.
- Job copies: git-ignored `jobs/<experiment>/` inside `~/personal_projects/balatro_rl`, clone copies, removed at close-out.
- The disk-review thread does the move, after the shop21 thread finishes its Stage B write-up.
- Move plan approved: switch the old checkout to `jackdaw-rust-upgrade`; fresh pinned Python setup inside the project; slim archive into `archive/`; update `handoff.md`, the protocol and shop21's `pipeline.sh`; then retire `~/jru` through steps 2–8 one at a time, each file's fingerprint checked against its kept copy first.
