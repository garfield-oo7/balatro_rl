# Linux disk review, 17 November 2026

The Linux working checkout is already within the owner's 20–30 GB limit. It uses **19.03 GB**, or **24.67 GB including this repo's T3 worktrees**. Most avoidable space is old training checkpoints: **13.55 GB**, compared with **0.43 GB for all final models**. An illustrative retention rule identifies **11.83 GB of checkpoint candidates** while keeping periodic snapshots, the latest two checkpoints per run and the known legacy evaluation milestones. This is a candidate estimate, not a deletion manifest. [M1, M3, M7]

No cleanup was performed. All Linux access was read-only over `ssh devbox`, host `lostcase`. No training, games, panels, builds, tests, process changes, Git network operations or GitHub writes occurred. The only file written by this review is this report on the Mac. Nothing accessed the Mac production job.

## Measurement limits

Measurements were taken at about 01:15–01:19 SGT on 17 November. Sizes below use decimal GB, one billion bytes, and MB, one million bytes. `du -B1` measures allocated filesystem blocks. Python censuses use `st_blocks * 512` for the same purpose. File lengths and sampled compression inputs are labelled separately. The initial `df -h` figure of 207G uses binary units, GiB. [M1–M4]

**The filesystem changed during this audit.** At 01:15, `df -h /` reported 207 GiB used. At 01:19:19, `df -B1 /` reported 161,569,738,752 bytes used, about 150.47 GiB, on a 501,809,635,328-byte filesystem. Home fell from 188.16 GB to 127.79 GB between scans, and `personal_projects` from 106.58 GB to 46.21 GB. Several BalatroLLM `runs/` folders shrank during that interval. External activity is an inference; I did not identify its actor or mechanism. Do not treat this change as savings achieved by this review, or add all snapshots together. The Balatro RL checkout and its T3 worktrees were effectively stable across the final check. [M1, M2, M11]

Unprivileged scans of `/` suppress permission errors and are lower bounds. Separate `du` invocations can count the same hard-linked storage in both a package cache and a virtual environment. Symlinks do not duplicate their targets. Those qualifications matter when estimating actual space recovered. [M2, M9]

I applied `benchmark-checklist` and the `principles` skill's **Explain the Number** leaf by checking block allocation, symlinks, changing snapshots and the difference between measured sizes and estimated savings. I applied `technical-writing` and `unslop` to the report. The skills were read from the Linux repo's `.claude/skills/` because those project skills were absent from the Mac checkout.

## Where the project space goes

These rows are sorted largest first. Child rows overlap their parent and must not be added again.

| Location on Linux | GB | What it contains | Source |
|---|---:|---|---|
| `~/personal_projects/balatro_rl` | 19.03 | Main checkout, including the rows below | M1, M11 |
| Main checkout `runs/` | 14.80 | Models, checkpoints and cached panels | M1, M3 |
| `~/.t3/worktrees/balatro_rl/` | 5.64 | Seven extra working trees, outside the main checkout | M1 |
| T3 `jackdaw-rust-upgrade/data/` | 3.77 | Recorded experiment evidence, mostly CSVs | M5, M7 |
| Main checkout `.claude/` | 2.35 | Almost entirely twelve agent worktree folders | M1, M5 |
| Main checkout `.balatro/` | 1.03 | Python environment | M1 |
| Main checkout `.git/` | 0.65 | Shared repository history and worktree metadata | M1 |
| Main checkout `data/` | 0.106 | Earlier results, training curves and recorded games | M1 |
| Main checkout `logs/` | 0.056 | Training and diagnosis logs | M1 |

The main checkout plus T3 worktrees total 24.67 GB by addition of M11's two disjoint directory totals. External caches, upstream jackdaw checkouts and the other Balatro projects are outside that figure. A folder limit alone therefore does not describe the project's wider disk footprint.

### Training runs and checkpoints

A checkpoint is a saved intermediate model used to recover after a crash or inspect an earlier point in training. Most long legacy runs retained roughly a hundred complete model files. They are snapshots of different weights, not interchangeable duplicates. The save code uses `CheckpointCallback(save_freq=max(50_000 // args.n_envs, 1), ...)` and does not retire older files. Newer continuation code also saves checkpoint sidecars. [M10]

| Main `runs/` file class | GB | Files | Treatment |
|---|---:|---:|---|
| `ppo_<steps>_steps.zip` checkpoints | 13.555 | 3,557 | Main retention opportunity; protect referenced milestones first |
| `final.zip` | 0.432 | 108 | Keep published models, ancestors and useful test models |
| Other files | 0.432 | 15,148 | Includes JSONL panel checkpoints, teacher records and provenance files; not all expendable |
| Panel `results.json` | 0.296 | 38 | Overlaps the game records in panel JSONL files |
| TensorBoard event files | 0.069 | 75 | Keep; small and useful for diagnosing training |
| Other model ZIP files | 0.0094 | 6 | Preserve until their historical roles are mapped |
| Other CSV | 0.000037 | 1 | Negligible |

Source: M3, mutually exclusive regular-file categories. Directory blocks explain the small difference from `du`'s `runs/` total. There are no `best_model.zip` files in this census. There are no files named `blinds.csv` in this main `runs/` tree; the much larger blind recorders live in the Rust branch's `data/`, described below.

Keeping all 108 finals for now costs only 0.432 GB. That is a simpler first policy than trying to save a few more MB by separating useful historical finals from small smoke models. [M3]

The biggest experiment groups are below. M7 groups sibling names at `_s<copy>`; a group can include stopped or diagnostic copies. These are regular-file block totals, so they differ slightly from directory-inclusive `du`. Panel folders without `_s<copy>` are separate.

| Experiment group | GB | Main contributors |
|---|---:|---|
| `run10` | 3.652 | Five completed copies at about 0.694 GB each, stopped copy 2 and per-copy panels |
| `run09m` | 2.073 | Five copies at about 0.409 GB each, plus interrupted-copy evidence |
| `run09` | 1.797 | `run09_s1` alone 1.688 GB, stopped copy and panel |
| `run08` | 1.223 | Three copies, about 0.408 GB each |
| `run07` | 1.223 | Three copies, about 0.408 GB each |
| `run06` | 0.732 | Three copies, about 0.244 GB each |
| `run03` | 0.622 | Original run plus three named copies |
| `run05` | 0.490 | Three copies |
| `run05r` | 0.490 | Three corrected copies |
| `run04` | 0.466 | Three copies |
| `ft01` | 0.447 | Three trained copies and smaller associated artifacts |
| `shop02` | 0.336 | Three trained copies and associated artifacts |
| `run02` | 0.129 | Original run plus three named copies |
| `run09_diag_ep4` | 0.100 | Diagnostic training |
| `run09_diag_lr1e-4` | 0.100 | Diagnostic training |
| `run08_shopC_panel` | 0.061 | Merged results plus per-job JSONL |
| `shop_stage2_panel` | 0.053 | Merged results plus per-job JSONL |
| `shop01_labels_r0` | 0.048 | Teacher data |
| `run09m_shopC_panel` | 0.047 | Merged results plus per-job JSONL |
| `run09m_2M_shopC_panel` | 0.046 | Earlier-checkpoint panel |
| `run10_2M_shopC_panel` | 0.044 | Earlier-checkpoint panel |

Sources: M1 for individual run sizes, M7 for group totals. Other small finals include `gapw01`, `slot01`, `slot01both`, `teacher01bc`, `teacher01bca` and shop01 variants. They appear in recorded result identifiers, so deleting their models merely because their training folders are small or old would lose reproducibility. [M6, M7]

### Which models and records matter

I read identifiers from the main and Rust branch CSVs, including `runs.csv`, `per_seed.csv`, `eval_summary.csv` and `eval_histogram.csv`, and searched README, notes, tests and model-resolution code. This establishes the following protected groups. It does not establish a complete machine-actionable dependency list. [M6, M7, M10]

| Evidence or dependency | What to retain |
|---|---|
| Legacy result families | Finals for `run01`–`run10`, `run05r`, `run09m`, `ft01`, `gapw01`, `slot01`, `slot01both`, `teacher01bc`, `teacher01bca`, shop01 and shop02 variants, whenever referenced |
| Explicit early evaluation points | `run03`, `run05r`, `run06`, `run07`, `run09`, `run09m`, `run10` at 2M; `run08` at 2M and 3.35M; `ft01` at 500k and 1M; each evaluated training copy |
| Historical naming exceptions | `run04@5M`; `run05@real`, `@2M-real`, `@5M`; preserve their actual resolver-selected files rather than guessing from labels |
| Stopped runs and bug evidence | Stopped models, crash/dead-end records, commands, manifests and diagnostic checkpoints cited by the notes |
| Test dependencies | For example `run07_s1/final.zip` and `ft01_s1/ckpt/ppo_1000000_steps.zip`; the sync script also names run06/run08 models |
| Later Rust results | shop02x, shop03, shop04c/s, shop08c/r, shop10v, shop12c/t, shop13c/l, shop18c/d/t and shop19 continuation families are present in the Rust branch's result identifiers |
| Later early checkpoints | shop02x, shop03 and shop04c/s have result rows at 250k, 500k and 750k. Blanket removal of all sub-million-step checkpoints is unsafe |
| Current frozen reference | The three shop13c finals, with SHA-256 prefixes `164f0d2c`, `e0a25f7e`, `68de30e4`, plus their manifests and the exact engine/native build |

**The three shop13c finals are absent from both the Linux main `runs/` and the Linux Rust worktree's `runs/`.** The latter has only shop02 finals in the inspected final-model inventory. Later result CSVs on Linux therefore do not constitute a backup of those trained models. The current Mac handoff explicitly locates shop13c copies in the read-only shop18/shop20 job copies and requires copy-and-hash verification. I did not inspect or alter those Mac copies. Preserve them; do not claim all later published models are backed up just because Git contains their results. [M6, M8, M10]

The 11.83 GB retention estimate keeps every tenth checkpoint in each directory's sorted step sequence, the latest two, exact multiples of 500k, and the 3.35M milestone. Keeping every tenth sequence position also accommodates resumed runs whose filenames have a step offset. This leaves 434 checkpoint files using 1.721 GB. It leaves finals, nonstandard ZIPs and sidecars untouched. Before applying it, add every file selected by result resolvers, warm-start manifests, frozen plans and crash notes to the protected set. Further protections can only reduce the saving. Exact discarded intermediate weights cannot be reconstructed from a final model. Retraining is new compute and is not a guarantee of the same artifact. [M7]

## Worktrees, one by one

A worktree is another checkout sharing the same Git history. It repeats tracked files on disk while allowing a separate branch. These do **not** each have another full 0.65 GB `.git` directory. Removing a worktree would recover its working files, not the common Git objects. [M1, M4]

`GIT_OPTIONAL_LOCKS=0` was set for Git inspection. “No exclusive commits” below means `git log HEAD --not --remotes` returned nothing against **already cached** remote refs. No fetch was performed. This is evidence of local reachability, not a fresh check of GitHub or an independent backup test. “Clean” refers to tracked changes and untracked non-ignored files; ignored experiment artifacts require their own check. [M4]

The main Linux checkout is on `main` at `69f01cce6`, dated Nov 16. It is clean, has no configured upstream and has no commits exclusive of cached remote refs. [M4]

### T3 worktrees

All paths below are under `~/.t3/worktrees/balatro_rl/`, sorted by size. Sizes come from M1 and status/commit evidence from M4.

| Folder / branch | GB | HEAD, commit date | Unsaved or locally exclusive work | Assessment |
|---|---:|---|---|---|
| `jackdaw-rust-upgrade` | 4.481 | `ebaed8697`, Nov 16 | Ahead 2 of cached `origin/jackdaw-rust-upgrade`: `ebaed8697` and `4b2ee5219`; untracked `notes/decisions/rust_port/shop10/build/regression_run.sh` | Keep. Reconcile with the owning Mac thread; no automatic cleanup or push |
| `jackdaw-42404f6` | 0.286 | `b50ed1347`, Nov 1 | Clean; no exclusive commits | Legacy, probably retired. Preserve useful ignored upgrade panels and smoke evidence before retiring |
| `native-wire` | 0.215 | `de2405d32`, Nov 10 | Clean; no exclusive commits | Probably retired after native-port integration; preserve branch/history |
| `rust-native-obs` | 0.208 | `b832f488c`, Nov 10 | Clean; one exclusive commit, the final build review | Preserve that review commit before retirement |
| `jackdaw-score-api` | 0.206 | `c32ce6696`, Nov 10 | Clean; no exclusive commits | Probably retired; retain frozen source/wheel provenance |
| `pre-rust-port`, detached | 0.124 | `38087c555`, Nov 9 | Clean; no exclusive commits | Probably retired frozen reference; record commit before retirement |
| `analysis-strategy-review-2026-11-09`, branch `analysis/strategy-review-2026-11-09` | 0.123 | `8c3e3cd94`, Nov 9 | Clean; three exclusive commits: `8c3e3cd94`, `6564f2399`, `39a975b06` | Preserve the strategy review and its branch before retirement |

“Probably retired” is an inference from the old commit, completed work described in its log and the current handoff assigning shop21 to the Mac. It is not proof that an open thread no longer needs the checkout. No processes or thread state were changed to test that inference.

The Rust worktree's 4.481 GB includes 3.769 GB of data, 0.569 GB under `native/`, and 0.521 GB specifically in `native/target/`. Keep the evidence; the build outputs are separately rebuildable. [M1, M5, M8]

### Claude agent worktrees

These folders are under `~/personal_projects/balatro_rl/.claude/worktrees/`. Each valid one has branch `worktree-<folder-name>`. The eleven valid worktrees are clean, have no configured upstream and have no commits exclusive of cached remote refs. They date from the completed native-port pieces, so they are retirement candidates, subject to preserving ignored evidence. “Already merged into main” would be too strong: several commits are outside `main` but reachable from another cached remote branch. [M4, M5]

| Folder | GB | HEAD, Nov 10 unless stated | Role from commit log |
|---|---:|---|---|
| `agent-a17bf5dd548058501` | 0.238 | `5edcb5d6e` | Shop actions, piece S |
| `agent-a5574d87233ab9715` | 0.236 | `e1523523d` | Piece D |
| `agent-a5f7daf56d5838aa2` | 0.211 | `00bb6e4ee` | Whole-stack injected checks, W3 |
| `agent-a32ac14f19f3873c7` | 0.210 | `9f986f980` | Python integer score compatibility, W2 |
| `agent-a87e5c9297181da6a` | 0.210 | `ad0daf735` | Oracle comparisons, W1 |
| `agent-a2188c8ae528c192b` | 0.208 | `6b64ad603` | Native vector environment, piece F |
| `agent-a6f4b49e5c2186774` | 0.206 | `0905e005a` | Scoring, piece C |
| `agent-a067f200fdc390b0b` | 0.205 | `5413b83f4` | Action table and mask, piece E |
| `agent-a40a446951a1664a5` | 0.204 | `9c465924a` | Observation and reward, piece O |
| `agent-abf06253b7387d450` | 0.204 | `15654dc42` | Hand summary, piece B |
| `agent-a6af3449b55e4fffc` | 0.204 | `68dc381a3` | PyO3 base, piece A |
| `agent-a9b3aca9a585fceaa` | 0.0104 | Unknown | Broken imported Git link, not registered as a Linux worktree |

Sources: M4, M5. The broken folder's `.git` points to `/Users/garfield007/personal_projects/balatro_rl/.git/worktrees/agent-a9b3aca9a585fceaa`, a Mac path. Git status/log cannot inspect it on Linux. Its branch, commit and unsaved work are therefore **unknown**. Do not classify it as disposable from its small size. Preserve or compare its files before any later decision.

The eleven valid agent worktrees total about 2.336 GB. Together with the four T3 candidates that have no exclusive commits, their gross footprint is about **3.17 GB**. Actual recovery is smaller if unique ignored diagnostics are archived locally. Keep the Rust owner worktree and the two worktrees with exclusive review commits until their work is reconciled. [M1, M4, M5]

## What is repeated, and why

1. **Checkpoint history repeats complete network and optimizer snapshots.** It exists for crash recovery and earlier-model comparisons. The files represent different training states. Retaining all of them after close-out buys little when only a few milestones are cited. [M3, M10]
2. **Worktrees repeat historical data and source.** Small full-file SHA-256 checks confirmed identical copies of `data/hand_play_diagnostic_run04_s3_5M.csv` and `data/jackdaw_42404f6/per_seed.csv` across main, the Rust worktree and a Claude worktree. They have different directory locations and regular files with link count one. These are real repeated files. The check does not prove every other file is identical. [M7, M9]
3. **Some model paths are symlinks.** The legacy T3 worktree's `runs/run02/final.zip`, for example, resolves to main's model with the same filesystem device and inode. Its full hash matches because it is the same underlying file. Removing this path would not recover another model-sized allocation. Conversely, `run02` and `run02_s1`, `run03` and `run03_s1`, and the sampled shop C/C3 finals had different hashes. Similar names and sizes are not duplicate proof. [M6, M9]
4. **Panels store per-job JSONL and merged `results.json`.** In `run08_shopC_panel`, eighteen JSONL files cover three copies, three training points and two arms; its merged JSON is 30.23 MB of file content. The scripts append completed games for recovery, then merge those same game records into `results.json`; CSV exports hold further views of that evidence. Keep one complete canonical record and the exported results. Retiring a redundant representation needs a schema/identity check first. Never drop resume files from an unfinished panel. [M6, M10]
5. **Score-API comparisons repeat large traces across engine builds.** Five `c_dm_D.tap.jsonl` files are each 235,480,915 bytes and have identical size-plus-first/last-MiB fingerprints. They are distinct regular files. This is **sample-based evidence of likely duplication**, not a full-content proof. They exist to compare official, patched and local-control engines. Preserve the comparisons and provenance before deduplication. [M7, M9]
6. **Rust builds repeat `target/` directories.** Each checkout builds its own intermediate compiler outputs. Package caches and multiple historical Python environments add another layer, sometimes with shared hard links. They are not all unique disk allocations. [M5, M8]

## Other Balatro storage outside this checkout

These figures are directory footprints, not an additive estimate of uniquely recoverable space. The two bundle figures are file lengths. Sources are in the last column.

| Location | GB | Meaning and retention risk | Source |
|---|---:|---|---|
| `~/.cache/uv` | 6.84 | Shared package cache; can be downloaded again, but hard-linked installed packages can limit recovered space | M2, M5 |
| `~/personal_projects/jackdaw-wt` | About 4.85 | Upstream engine worktrees, not full copies of this RL project; mostly build outputs | M8 |
| `~/.cache/jru_score_api` | 4.59–4.62 across scans | Historical comparison checkouts and 2.535 GB of raw run evidence; not a generic disposable cache | M5, M8 |
| `~/balatro-bench` | 4.56 | Separate LLM benchmark project: output 3.20 GB, prefixes 1.35 GB | M5, M8 |
| `~/.cache/jdvenvs` | About 1.53–1.56 across scans | Version-specific environments, including a roughly 1.02 GB shop05 scratch environment | M5, M8 |
| `~/.cache/puccinialin` | 1.33 | Build tooling, mostly its own Rust installation | M2 |
| `~/.rustup` | 0.631 | Rust toolchain, needed for rebuilding | M8 |
| Two `~/shop20_facts_*.bundle` files | 0.444 total | Transport copies of Git history, described below | M2, M9 |
| `~/.cache/jdrust` | 0.339 | Historical engine source and wheels; retain pinned, otherwise unavailable build artifacts | M8 |
| `~/.cache/pip` | 0.331 | Shared package download/build cache | M5 |
| `~/.cargo` | 0.067 | Rust tools and registry/cache | M8 |
| Two `~/shop20_facts_code*.tgz` files | 0.000102 total | Small code transfer archives; negligible savings | M2 |

The measured Rust `target/` directories total **5.122 GB**: upstream `ecto-debuff-slot` 1.506 GB, `fix-49-bell-consumable` 1.495 GB, `score-api-dev` 1.374 GB, `score-api-023` 0.224 GB, the RL Rust worktree's native target 0.521 GB, and a tiny Claude target. These can be rebuilt from preserved sources and locks. Removing them can break an editable install or a module loaded from a target path until it is rebuilt. Preserve the exact campaign wheel/shared library, source commit and build provenance first. No rebuild was attempted. [M8]

The bundle heads are `e8533f3114f6149bdf6f8b16c5dc04592e5ad7cf` and `cf993c33dfe32a60c44f79b91f80cf12b94f0dc8`. Both were already reachable from cached remote refs in the Linux repo. That makes the bundles plausible redundant transport files. It does not verify a second machine or a fresh remote backup. The current handoff says to use GitHub rather than new bundles. The Mac's separate instruction to keep `~/jru` scratch and bundles still stands; this report proposes no Mac cleanup. [M9, M10]

There are many `~/personal_projects/balatrollm-*` folders. Their README identifies BalatroLLM as a separate LLM-driven bot, not this MaskablePPO repository. Initial large examples were `balatrollm-pass8/runs` at 11.80 GB, `pass5/runs` at 7.25 GB, `pass6/runs` at 6.85 GB and `pass4-fixes/runs` at 6.55 GB. By the later scan their whole parent folders were approximately 1.64, 0.85, 1.10 and 0.99 GB respectively. Those are incompatible time snapshots, not a current cleanup opportunity of the original size. Do not fold those folders into the RL model-retention policy. Their current work and output retention need their own audit. [M2, M8]

### The large recorded CSVs

The Rust worktree's `data/` has **3.703 GB in 2,612 CSV files** and **0.063 GB in 45 gzip files**. Of its 3.769 GB total, 3.021 GB is under `data/jackdaw_0.2.3/shop_baseline/`. Later fresh-deal directories add more recorded blind evidence. This is experiment evidence behind the write-ups, not an expendable training cache. [M5, M7]

Compression is promising without throwing evidence away. Seven large `blinds.csv` samples, each the first 2,097,152 bytes, compressed in memory with gzip level 1 to 66,591–68,955 bytes. The training-curves sample compressed to 406,380 bytes. Several score-API JSONL samples compressed to roughly 5–6% of their source length. These are **sample measurements**, not full-file savings. An inferred saving of roughly 3.0–3.5 GB for the CSV set and 2.3–2.4 GB for score-API raw JSONL is plausible, but not yet measured across the full data. [M7]

Existing readers and identity/hash records must support the archived representation before replacing files. A normal future commit containing compressed CSVs would reduce the checkout, while old uncompressed blobs remain in Git history. It would not shrink the shared `.git` automatically. No history rewrite, compression or reader edit was performed or recommended as an automatic step.

## What else uses the disk

These are context, not cleanup recommendations. Later home-scan figures are about 19.14 GB for `.t3`, including 11.38 GB in `userdata`; 11.05 GB for `learning`; 7.79 GB for `.local`; 7.36 GB for `.codex`, including 4.18 GB of sessions; 5.29 GB for `.claude`, almost all `projects`; 3.03 GB for `mac-chat-import`; and 1.69 GB for `mla-drafts`. T3 also contains the already-counted project worktrees, so its full size is not all unrelated overhead. [M8]

The root filesystem has a **17.18 GB file-length `/swapfile`**. Accessible `/var` uses about 8.42 GB, including 4.46 GB of logs, and `/usr` about 7.53 GB. These system items and conversation/application stores explain part of the total beyond the RL checkout. I did not inspect private conversation contents or propose deleting system storage. [M2, M8, M11]

## A lean policy for future runs

These are proposals for the owning thread, not changes made during this review. Changes to recovery rules or frozen experiment artifacts need the usual experiment approval/amendment.

- Keep a **rolling recovery window at the existing 50k cadence**, retaining the latest two completed checkpoints. Preserve checkpoints selected by a frozen plan, a result row, a warm start, a stop or a crash investigation. Check that ZIP and required sidecars are complete before retiring a predecessor. This keeps the current recovery granularity without an unlimited archive. Simply changing the cadence to 500k would increase lost work after a crash and change the protocol.
- At close-out, retain the final model for every evaluated training copy, its manifest, the exact engine/native build identity and every published milestone. Keep one pre-specified “best” checkpoint only if the recipe has a valid selection rule. Do not pick the best on the fixed reporting panel after seeing results. “Final plus best” alone is insufficient for this repo's existing milestone comparisons.
- Put authoritative models and raw evidence in one archive outside disposable job checkouts, with a manifest mapping result identifiers to paths and SHA-256 values. A local archive move saves working-folder space, not total disk. Use a second verified copy for irreplaceable models; Git currently does not carry them.
- Give each completed panel one complete canonical raw record. Keep appendable JSONL for resume while it runs; after validation, archive it compressed and make merged/CSV products reproducible from that record. Preserve identity, schema version and per-game provenance. Existing final CSVs cannot recreate all deleted event detail.
- Compress closed text logs and blind records; retain failures, stop evidence and commands. Keep TensorBoard event files because their measured footprint is small. Do not compress or rewrite a file a job may still append to.
- Use one shared active Python environment for the current pinned stack rather than copying a venv into each worktree. Keep historical environments only when needed, with recreatable dependency and wheel records. Different jackdaw/native versions may need separate environments; blindly replacing all versions with the newest one would break historical reproduction. Never share a venv across Mac/Linux architectures or mutate an environment used by a running job.
- Retire worktrees at campaign close-out, after checking unsaved files, local-only commits and ignored artifacts. Record each frozen commit in the archive manifest. A clean `git status` alone is insufficient because `runs/` and logs are ignored. Retire build targets separately from source and pinned wheels.
- Make `scripts/sync_machines.sh` copy the protected artifact manifest rather than all historical checkpoints. Its current `--archive --update` sync never deletes destination files, so removing a file at the source does not reclaim a stale destination copy. Do not introduce broad `--delete`; produce a reviewed candidate list instead. The script currently excludes `.balatro/` and `__pycache__`, and syncs only `.claude/skills`, so it does not itself explain the imported broken worktree. [M10]
- Track checkout, shared artifact archive, job scratch and build-cache budgets separately. Trigger a close-out inventory before another campaign starts. The owner can keep the main working area below 20 GB without deleting published finals, raw evidence or Git history; checkpoint retention is the first substantial intervention. The measured 11.83 GB candidate reduction alone would put the current main-plus-T3 footprint near 12.84 GB, before extra protections or new output. [M7, M11]

## Command evidence

All shell commands below were reads. SSH used `-o StrictHostKeyChecking=yes -o UpdateHostKeys=no -o ControlMaster=no` to avoid host-key updates. Filesystem scans used `nice -n 19` and, on Linux, `ionice -c3`; later scans and Python/Git orchestration were pinned to CPUs 0 and 1 with `taskset -c 0,1`. Initial `du` and `sort` operations were single-process scans without CPU pinning. Remote audit Python used `python3 -B -` and standard-library reads only. No audit scripts were saved on Linux.

**M1, main and worktree sizes.** Executed through SSH:

```sh
nice -n 19 ionice -c3 du -x -B1 --max-depth=2 \
  ~/personal_projects/balatro_rl ~/.t3/worktrees/balatro_rl 2>/dev/null | sort -nr | head -100
nice -n 19 ionice -c3 taskset -c 0,1 du -x -B1 --max-depth=1 \
  ~/personal_projects/balatro_rl/runs | sort -nr
```

**M2, first broad inventory.** The initial home and root scans were run separately, followed by the targeted depth-2 inventory:

```sh
hostname; date -Is; df -h; nproc
nice -n 19 ionice -c3 du -x -B1 --max-depth=1 ~ 2>/dev/null | sort -nr | head -35
nice -n 19 ionice -c3 taskset -c 0,1 du -x -B1 --max-depth=1 / 2>/dev/null | sort -nr
nice -n 19 ionice -c3 taskset -c 0,1 du -x -B1 --max-depth=2 \
  ~/.cache ~/.cargo ~/.rustup ~/personal_projects ~/.claude/worktrees \
  ~/.t3/worktrees ~/personal_projects/balatro_rl/.claude/worktrees \
  2>/dev/null | sort -nr | head -90
nice -n 19 ionice -c3 taskset -c 0,1 find ~ -maxdepth 1 -type f \
  -printf '%s %p\n' | sort -nr | head -45
```

**M3, main run-file census.** `ssh ... 'nice -n 19 ionice -c3 taskset -c 0,1 python3 -B -'` received an in-memory Python script. It walked `~/personal_projects/balatro_rl/runs` with `os.walk`, skipped symlink files and summed `stat().st_blocks * 512`, `stat().st_size` and count. Classification order was checkpoint path or `_\d+_steps.zip`, `final.zip`, `best_model.zip`, `events.out.tfevents*`, `results.json`, `blinds.csv`, game JSON, other ZIP, other CSV, then other. It also printed per-run category totals and example panel layouts. Its checkpoint total was 13,554,888,704 allocated bytes, finals 432,132,096 and events 68,550,656.

**M4, worktree Git audit.** In a low-priority, CPU-pinned Python loop over main, `.claude/worktrees/*` and `.t3/worktrees/balatro_rl/*`, executed the following read-only Git commands per valid `.git` path with `GIT_OPTIONAL_LOCKS=0`:

```sh
git -C "$tree" log -1 --format='%h %cs %s'
git -C "$tree" status --porcelain=v1 --branch --untracked-files=all
git -C "$tree" log -1 --format=%h '@{upstream}'
git -C "$tree" log --oneline HEAD --not --remotes -12
git -C "$tree" log --oneline main..HEAD -3
```

The main worktree list came from `git -C ~/personal_projects/balatro_rl worktree list --porcelain`. The full exclusive-commit lists for the two review branches were also read without the `-12` bound. No fetch or ref update occurred.

**M5, individual Claude trees and external caches.**

```sh
nice -n 19 ionice -c3 taskset -c 0,1 du -x -B1 --max-depth=1 \
  ~/personal_projects/balatro_rl/.claude/worktrees | sort -nr
nice -n 19 ionice -c3 taskset -c 0,1 du -x -B1 --max-depth=1 \
  ~/.cache ~/.t3 ~/balatro-bench ~/personal_projects/balatrollm \
  ~/personal_projects/jackdaw-wt 2>/dev/null | sort -nr | head -50
nice -n 19 ionice -c3 taskset -c 0,1 du -x -B1 --max-depth=2 \
  ~/.cache/jru_score_api ~/.cache/jdvenvs \
  ~/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/data \
  ~/personal_projects/jackdaw-wt ~/balatro-bench \
  2>/dev/null | sort -nr | head -55
```

**M6, references and small candidate hashes.** Low-priority `python3 -B -` scripts read CSV identifiers and README/notes, printed distinct identifiers and checkpoint tags, checked `Path.exists()` for the six shop13c final paths in main and Rust, and fingerprinted selected small ZIP pairs. Sample hashes used `sha256(str(size).encode() + first_1048576_bytes + last_1048576_bytes)`. Full SHA-256 was limited to candidates no larger than 8 MiB. No large model collection was fully hashed. M7 narrowed the CSV fields to exact `agent`, `run`, `model`, `checkpoint` names and grouped the identifiers for the protected-family table.

**M7, retention arithmetic, categories and compression samples.** Another low-priority `python3 -B -` audit grouped sibling run folders, read the selected summary CSVs, counted regular files by suffix and sampled the eight largest files in the data/diagnostic sets. Its exact retention calculation was:

```python
latest = collections.defaultdict(list)
for p in (base / 'runs').rglob('ppo_*_steps.zip'):
    m = re.fullmatch(r'ppo_(\d+)_steps.zip', p.name)
    if m:
        latest[p.parent].append((int(m.group(1)), p))
checkpoints, kept = [], []
for directory, files in latest.items():
    files.sort()
    for i, (step, p) in enumerate(files):
        checkpoints.append(p)
        if (i % 10 == 9 or i >= len(files) - 2
                or step % 500000 == 0 or step == 3350000):
            kept.append(p)
# Sum p.stat().st_blocks * 512 for all, kept, and all minus kept.
```

Output: `all_count=3557`, `all_bytes=13554888704`, `keep_count=434`, `keep_bytes=1721237504`, `save_bytes=11833651200`. Text samples used `f.read(2*1024*1024)` and `gzip.compress(sample, compresslevel=1, mtime=0)` in memory. Whole large files were neither compressed nor hashed. The CSV census returned 3,702,525,952 allocated bytes; score-API JSONL returned 2,529,169,408 bytes.

**M8, later external inventory and native outputs.**

```sh
date -Is; df -B1 /
nice -n 19 ionice -c3 taskset -c 0,1 du -x -B1 --max-depth=1 \
  ~/personal_projects 2>/dev/null | sort -nr | head -25
nice -n 19 ionice -c3 taskset -c 0,1 du -x -B1 -s \
  ~/personal_projects/balatro_rl/.claude/worktrees/agent-a40a446951a1664a5/native/target \
  ~/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/native/target \
  ~/personal_projects/jackdaw-wt/*/target ~/.cache/jdrust ~/.cargo ~/.rustup
nice -n 19 ionice -c3 taskset -c 0,1 find \
  ~/.cache/jru_score_api ~/.cache/jdrust ~/.cache/jdvenvs \
  ~/.t3/worktrees/balatro_rl -type f -name final.zip -printf '%s %p\n' | head -60
nice -n 19 ionice -c3 taskset -c 0,1 du -x -B1 --max-depth=1 ~ \
  2>/dev/null | sort -nr | head -22
nice -n 19 ionice -c3 taskset -c 0,1 du -x -B1 --max-depth=1 \
  ~/.local ~/.codex ~/.claude ~/.t3/userdata 2>/dev/null | sort -nr | head -30
nice -n 19 ionice -c3 taskset -c 0,1 du -x -B1 --max-depth=1 /var \
  2>/dev/null | sort -nr | head -10
```

**M9, storage identity and bundle contents.** A read-only Python script printed `Path.is_symlink()`, `Path.resolve()`, device, inode and link count for the candidate model/data paths. It sampled the five large `c_dm_D.tap.jsonl` files with M6's fingerprint rule. Their common sample hash was `aec5f628a59d3292157f455a4a1779b29ccff54f09dc275a80a9e425a3207bd3`. It used read-only `git bundle list-heads` for the two bundles. Both bundle heads were subsequently checked with `git log --oneline <head> --not --remotes`; both outputs were empty. The broken worktree's `.git` file was read with `cat`.

**M10, code and protocol reads.** Read `AGENTS.md`, `notes/campaign_protocol.md`, the current handoff's machine/sync sections, shop19/shop20/shop21 plans, `scripts/train_ppo_baseline.py`, `scripts/scripted_shop.py`, `scripts/rust_shop_panel.py` and `scripts/sync_machines.sh`. Used low-priority `rg -n` for checkpoint/save logic, model/test references and frozen shop13c pins. Read the other bot's README with `sed -n '1,55p' ~/personal_projects/balatrollm/README.md`. None of these project modules was imported or executed.

**M11, final stable project and disk snapshot, 01:19:19 SGT.**

```sh
nice -n 19 ionice -c3 taskset -c 0,1 find / -maxdepth 1 -type f \
  -printf '%s %p\n' 2>/dev/null
nice -n 19 ionice -c3 taskset -c 0,1 du -x -B1 -s \
  ~/personal_projects/balatro_rl ~/.t3/worktrees/balatro_rl
date -Is; df -B1 /
```

Output included main `19,028,373,504` bytes, T3 worktrees `5,642,051,584` bytes, and `/swapfile` length `17,179,869,184` bytes. Their project sum is `24,670,425,088` bytes. M7's illustrative checkpoint saving subtracted from this is `12,836,773,888` bytes.

## Top 5 actions

These are ranked proposals. **Nothing has been removed or compressed.** Estimates describe different locations; do not count a build target again if its entire worktree is later retired.

1. **Retire unreferenced intermediate checkpoints after generating the protected-file list. Estimated saving up to 11.83 GB.** Keep all published finals, required milestones and sidecars, warm-start parents, stop/crash evidence and the recovery window. The estimate is a candidate ceiling; the exact retired weights would be lost. [M3, M6, M7]
2. **Retire idle Rust build outputs after preserving the pinned runtime binaries. Gross footprint 5.12 GB.** Preserve source, locks and exact campaign wheels. An editable install may need a rebuild before use; this audit did not establish that every target is currently unused. [M8]
3. **Close the eleven valid old Claude worktrees and four non-exclusive T3 candidates after preserving ignored evidence. Gross footprint about 3.17 GB.** Keep local-only reviews, the broken imported folder and the active Rust checkout until reconciled. Git's common object store remains. [M1, M4, M5]
4. **Compress closed recorder CSVs and score-API traces with supported readers and preserved identities. Inferred saving roughly 5.3–5.9 GB combined.** This extrapolates from small samples of 3.70 GB of CSV and 2.53 GB of JSONL, not a full compression measurement. Preserve raw content; old Git blobs remain in history. [M7]
5. **Retire the two Linux shop20 transport bundles once a fresh backup check confirms their heads are retained. Estimated saving about 0.44 GB.** Their heads are already reachable from cached remote refs. Do not infer that this verifies GitHub now, and do not apply this action to the protected Mac scratch/bundle folders. [M2, M9, M10]
