# Review B: Mac disk use and a lean working project

17 November 2026, measurements around 01:14–01:24 SGT. Scope: `/Users/garfield007/jru` and related Mac caches. Read-only review; the only file written is this report. No Linux connection, training, panel, game, process control, git fetch or repository maintenance was performed.

**The working checkout is already small: main is 4.140 GB by du. The surrounding jru tree is 239.766 GB by du, or 236.958 GB apparent size.** Those totals overcount APFS clones. Native APFS measurements found **194.706 GB of private regular-file blocks outside the active run_b copy**, so this is still a substantial real storage problem. Most of the older copies are not sharing their data blocks. [C2–C3]

**The main opportunity is repeated experiment data and completed scratch copies, not Python environments.** Across the scanned tree, `blinds.csv` accounts for 90.642 GB allocated, of which 82.512 GB is private. A separate comparison of retained production folders found 25.675 GB matching files in main by size plus a content fingerprint. Large-file matches are sampled candidates, not proof of whole-file equality. [C3, C7]

All sizes below use **decimal GB = bytes / 1,000,000,000**; command outputs using GiB use powers of 1024. A “private” byte is one macOS says would be freed immediately on removal of that file. It is a conservative measure of reclaimable space, not an arbitrary apportionment of shared blocks.

## What APFS does, and what was actually measured

A clone is a second file name with its own file identity that initially shares the original's stored blocks. Editing a clone can allocate new blocks. Identical contents alone do not prove sharing. A normal copy can be byte-identical and still occupy its own space.

The installed macOS SDK and `man 2 getattrlist` expose read-only attributes:

- `ATTR_CMNEXT_PRIVATESIZE`: bytes freed immediately if the file is deleted.
- `ATTR_CMNEXT_CLONEID`: the same ID identifies pure clones of one data stream.
- `ATTR_CMNEXT_CLONE_REFCNT`: the count of full clones.

I queried these through Python's standard-library ctypes, without compiling, installing or writing a utility. All 1,210,775 regular-file queries succeeded. Hard-linked files were counted once by inode. The active `shop21_work/run_b` was excluded from this detailed scan; only its directory sizes were read. [C3]

| Measure | GB | Meaning |
|---|---:|---|
| Whole jru: du | 239.766 | Repeats blocks attributed to separate APFS clones. [C2] |
| Whole jru: du -A | 236.958 | Apparent file lengths, not unique physical blocks. [C2] |
| Regular-file allocation, excluding run_b | 235.605 | Sum of stat block counts, with hard links counted once. [C3] |
| Private regular-file blocks, excluding run_b | 194.706 | Measured lower bound on immediate savings from removing all scanned files. [C3] |
| Allocation after counting each pure-clone ID once | 211.623 | Upper bound for the scanned regular-file block union; partial sharing between different IDs can reduce it. [C3] |
| Active run_b directory size | 4.162 | du only; private allocation deliberately not measured. [C2] |

**Estimate of real regular-file footprint: roughly 195–216 GB for the whole tree**, inferred from the private lower bound, pure-clone upper bound and up to 4.162 GB for run_b. This excludes filesystem metadata and is not a measured “delete jru” delta. Directory removals can free more than the sum of current private sizes when the last remaining member of a clone family is removed. Conversely, clones outside jru keep shared blocks alive. No extent-by-extent mapping or deletion/free-space experiment was attempted.

This explains an important difference: main and the shop21 copies share most of their blocks, while shop18/19/20's older trees reported allocation essentially all private. Deleting a newly cloned 4 GB checkout can save very little; deleting an old independently stored 4 GB data copy can save nearly 4 GB. [C3]

## Largest folders and what they are

The full, biggest-first du inventory is in the appendix. Here are the folders that drive the decision. Sizes are measured; descriptions come from the handoff's machine sections and the named plans/build notes. [C2–C4, C9]

| Folder | du GB | Private GB | What it holds; retention |
|---|---:|---:|---|
| shop19_work | 32.994 | 32.994 | Production run, voucher test (aov), money facts, build/voucher scratch and transfer bundles. Keep run/aov raw evidence; keep money facts until archived. |
| native_obs | 29.827 | 12.495 | Native observation port: per-piece source exports, cargo targets, venv/cache pairs, fixtures and validation outputs. Separate generated builds from parity evidence. |
| shop20_work | 27.507 | 27.507 | Production run, raw games, facts, board analysis, build/coord copies and bundles. Keep production and raw facts/evaluation evidence; repeated checkout contents can be consolidated later. |
| shop18_work | 24.750 | 24.750 | Production clone, labels, nine finals, fresh/panel raw outputs, several build/test clones. Handoff explicitly keeps run and facts. |
| shop10_work | 20.082 | 16.934 | Many dev/smoke/identity-test clones and a clean rebuild; module holds a historically pinned training extension. Keep the pinned wheel/module and provenance before retiring its build tree. |
| shop08_work | 13.418 | 10.263 | Migration, native module and acceptance/regression clones, bundles and smoke outputs. Several have dirty source files. |
| shop21_work | 12.856 | 0.425 + unknown run_b | New APFS-cloned build/run/run_b plus active game checkpoints. Whole folder stays untouched during production and close-out. |
| wt_sapi | 5.509 | 5.260 | Score-API development, control/patched source exports, build targets, timing/training outputs and stopped runs. Preserve the reference engine source and evidence. |
| wt_launch | 5.140 | 5.140 | Old launch checkout with historical models, checkpoints and panel caches. Clean git status does not cover ignored runs. |
| shop17_work | 5.037 | 5.037 | Completed build/dev/page copies and smoke reference. Handoff labels scratch; retain smoke17 if still cited. |
| shop13_work | 4.873 | 4.873 | Smoke/spike/page copies; production finals and banks live in shop13_run. |
| main | 4.140 | 0.002 | Current code, data, notes and pages. Much is shared with shop21 clones. No runs or .balatro directory here. |
| shop12_work | 4.128 | 4.128 | Smoke/pilot/check/page scratch; the production labels/finals are in shop12_run. Contains untracked scripts. |
| shop10_run through shop17_run, combined | 21.546 | 21.546 | Frozen production copies, models and raw evidence. Individual sizes are in the appendix. Do not remove wholesale. |
| venvs | 3.132 | 0.225 | Four deliberately different reference/runtime environments; jdvenvs is a symlink here, not another copy. |

The production folders above, plus shop18/run, shop19/run and aov, shop20/run and games_951000, total **55.163 GB of private allocation** before consolidation. That includes inherited historical data and raw evidence; it is not all unique evidence. [C3]

The smaller folders have different purposes. `stage1_testdata`, `stage2_inputs`, `stage2_testdata`, `tmpdata`, `xm` and `s7deep` hold port/parity inputs or diagnostics. `gate*`, `s3A`, `s3B`, `stage3_regen` and `tapes3` mainly hold gate scripts, console output and diagnostic JSON; the tiny `tapes3` folder is not a large raw-tape archive. `port`, `pre-rust-port`, `wt*` and the native-observation piece `wt` folders include source exports or old experiment checkouts; exports without .git need content reconciliation. `attic` keeps earlier wt_launch data/log/run state from restorations. `runs_ro/ft01_s1/ckpt` preserves an old model checkpoint, and `wheel023` holds a reference wheel. Their exact sizes are listed below, so none needs speculative bulk removal. Purpose evidence: campaign notes plus read-only ls of these paths. [C2–C3, C9]

## What is duplicated

### The same historical CSVs were carried into many checkouts

`blinds.csv` records each blind, including JSON representations of the joker board at entry and exit. Those board snapshots repeat inside long CSV rows. The recorder then exports hands, events, visits and other streams beside it. This is useful diagnostic evidence, but copying all previous data into every new build folder multiplies it. See `scripts/rust_shop_panel.py:445–505` and the sampled CSV header. [C9]

Content samples demonstrate the repetition:

- One shop08 blinds file: 16,379,551 bytes, matching size and first/last-MiB hash in **41** checked project repositories.
- One shop13c blinds file: 17,284,533 bytes, matching in **31** repositories.
- The shop19 fresh shop19ra_s1 CSV is 59,066,774 bytes in production. An existing main gzip is 1,245,836 bytes, with matching original-size trailer and first MiB. This example is about 47 times smaller, but I did **not** verify complete equality or project that ratio onto every file. Nothing was compressed during this audit. [C6]

The more systematic comparison below retained main as the reference. Small files up to 1 MiB were fully hashed; larger files used size plus SHA-256 of first and last MiB. Files absent from main or with a different size were left out. All same-size candidates matched their fingerprints. The private bytes are measured; claiming that every large candidate is a complete duplicate would go beyond the evidence. [C7]

| Production folder | Matching files | Candidate private GB | Files absent/different size in main |
|---|---:|---:|---:|
| `shop10_run` | 1090 | 0.992 | 3 |
| `shop11_run` | 1159 | 1.111 | 3 |
| `shop12_run` | 1285 | 1.343 | 3 |
| `shop13_run` | 1549 | 1.580 | 3 |
| `shop14_run` | 1618 | 1.697 | 3 |
| `shop15_run` | 1762 | 1.937 | 3 |
| `shop16_run` | 1801 | 1.998 | 3 |
| `shop17_run` | 1909 | 2.182 | 3 |
| `shop18_work/run` | 2200 | 2.704 | 12 |
| `shop19_work/run` | 2848 | 3.654 | 24 |
| `shop19_work/aov` | 2275 | 2.764 | 9 |
| `shop20_work/run` | 2923 | 3.713 | 0 |
| **Total** | **22,419** | **25.675** | |

**Proposed treatment:** after the owner authorizes consolidation, perform whole-file comparisons of this narrowed candidate list, retain one canonical copy, and document the replacement paths. Preserve each folder's changed summary rows, unmatched files and provenance. Do not replace whole data trees based on a directory name. Existing handoffs designate production copies read-only, so this is a future retention-policy change, not permission to edit them now.

### Raw results have several representations

The panel writes a JSONL checkpoint per chunk so it can resume completed games. It merges those streams into `results.json`, then exports CSVs. These overlap in information; they are not necessarily byte duplicates or interchangeable by the current CLI. [C9]

- Across the detailed scan: **313 results.json files, 10.774 GB allocated and 10.769 GB private**. [C3]
- shop19 fresh output directory: **4.308 GB**, including its **2.137 GB results.json** and approximately **2.171 GB** of checkpoint files (subtraction, inferred from du and the measured JSON file). [C3, C8]
- shop18 raw fresh/panel output tree: **4.151 GB**. shop19 raw fresh/panel tree: **6.210 GB**. shop20 games_951000: **0.939 GB**. These are retained evidence, not automatic deletion targets. [C2, C8]

For an unfinished job, the JSONL checkpoint is needed to resume. For a closed result, keep a canonical raw representation plus identity, recipe, source commit, game seeds, validity/readout outputs and checksums. Rebuilding CSVs from a validated `results.json` has a supported `--record-from` route. Rebuilding merged JSON from the checkpoint streams needs a documented, tested offline path before treating it as disposable. Keep the existing raw hash identity or explicitly record a new archive hash; compression changes file bytes.

The results-page builder reads CSVs under data; it does not need cargo targets, every training checkpoint or every job checkout. Detailed traces still support later diagnosis and should remain available in an archive. [C9]

### Models are repeated, but are not the largest category

The scan found **1,130 model ZIPs under runs, 8.228 GB logical and 8.231 GB private**, including checkpoints, not just finals. Among **149 final.zip files**, size plus first/last-MiB fingerprints identified **41 extra copies in nine groups**, representing **0.297 GB** of candidate duplicate content. This does not cover duplicates among all intermediate checkpoints. [C3, C6]

The shop13c production finals recur in 12 / 11 / 11 sampled locations for copies s1/s2/s3, excluding active run_b. Full SHA-256 checks on the small ZIPs in shop13_run versus shop20_work/run confirmed the three pins:

```text
s1 164f0d2cc0358cbb461d181a39eacd54ff9136a05db58c9041a531fd376eaa20
s2 e0a25f7e0112ce558d0700d635a9a056391ad1c06aceb923a2cbbd2e1e174d02
s3 68de30e4347998cc0929ccb4fe9cd1202d3e400f49612e49aae8fd640087e7ce
```

Keep a canonical final for every trained copy used in a published/frozen result, every checkpoint used in a registered comparison, required regression-test models, parent models needed by continuations, and stopped/crash evidence. Keep an active run's latest recovery checkpoint and optimizer state. A final cannot be regenerated reliably by merely training again: repeating training is costly and is not a substitute for preserving the measured model.

Unselected intermediate checkpoints can be retired only after checking registered milestone comparisons and recovery needs. Preserve manifests and TensorBoard/training diagnostics. Never commit models. For future jobs, copy only the explicitly pinned small models into an isolated run, as the current handoff requires; do not copy the entire historical runs tree.

### Venv duplication mostly shares blocks

There are **24 pyvenv.cfg environments** in jru, including small build-only environments. Their per-environment allocations sum to **17.262 GB**, but only **1.084 GB is currently private**. Local per-build uvcache folders sum to **11.902 GB allocated, 0.345 GB private**. Much of this is APFS sharing with installed packages and other caches; these sums cannot be added as independent physical costs. [C3–C4]

The four central venvs are not identical. Package METADATA/RECORD inventories show:

- py-42404f6 has jackdaw 0.1.0; py-rust023 has official 0.2.3.
- sapi-patched has 0.2.3+scoreapi.597d581.
- sapi-ctl labels jackdaw 0.2.3 too, but its core binary differs from the official runtime. The three Rust core binaries have different sizes and sampled hashes.
- Native-observation/module environments add balatro_native and maturin; later build environments also have changed dependency versions.
- Matching package version labels do not establish byte identity. RECORD files also vary, partly from installed scripts and build packaging. [C4, C6]

Keep the production interpreter `~/jru/venvs/py-rust023` and historical engine references needed to reproduce frozen identities. Before replacing a historical module environment, retain its wheel, source commit/tree, dependency inventory and the exact extension hash; for shop10 the documented module pin is `a6471310…`. A future rebuild may function correctly but produce a different binary hash. Do not mutate any venv used by a running job.

| Environment | Allocated GB | Private GB | jackdaw package label |
|---|---:|---:|---|
| `shop05_work/module/venv` | 0.829 | 0.056 | 0.2.3+scoreapi.597d581 |
| `wt_sapi/src_dev/.venv` | 0.072 | 0.009 | 0.2.3 |
| `wt_sapi/buildvenv` | 0.049 | 0.000 | none |
| `shop08_work/module/venv` | 0.829 | 0.057 | 0.2.3+scoreapi.597d581 |
| `shop08_work/devmod/venv` | 0.830 | 0.057 | 0.2.3+scoreapi.597d581 |
| `venvs/py-rust023-sapi-ctl` | 0.784 | 0.056 | 0.2.3 |
| `venvs/py-rust023` | 0.784 | 0.056 | 0.2.3 |
| `venvs/py-42404f6` | 0.782 | 0.057 | 0.1.0 |
| `venvs/py-rust023-sapi-patched` | 0.784 | 0.056 | 0.2.3+scoreapi.597d581 |
| `native_obs/agents/W3/venv` | 0.833 | 0.053 | 0.2.3+scoreapi.597d581 |
| `native_obs/agents/S/venv` | 0.820 | 0.056 | 0.2.3+scoreapi.597d581 |
| `native_obs/agents/A/venv` | 0.773 | 0.009 | 0.2.3+scoreapi.597d581 |
| `native_obs/agents/W2/venv` | 0.820 | 0.056 | 0.2.3+scoreapi.597d581 |
| `native_obs/agents/W2/venv_base` | 0.817 | 0.052 | 0.2.3+scoreapi.597d581 |
| `native_obs/agents/F/venv` | 0.820 | 0.056 | 0.2.3+scoreapi.597d581 |
| `native_obs/agents/E/venv` | 0.836 | 0.056 | 0.2.3+scoreapi.597d581 |
| `native_obs/agents/W1/venv` | 0.817 | 0.053 | 0.2.3+scoreapi.597d581 |
| `native_obs/int/venv` | 0.836 | 0.056 | 0.2.3+scoreapi.597d581 |
| `native_obs/campaign/venv` | 0.820 | 0.056 | 0.2.3+scoreapi.597d581 |
| `native_obs/final/venv` | 0.820 | 0.056 | 0.2.3+scoreapi.597d581 |
| `native_obs/venv` | 0.832 | 0.056 | 0.2.3+scoreapi.597d581 |
| `shop10_work/module/venv` | 0.829 | 0.056 | 0.2.3+scoreapi.597d581 |
| `shop10_work/clean1/venv` | 0.775 | 0.002 | 0.2.3+scoreapi.597d581 |
| `upstream_jackdaw/jackdaw/.venv` | 0.071 | 0.008 | 0.2.6 |

`~/.cache/jdvenvs -> /Users/garfield007/jru/venvs` was verified with ls. Do not count or remove it as an additional large environment. [C1]

### Rust build outputs and bundles

**23 cargo target directories** total **12.191 GB allocated / 11.465 GB private**. They are generated build/test files, unlike source, frozen wheels, installed extension binaries and fixtures. Removing a retired target forces recompilation later; it does not erase the trained model. The private total for targets outside the proposed shop10–20 scratch removals is **9.013 GB**, with paths listed in the action below. [C3–C4]

There are **99 bundles totalling 6.627 GB of file contents / 6.628 GB allocated**, all private. **98** contain heads in already-pushed project history. The exception is `native_obs/jd_cb107f4.bundle` (**0.014 GB**), a separate jackdaw engine history: its head is absent from the main project object database and must be retained until a separate durable copy is verified. [C3, C5]

For project bundles I used `git bundle list-heads`, `git cat-file -e SHA^{commit}`, `git branch -r --contains SHA` and ancestry checks against main's cached origin refs. A read-only `git ls-remote` confirmed the server heads exactly matched those cached refs:

```text
origin/jackdaw-rust-upgrade 0684eaa5996d20d9c7a391479bd762bf0ccb02e6
origin/main                69f01cce631f3b93461a70222061e2104135dd5a
```

Therefore the checked project bundle heads are reachable from current GitHub branches, not just inferred from stale local labels. A bundle's ignored models or raw outputs are not covered by this check: ordinary git bundles do not include those files. The 35 root bundles alone occupy **1.886 GB** and are a particularly simple future removal candidate. [C5, C8]

## Uncommitted and unpushed work: preserve before cleaning

Main's `git worktree list --porcelain` lists only main. Many folders called wt are source exports without .git, not registered worktrees. Native-observation piece folders are also largely source exports; their dependency checkout .git directories are a different repository. Without a source diff, their names or age do not prove they contain nothing unique.

I checked status and local branch heads in **98 project repositories**, excluding active run_b and nested jackdaw dependency repositories. All checked local project branch heads are reachable from the two verified pushed project refs. Eleven page-writeup heads are in origin/main rather than the experiment branch. **53 repositories are dirty** (including expected generated outputs). This answers “unpushed commits” only for checked branch heads; dangling/unreferenced objects, reflog-only work and export-folder edits were not exhaustively audited. [C5–C6]

Highest-risk source leftovers:

| Path | Finding | Future retention gate |
|---|---|---|
| shop08_work/{am1,a5,lanes,dev,check,mig} | Modified native Rust/Python files and untracked scripts | Compare against the frozen implementation; preserve unique diffs before any whole-folder removal. |
| shop05_work/suites/wt | Modified test_rs_first_campaign.py | Check whether it is incorporated or a discarded test amendment. |
| shop12_work/check_build | Untracked shop12_check.py and its test | Compare with main. |
| shop18_work/build | Untracked shop18_ratio_check.py | Compare with main. |
| shop17_work/dev | Untracked shop17_diagnose.py | Compare with recorded diagnosis source. |
| shop14_work/build, shop15_work/build, shop20_work/facts/build | Dirty rule/panel source and untracked checks/tests | Preserve any unreconciled code. |
| shop07_work/dev, wt_shop04, shop06_work/res | Rule/export/readout leftovers | Compare and archive small unique files. |
| page_writeup repositories | Some generated dashboard changes; committed heads already pushed | Regenerable only after confirming generator/data version; save unique prose. |
| shop10/11/12 production, shop18/19 production, shop20 coord | Changed/untracked CSVs and outputs | Expected experiment evidence; never use git cleanliness alone as a removal criterion. |

The separate `native_obs/jackdaw-src` repository was clean at cb107f4 with a matching cached tracking branch. `upstream_jackdaw/jackdaw` was clean at f79f675 on player-view-observation with matching cached tracking branch. Their remote server tips were not queried, so those upstream backup claims remain local-only. Keep source/branch evidence until remote durability is checked. [C6]

## What must survive, and what can be regenerated

| Artifact | Why keep it | How to retire extra copies; risk |
|---|---|---|
| Frozen code, preregistration, amendments, campaign log, seed ledger | Defines what was actually tested | Already tracked/pushed where checked; source exports with unique edits still need reconciliation. |
| Canonical final/milestone models, manifests, exact modules/wheels | Replay the measured policy and identify engine/observation version | Deduplicate by full hash after narrowing candidates; keep at least one durable copy plus backup. Losing one can make a result unreplayable. |
| Canonical raw game streams, labels, banks, crash/stop captures | Verify results and investigate failures | Archive closed experiments, verify read-back and inventory before retiring local copies. Handoffs explicitly keep much of this. |
| Exported summary/per-game CSVs, identities, verdicts, notebook, pages | Rebuild results and explain them | Keep main's canonical data. Extra traces/export representations may be regenerated from verified raw sources, subject to schema/source version. |
| Active model checkpoints, game JSONL and interpreter | Resume current production safely | Retain until completed, validated, reviewed and archived. No action on shop21 now. |
| target/, test builds, temporary wheel download caches | Recompilation/install speed | Retired builds can regenerate them. Keep frozen wheel/installed module first; rebuild may not reproduce the same binary hash. |
| Closed dev/smoke clones | Isolated development and acceptance at the time | Regenerate source from pushed commit; preserve unique edits, needed smoke reference and unique outputs first. |
| Superseded project bundles | Offline transfer before GitHub-only sync | Checked pushed heads make most redundant. Preserve a deliberate offline backup if desired, rather than dozens of full-history bundles. |

Special retained items are small relative to the copied datasets: shop12 labels occupy **0.033 GB**, shop13 banks **0.013 GB**, shop18 labels **0.032 GB**, and native_obs/data **0.231 GB**. Saving these useful training/parity inputs costs little compared with keeping every build tree. [C8]

## The rest of the Mac

`df -h /` reports 13 GiB used because / is the sealed system snapshot, not the user-data volume. `df -h /System/Volumes/Data` reports **459 GiB used and 442 GiB available**. `diskutil apfs list` reports **520.4 GB consumed / 474.2 GB free** in the main 994.6 GB container, with Data consuming 493.1 GB. No snapshots were listed for Data. These are different accounting scopes; their difference must not be attributed to jru or clone savings. [C1]

Brief observed non-jru items, **du sizes only, not private-space estimates**:

| Location | du GB | Comment |
|---|---:|---|
| /Applications | 26.872 | Includes Xcode 4.213 GB, iMovie 3.941 GB and other installed apps. |
| /Library/Developer | 19.410 | CoreSimulator subtree 17.695 GB; mounted simulator volumes can affect recursive accounting. Do not add these mechanically to container usage. |
| ~/personal_projects | 18.127 | Includes older balatro_rl 6.320 GB, plus unrelated projects. |
| ~/.cache | 11.255 | uv 8.791 GB, codex-runtimes 1.973 GB, Hugging Face 0.490 GB. |
| ~/.t3 | 9.786 | Worktrees 6.148 GB, userdata 1.456 GB, backups 1.404 GB; separate retention policies apply. |
| ~/Library/Caches | 8.485 | Includes browser/developer/application caches; privacy errors limited the scan. |
| ~/.codex | 2.827 | Packages, sessions and plugins; not project training data. |
| ~/.rustup | 0.477 | Toolchains. |
| ~/balatro_game_videos | 0.226 | Owner's game videos. |
| ~/.cargo | 0.052 | Global cargo registry/bin is small; local target directories are the Rust cost. |

Sources: C1/C8. These are a selected scan, not a complete home/disk audit. Downloads/Trash and some protected paths returned permission errors; no zero-size inference was made. The older balatro_rl checkout is related but outside the requested jru subtree. It merits a separate artifact comparison, not automatic removal.

For the global uv cache, a separate APFS scan measured **8.791 GB allocated but only 1.538 GB private**. Keeping active venvs alive means removing the cache alone would save far less than its du size. Future cache maintenance should use uv's supported cache management, after retaining required wheels/source snapshots. No cache command was run. [C4]

## Keeping future runs within 20–30 GB

The current instruction “No cleanup of ~/jru” and production-read-only handoffs remain in force. This report recommends a policy change for the owner/coordinator to approve later; it performs no cleanup.

A practical working-space design is:

1. **One working checkout, one active committed job copy.** Keep main and at most the current build/run isolation. Continue APFS cloning for isolation, but start from the lean checkout, not the previous run directory. Do not carry inherited output trees into each clone.
2. **Explicit input manifests.** Each job lists its few model pins, engine wheel/module, config and source commit. Copy only those models. Keep path/hash checks; avoid entire runs/data copies.
3. **Separate results from source copies.** Write a run's output once outside the code copy. Export canonical summaries once into main. Keep full traces for that experiment in one raw archive, not in every later checkout.
4. **Give a completed experiment a retention manifest.** List finals and registered milestones, parent lineage, labels/banks, raw streams, identities, validity/readout, source/module pins and archive location. Unique work must be reconciled before scratch removal. Closed evidence can live on external storage or another durable archive; a second directory on this same disk does not save disk space.
5. **Keep only necessary recovery checkpoints during training.** Preserve registered milestones and recent recovery points, then retire unselected intermediates after close-out. Stop/crash evidence is retained deliberately.
6. **Use shared dependency caches and a small set of versioned venvs.** Preserve differing reference engines. Limit per-agent uvcache/venv sprawl; APFS sharing helps, but folder counts and provenance still become difficult to manage.
7. **Retire cargo targets after their job closes.** Preserve wheels/binaries needed by pinned identities first. Avoid repeated clean builds when native/observation code did not change, following minimum_tests.md.
8. **No new transfer bundles for this branch.** The current GitHub-only handoff already requires this. Verify pushed commit reachability, then keep only any intentionally chosen offline backup.
9. **Record a storage close-out with the campaign close-out.** Low-priority du and APFS-private totals, what is unique, what is archived, what remains resumable. Add a budget check before launching the next job; it must not silently delete anything.

**Suggested budget, a design allocation rather than a measured forecast:** main/data/source 5 GB, versioned runtime/reference environments and pinned inputs 3 GB, active output/recovery allowance 10 GB, recent diagnosis evidence 5 GB, build/cache allowance 2 GB = **25 GB**. Check both apparent/du totals and APFS private allocation so clones cannot hide an uncontrolled logical tree.

The large scratch/data actions below can recover substantial space, but will not by themselves prove the entire historical archive fits in 30 GB. Reaching that cap for *all* of jru also requires moving closed, unique evidence to a verified archive or explicitly narrowing what “working folder” includes. That archive decision must retain reproducibility, not discard raw evidence to meet a number.

## Measurement commands and limitations

All cited numbers come from these read-only commands/programs. Working directory was `/Users/garfield007/jru/main`. Commands used `nice -n 19` for du/find and the heavier Python scans, with at most two single-process scans at a time. No project code was imported or run. One initial main-only `du -h` was inadvertently issued without nice; it completed, and the cited totals come from the subsequent niced scans.

**C1 — disk, filesystem and symlink context**

```sh
df -h /
df -k /
df -h /System/Volumes/Data
sw_vers
diskutil info /
diskutil apfs list
diskutil apfs listSnapshots /System/Volumes/Data
ls -l /Users/garfield007/.cache/jdvenvs
man du
man 2 getattrlist
rg -n 'CLONE|PRIVATESIZE|ALLOCSIZE|FSOPT_ATTR_CMN_EXTENDED' /Library/Developer/CommandLineTools/SDKs/MacOSX.sdk/usr/include/sys/attr.h
```

**C2 — folder sizes**

```sh
nice -n 19 du -k -d 1 /Users/garfield007/jru
nice -n 19 du -A -k -d 1 /Users/garfield007/jru
nice -n 19 du -k -d 2 /Users/garfield007/jru/native_obs /Users/garfield007/jru/shop10_work /Users/garfield007/jru/shop18_work /Users/garfield007/jru/shop19_work /Users/garfield007/jru/shop20_work /Users/garfield007/jru/shop21_work /Users/garfield007/jru/venvs /Users/garfield007/jru/main
```

**C3 — APFS metadata census**

Run as `nice -n 19 python3 -B - <<'PY' … PY`. It used os.walk without following symlinks, skipped run_b before traversing its files, used lstat and a global inode set, and aggregated logical length, stat.st_blocks*512, private size and file count by top-level folder, next level and file category. It retained clone IDs for the unique-ID upper bound. The exact syscall definition and decoding used were:

```python
import ctypes, os, struct
class Attr(ctypes.Structure):
    _fields_ = [
        ('count', ctypes.c_uint16), ('reserved', ctypes.c_uint16),
        ('common', ctypes.c_uint32), ('vol', ctypes.c_uint32),
        ('dir', ctypes.c_uint32), ('file', ctypes.c_uint32),
        ('fork', ctypes.c_uint32),
    ]
lib = ctypes.CDLL(None, use_errno=True)
a = Attr(5, 0, 0x80000000, 0, 0, 0, 0x1308)
b = ctypes.create_string_buffer(128)
# Executed for each regular file p:
rc = lib.getattrlist(os.fsencode(p), ctypes.byref(a), b, 128, 0x21)
# Verify rc == 0 and returned fork attribute mask == 0x1308:
returned_mask = struct.unpack_from('I', b, 20)[0]
private_bytes, clone_id, ext_flags, refs = struct.unpack_from('QQQI', b, 24)
```

The category order was site-packages, target, uvcache, .git; remaining data/runs paths were assigned next, then filename overrides for bundles, results.json and blinds.csv. Consequently category rows are disjoint, but “data” excludes its separately listed blinds/results files. Folder totals overlap category totals and must not be added together.

No physical extents were enumerated. Counting the largest block allocation once per clone ID handles pure clones, not all partial sharing or external references. Private sizes are valid observations of a changing live filesystem, not a transactionally consistent snapshot.

**C4 — environments, generated targets, cache allocation**

```sh
nice -n 19 find /Users/garfield007/jru -name .git -prune -o -name pyvenv.cfg -print -o -name target -prune -o -name site-packages -prune -o -path /Users/garfield007/jru/shop21_work/run_b -prune
ls -l /Users/garfield007/jru/venvs
```

A second `nice -n 19 python3 -B` census walked the 24 venv roots, 23 target roots, 15 local uvcache roots and ~/.cache/uv, using the C3 syscall with fork mask 8 (private size only). It counted hard links once per root. It read each venv's pyvenv.cfg and package METADATA Name/Version plus small RECORD hashes. No interpreter in those environments was executed.

**C5 — repository and bundle preservation**

```sh
git --no-optional-locks worktree list --porcelain
git --no-optional-locks remote -v
git --no-optional-locks branch -r
git --no-optional-locks ls-remote origin refs/heads/jackdaw-rust-upgrade refs/heads/main
```

A `nice -n 19 python3 -B` driver found .git entries (excluding active run_b) and invoked, sequentially with GIT_OPTIONAL_LOCKS=0:

```sh
git --no-optional-locks rev-parse HEAD
git --no-optional-locks status --porcelain=v1 --untracked-files=normal
git --no-optional-locks for-each-ref '--format=%(objectname) %(refname:short)' refs/heads/
git --no-optional-locks diff --stat
git --no-optional-locks bundle list-heads /absolute/path/to/candidate.bundle
# Against main, per candidate commit:
git --no-optional-locks cat-file -e 'SHA^{commit}'
git --no-optional-locks branch -r --contains SHA
git --no-optional-locks merge-base --is-ancestor SHA origin/jackdaw-rust-upgrade
git --no-optional-locks merge-base --is-ancestor SHA origin/main
```

**C6 — sampled duplicate checks**

A `nice -n 19 python3 -B` standard-library program used the following fingerprint, not full-file hashes for large data files:

```python
def sample(p):
    size = p.stat().st_size
    with p.open('rb') as f:
        head = f.read(1048576)
        f.seek(max(0, size - 1048576))
        tail = f.read(1048576)
    return size, hashlib.sha256(head + tail).hexdigest()
```

Inputs: the 149 final.zip paths discovered by C3; the two example historical CSV relative paths named above in the C5 project roots; and the shop19 fresh example. Full hashes were confined to the six small production ZIP candidates named above. Existing gzip evidence used gzip.open(...).read(1048576) and its last-four-byte ISIZE trailer. Three central jackdaw .so files were sampled similarly. Separate jackdaw git status, log -1 and branch -vv were read only.

**C7 — narrowed repeated-data census**

A `nice -n 19 python3 -B` program traversed only data/ under shop10_run–shop17_run, shop18_work/run, shop19_work/{run,aov}, shop20_work/run. It compared the same relative path in main, required the same size, fully hashed files <=1 MiB, used C6 sampling otherwise, and summed candidate stat allocation and C3 private size. Symlinks were skipped. It did not compare compressed files to raw files or execute exporters.

**C8 — detailed and non-project du commands**

```sh
nice -n 19 du -c -k /Users/garfield007/jru/*.bundle
nice -n 19 du -k -d 1 /Users/garfield007/jru/shop19_work/run/notes/decisions/rust_port/shop19/results/out /Users/garfield007/jru/shop18_work/run/out /Users/garfield007/jru/wt_launch/runs /Users/garfield007/jru/wt_sapi/runs /Users/garfield007/.cache/uv /Users/garfield007/jru/shop19_work/run/runs /Users/garfield007/jru/shop13_run/runs /Users/garfield007/jru/shop12_run/runs
nice -n 19 du -k -d 1 /Users/garfield007/.cache /Users/garfield007/Library/Caches /Users/garfield007/.cargo /Users/garfield007/Downloads /Applications /Library/Developer /Users/garfield007/.Trash
nice -n 19 du -k -d 1 /Users/garfield007/personal_projects /Users/garfield007/Library/Developer /Users/garfield007/.t3 /Users/garfield007/.codex /Users/garfield007/balatro_game_videos /Users/garfield007/Downloads /Users/garfield007/.rustup
nice -n 19 du -k -d 1 /Users/garfield007/jru/shop10_work/module/dist /Users/garfield007/jru/shop18_work/run/runs/shop18_labels /Users/garfield007/jru/native_obs/data /Users/garfield007/jru/native_obs/agents/W2/data /Users/garfield007/jru/native_obs/agents/S/data
```

Permission errors were not interpreted as empty directories. Size snapshots differ slightly in active output folders because production continued.

**C9 — purpose and retention sources**

Read AGENTS.md, notes/campaign_protocol.md, handoff.md (especially lines 1–115, 152–155, 200–203, 241–243, 283–286, 326–329, 360–362, 387–389, 422–424, 450–452, 477–480, 569–575, 600–627), README's machine section and notes/minimum_tests.md. Targeted rg/sed reads covered rust_shop_panel.py run_job/record/record-from (249–334, 445–508, 601–626), build_results_page.py input handling, native_obs/{facts,plan,pieces} and shop10 build/manifest module pins. No described command for training, export, publishing or rebuilding was executed.

The project-referenced benchmark-checklist, principles, technical-writing and unslop skills were not found in the available local skill locations. I applied the requested source/measurement and plain-language rules directly. No further reviewer or subagent was launched.

## Appendix: complete first-level folder inventory

C2 gives du and apparent size; C3 gives private regular-file blocks. Tiny directories can round to 0.000 GB. Private is a measured conservative reclaimable floor; where it equals du, nearly all reported allocation is private. Upper cost is the du column; sharing makes the exact attribution of shared rows ambiguous. shop21 includes active run_b in du/apparent but excludes it in private.

| Folder under ~/jru | du GB | du -A GB | Private GB |
|---|---:|---:|---:|
| `shop19_work/` | 32.994 | 32.923 | 32.994 |
| `native_obs/` | 29.827 | 28.619 | 12.495 |
| `shop20_work/` | 27.507 | 27.425 | 27.507 |
| `shop18_work/` | 24.750 | 24.666 | 24.750 |
| `shop10_work/` | 20.082 | 19.784 | 16.934 |
| `shop08_work/` | 13.418 | 13.141 | 10.263 |
| `shop21_work/` | 12.856 | 12.816 | 0.425 + active copy unmeasured |
| `wt_sapi/` | 5.509 | 5.472 | 5.260 |
| `wt_launch/` | 5.140 | 5.131 | 5.140 |
| `shop17_work/` | 5.037 | 5.016 | 5.037 |
| `shop13_work/` | 4.873 | 4.845 | 4.873 |
| `main/` | 4.140 | 4.126 | 0.002 |
| `shop12_work/` | 4.128 | 4.102 | 4.128 |
| `shop14_work/` | 3.739 | 3.719 | 3.739 |
| `shop13_run/` | 3.410 | 3.400 | 3.410 |
| `shop05_work/` | 3.354 | 3.243 | 1.777 |
| `venvs/` | 3.132 | 2.892 | 0.225 |
| `shop12_run/` | 3.131 | 3.114 | 3.131 |
| `shop17_run/` | 3.067 | 3.057 | 3.067 |
| `shop15_run/` | 2.976 | 2.966 | 2.976 |
| `shop16_run/` | 2.537 | 2.527 | 2.537 |
| `shop14_run/` | 2.533 | 2.524 | 2.533 |
| `shop16_work/` | 2.502 | 2.491 | 2.502 |
| `shop15_work/` | 2.448 | 2.437 | 2.448 |
| `shop10_run/` | 2.259 | 2.251 | 2.259 |
| `shop11_run/` | 1.634 | 1.626 | 1.634 |
| `shop06_work/` | 1.580 | 1.551 | 1.580 |
| `shop07_work/` | 1.520 | 1.496 | 1.520 |
| `shop11_work/` | 1.347 | 1.337 | 1.347 |
| `upstream_jackdaw/` | 1.140 | 1.126 | 1.018 |
| `shop04_work/` | 1.129 | 1.123 | 1.129 |
| `attic/` | 0.741 | 0.741 | 0.741 |
| `tmpdata/` | 0.673 | 0.666 | 0.673 |
| `wt_launch_smoke/` | 0.292 | 0.288 | 0.292 |
| `mac_job_01/` | 0.276 | 0.275 | 0.276 |
| `wt_coord2/` | 0.213 | 0.209 | 0.213 |
| `wt_A/` | 0.208 | 0.204 | 0.208 |
| `wt_B/` | 0.208 | 0.203 | 0.208 |
| `wt/` | 0.206 | 0.202 | 0.206 |
| `wt_coord/` | 0.205 | 0.201 | 0.205 |
| `wt_native_smoke/` | 0.198 | 0.195 | 0.198 |
| `wt_nlane/` | 0.158 | 0.155 | 0.158 |
| `wt_first/` | 0.135 | 0.134 | 0.135 |
| `stage2_testdata/` | 0.093 | 0.091 | 0.093 |
| `port/` | 0.084 | 0.082 | 0.084 |
| `xm/` | 0.072 | 0.072 | 0.072 |
| `wt_fc_smoke/` | 0.033 | 0.033 | 0.033 |
| `s7deep/` | 0.014 | 0.013 | 0.014 |
| `stage2_inputs/` | 0.013 | 0.012 | 0.013 |
| `runs_ro/` | 0.007 | 0.007 | 0.007 |
| `pre-rust-port/` | 0.002 | 0.001 | 0.002 |
| `wheel023/` | 0.001 | 0.001 | 0.001 |
| `speed/` | 0.001 | 0.001 | 0.001 |
| `s3A/` | 0.000 | 0.000 | 0.000 |
| `stage2_build/` | 0.000 | 0.000 | 0.000 |
| `gate/` | 0.000 | 0.000 | 0.000 |
| `s3B/` | 0.000 | 0.000 | 0.000 |
| `tapes3/` | 0.000 | 0.000 | 0.000 |
| `gate_coord/` | 0.000 | 0.000 | 0.000 |
| `gate_A/` | 0.000 | 0.000 | 0.000 |
| `stage3_regen/` | 0.000 | 0.000 | 0.000 |
| `gate_B/` | 0.000 | 0.000 | 0.000 |
| `shop07_facts/` | 0.000 | 0.000 | 0.000 |

Root-level files are another **1.886 GB** (C3), mostly the 35 bundles (C8). These plus the directory inventory account for C2's whole-tree total; active outputs grew during the audit.

## Appendix: file categories, excluding active run_b

C3; regular files only. Do not add these to folder rows.

| Category | Files | Logical GB | Allocated GB | Private GB |
|---|---:|---:|---:|---:|
| blinds.csv | 5,204 | 90.631 | 90.642 | 82.512 |
| data | 149,188 | 38.899 | 39.255 | 36.072 |
| other | 290,651 | 25.256 | 25.959 | 24.657 |
| site-packages | 438,437 | 15.118 | 16.345 | 1.081 |
| runs | 12,518 | 14.214 | 14.243 | 14.243 |
| target | 27,594 | 12.109 | 12.191 | 11.465 |
| uvcache | 281,974 | 11.126 | 11.902 | 0.345 |
| results.json | 313 | 10.773 | 10.774 | 10.769 |
| .git | 4,797 | 7.653 | 7.667 | 6.934 |
| bundles | 99 | 6.627 | 6.628 | 6.628 |

## Appendix: checked project repository heads and status

C5. Every listed branch head is preserved in the verified origin/jackdaw-rust-upgrade or origin/main history. “Clean” says nothing about ignored runs/logs. Combined staged/unstaged modified counts can refer to different files. No status was read in active run_b. Export-only folders do not appear here.

| Repository under ~/jru | HEAD | Working state |
|---|---|---|
| `shop05_work/smoke/wt` | `fb019fbdae60` | clean |
| `shop05_work/suites/wt` | `d24145f6ab7a` | modified 1 |
| `shop05_work/module/wt` | `03a772dbc2c6` | clean |
| `shop13_work/smoke` | `03bdf7322440` | untracked 4 |
| `shop13_work/page_writeup` | `bd1a984a2599` | modified 1 |
| `shop13_work/smoke_old` | `7937fee3b618` | untracked 5 |
| `shop13_work/spike` | `cd4580d0096d` | untracked 1 |
| `shop12_work/smoke` | `3f327d60bd0f` | untracked 20 |
| `shop12_work/page_writeup` | `17c33e343a5a` | modified 1 |
| `shop12_work/check_build` | `793bf17e332d` | untracked 2 |
| `shop12_work/pilot` | `e44241e87eea` | untracked 4 |
| `shop04_work/lane_smoke` | `02223caf6e7a` | untracked 3 |
| `shop08_work/smoke/wt` | `27e9f44b7d59` | clean |
| `shop08_work/am1` | `765ebbcd0634` | modified 1, modified 24, untracked 16 |
| `shop08_work/a1py/old` | `765ebbcd0634` | untracked 1 |
| `shop08_work/a1py/new` | `0e29d808a072` | untracked 1 |
| `shop08_work/a5` | `765ebbcd0634` | modified 1, modified 21, untracked 7 |
| `shop08_work/regress/wt2` | `48d1d98557ae` | clean |
| `shop08_work/regress/wt` | `c661ee427156` | clean |
| `shop08_work/module/wt` | `5093ba58a682` | clean |
| `shop08_work/lanes` | `765ebbcd0634` | modified 1, modified 21, untracked 6 |
| `shop08_work/dev` | `765ebbcd0634` | modified 1, modified 24, untracked 18 |
| `shop08_work/check` | `765ebbcd0634` | modified 1, modified 22, untracked 9 |
| `shop08_work/smoke2/wt` | `96f0c8fdc962` | clean |
| `shop08_work/mig` | `765ebbcd0634` | modified 1, modified 23, untracked 10 |
| `wt_launch_smoke` | `7f178a6019b0` | clean |
| `shop15_work/page_writeup` | `159b2e50a95c` | modified 1 |
| `shop15_work/build` | `7409e0dc1aa5` | modified 1, modified 2, untracked 3 |
| `shop19_work/page_writeup/repo` | `0012b53999d7` | clean |
| `shop19_work/aov` | `74b015c13a0a` | untracked 7 |
| `shop19_work/money/build` | `94925a88a910` | clean |
| `shop19_work/voucher/build` | `69fce2567047` | clean |
| `shop19_work/build/clone` | `7be302b88a77` | clean |
| `shop19_work/run` | `654a76bc6841` | untracked 26 |
| `native_obs/campaign/wt` | `7b436e5f7c2e` | clean |
| `native_obs/final/wire2/wt` | `d1977ede0a8a` | clean |
| `shop18_work/tcheck` | `7802bed4a79a` | clean |
| `shop18_work/page_writeup` | `10481b98037c` | clean |
| `shop18_work/build` | `7a0a012a52e6` | untracked 1 |
| `shop18_work/run` | `e28c7ad3b688` | untracked 10 |
| `shop18_work/lsmoke` | `c6acb7622ced` | clean |
| `shop18_work/build3` | `5839082c8825` | clean |
| `shop18_work/build2` | `f73b5af89a42` | clean |
| `wt_launch` | `4bbcc8739744` | clean |
| `shop14_work/page_writeup` | `febe5b760a33` | modified 1 |
| `shop14_work/pre` | `43dee36678b7` | clean |
| `shop14_work/build` | `5aeca4904b1f` | modified 1, modified 1, untracked 4 |
| `shop17_work/page_writeup` | `5b2252d8d1e8` | clean |
| `shop17_work/dev` | `e8f987e35283` | untracked 1 |
| `shop17_work/build` | `e8a1196c65a0` | clean |
| `shop10_run` | `3a76505c43bf` | modified 1, modified 2, untracked 14 |
| `shop11_run` | `1c53de3a4568` | modified 1, modified 2, added 69, untracked 2 |
| `shop13_run` | `71d5766ad036` | untracked 14 |
| `shop21_work/build` | `a704b3c66eaa` | clean |
| `shop21_work/run` | `5e749023e4f7` | untracked 2 |
| `shop12_run` | `3f327d60bd0f` | modified 1, modified 2, untracked 30 |
| `shop20_work/coord` | `36ff68bc1a99` | untracked 6 |
| `shop20_work/board` | `c58f53c4f959` | clean |
| `shop20_work/page_writeup` | `c3020d5714e5` | clean |
| `shop20_work/build` | `ff4ebc4bc022` | clean |
| `shop20_work/run` | `06a89ec70693` | untracked 1 |
| `shop20_work/facts/build` | `e8533f3114f6` | modified 1, modified 2, untracked 3 |
| `shop20_work/facts/run` | `920ad7629199` | clean |
| `shop16_run` | `a5f5aefb772c` | untracked 2 |
| `shop17_run` | `a59515deb7f8` | untracked 4 |
| `shop15_run` | `836d1852c3be` | untracked 2 |
| `shop14_run` | `c21b8b99ae99` | untracked 2 |
| `shop16_work/page_writeup` | `21eaecd268a2` | modified 1 |
| `shop16_work/build` | `f0c75751a918` | clean |
| `shop11_work` | `a4fe6bf98b71` | untracked 3 |
| `shop11_work/page_writeup` | `9fb29bf9029b` | modified 1 |
| `shop07_work/freeze` | `12b99f461c00` | untracked 1 |
| `shop07_work/old` | `9edf123bf3f6` | untracked 1 |
| `shop07_work/dev` | `af4922bb2b31` | modified 1, modified 3, untracked 6 |
| `shop07_work/freeze2` | `84f460186229` | untracked 1 |
| `wt_shop04` | `d8f28cf2c0f4` | untracked 2 |
| `main` | `0684eaa5996d` | clean |
| `shop06_work/res` | `b40c4da3cb53` | untracked 3 |
| `shop06_work/clone_a690e6d` | `a690e6d783c1` | untracked 1 |
| `shop06_work/clone_d7b0e73` | `d7b0e731373a` | untracked 1 |
| `shop06_work/clone_53cce76` | `53cce76106a4` | untracked 1 |
| `shop06_work/clone_908bdf6` | `908bdf6f543a` | untracked 1 |
| `shop10_work/smoke/wt` | `5f9e46270929` | clean |
| `shop10_work/devFix` | `69dc70ced456` | clean |
| `shop10_work/idsmoke_r1/wt` | `f00997fa5581` | clean |
| `shop10_work/devB_base` | `c3ee2633d190` | clean |
| `shop10_work/devA` | `5f9e46270929` | clean |
| `shop10_work/smoke_r1/wt` | `f00997fa5581` | clean |
| `shop10_work/idsmoke/wt` | `921e91d82dd4` | clean |
| `shop10_work/page_writeup` | `7b011c6d6d82` | modified 1 |
| `shop10_work/module/wt` | `bab69602102d` | clean |
| `shop10_work/devB_idsmoke/wt` | `1940c35cabb7` | clean |
| `shop10_work/t2` | `1bbf7ce5fba4` | clean |
| `shop10_work/clean1/wt` | `1bbf7ce5fba4` | clean |
| `shop10_work/t3` | `686636c5cc05` | clean |
| `shop10_work/idsmoke_r2/wt` | `c9058b824e03` | clean |
| `shop10_work/devB` | `1940c35cabb7` | clean |
| `shop10_work/smoke2/wt` | `5f9e46270929` | clean |

## Appendix: bundle heads and reachability

C5; MB here is decimal file length from stat, not a claim of per-file du. The private/allocated bundle aggregate is in C3. Checked project bundles are superseded by the verified pushed history; the engine bundle remains a separate keep item.

| Bundle under ~/jru | MB | Head prefix | Evidence |
|---|---:|---|---|
| `shop18_build3.bundle` | 91.87 | `23f3861f` | pushed project history |
| `shop14_build.bundle` | 80.88 | `5aeca490` | pushed project history |
| `shop13.bundle` | 75.88 | `4ba22ae6` | pushed project history |
| `jru_shop03_launch.bundle` | 42.35 | `6164c51a` | pushed project history |
| `shop13_back.bundle` | 80.85 | `71d5766a` | pushed project history |
| `shop16_run.bundle` | 86.08 | `31ef3d67` | pushed project history |
| `shop12_check.bundle` | 69.53 | `793bf17e` | pushed project history |
| `shop16_back.bundle` | 87.56 | `a5f5aefb` | pushed project history |
| `shop11.bundle` | 67.29 | `1c53de3a` | pushed project history |
| `shop15_back.bundle` | 86.00 | `836d1852` | pushed project history |
| `shop15.bundle` | 82.81 | `bb6d80fd` | pushed project history |
| `shop18_build.bundle` | 4.39 | `e17b5728` | pushed project history |
| `shop07_launch.bundle` | 3.29 | `c65f1ac6` | pushed project history |
| `jru_fc_launch.bundle` | 42.29 | `7f178a60` | pushed project history |
| `shop10_freeze_3a76505.bundle` | 62.85 | `3a76505c` | pushed project history |
| `shop09.bundle` | 60.57 | `3528d5b3` | pushed project history |
| `shop17.bundle` | 87.59 | `a6939c62` | pushed project history |
| `shop05_s1.bundle` | 4.09 | `d7b0e731`, `d7b0e731` | pushed project history |
| `shop18_lsmoke_back.bundle` | 0.01 | `c6acb762` | pushed project history |
| `shop12.bundle` | 69.56 | `3f327d60` | pushed project history |
| `shop17_back.bundle` | 4.34 | `a59515de`, `a59515de` | pushed project history |
| `shop18_build2.bundle` | 0.00 | `58934364` | pushed project history |
| `shop10.bundle` | 62.72 | `921e91d8` | pushed project history |
| `shop05_frozen.bundle` | 0.04 | `370ac66f` | pushed project history |
| `shop17_run.bundle` | 87.64 | `08adcb13` | pushed project history |
| `shop18_build4.bundle` | 91.85 | `5839082c` | pushed project history |
| `shop18_back.bundle` | 0.05 | `7a0a012a` | pushed project history |
| `shop14.bundle` | 80.91 | `0154a4dc` | pushed project history |
| `shop18_lsmoke.bundle` | 91.83 | `24f11b40` | pushed project history |
| `shop18_run.bundle` | 91.82 | `fc5e7ded` | pushed project history |
| `shop14_back.bundle` | 2.15 | `c21b8b99` | pushed project history |
| `shop08_runs.bundle` | 3.50 | `b30a44ab` | pushed project history |
| `shop16.bundle` | 86.06 | `f0c75751` | pushed project history |
| `shop08.bundle` | 53.73 | `0e29d808` | pushed project history |
| `shop04.bundle` | 43.65 | `87ab6428` | pushed project history |
| `shop05_work/shop05.bundle` | 44.79 | `d24145f6` | pushed project history |
| `shop13_work/main.bundle` | 23.05 | `bd1a984a` | pushed project history |
| `shop12_work/main.bundle` | 23.05 | `17c33e34` | pushed project history |
| `shop08_work/s08_smoke.bundle` | 54.63 | `96f0c8fd` | pushed project history |
| `shop08_work/s08_module.bundle` | 54.25 | `5093ba58` | pushed project history |
| `shop08_work/s08_close.bundle` | 59.13 | `4bbcc873` | pushed project history |
| `shop08_work/s08_reg.bundle` | 54.04 | `c661ee42` | pushed project history |
| `shop08_work/s08_reg2.bundle` | 54.16 | `48d1d985` | pushed project history |
| `shop15_work/shop15_build.bundle` | 82.79 | `7409e0dc` | pushed project history |
| `shop15_work/main_writeup.bundle` | 23.06 | `159b2e50` | pushed project history |
| `shop19_work/run.bundle` | 138.21 | `2de0f487` | pushed project history |
| `shop19_work/build.bundle` | 138.19 | `d9f4c461` | pushed project history |
| `shop19_work/smoke_back.bundle` | 0.01 | `054fa5ca`, `054fa5ca` | pushed project history |
| `shop19_work/build2.bundle` | 138.20 | `7be302b8` | pushed project history |
| `shop19_work/aov.bundle` | 138.30 | `69fce256` | pushed project history |
| `shop19_work/page_writeup/main.bundle` | 23.72 | `e808fc8d` | pushed project history |
| `shop19_work/money/in4.bundle` | 138.22 | `0d2bb841` | pushed project history |
| `shop19_work/money/in2.bundle` | 138.15 | `665b412f` | pushed project history |
| `shop19_work/money/in5.bundle` | 138.21 | `e90e90f1` | pushed project history |
| `shop19_work/money/back.bundle` | 0.01 | `94925a88` | pushed project history |
| `shop19_work/money/in3.bundle` | 138.16 | `2f98a500` | pushed project history |
| `shop19_work/money/in.bundle` | 138.15 | `b56750d4` | pushed project history |
| `shop19_work/voucher/branch3.bundle` | 138.27 | `70d20eb8` | pushed project history |
| `shop19_work/voucher/branch.bundle` | 138.27 | `05ddfe36` | pushed project history |
| `shop19_work/voucher/branch2.bundle` | 138.27 | `b6199032` | pushed project history |
| `shop19_work/voucher/branch4.bundle` | 138.30 | `fa3454c4` | pushed project history |
| `shop19_work/voucher/back.bundle` | 138.28 | `d47437eb` | pushed project history |
| `native_obs/jd_cb107f4.bundle` | 13.91 | `cb107f4d` | KEEP: separate jackdaw history |
| `native_obs/campaign/jru.bundle` | 42.28 | `a862d00b` | pushed project history |
| `native_obs/final/wire2/nw.bundle` | 42.20 | `d1977ede` | pushed project history |
| `shop18_work/run.bundle` | 91.86 | `6bc61b86` | pushed project history |
| `shop18_work/tc.bundle` | 91.86 | `7802bed4` | pushed project history |
| `shop18_work/main_writeup.bundle` | 23.40 | `aaed119c` | pushed project history |
| `shop18_work/page_back18.bundle` | 23.71 | `10481b98` | pushed project history |
| `shop18_work/back.bundle` | 46.51 | `e28c7ad3` | pushed project history |
| `shop14_work/main_writeup.bundle` | 23.05 | `febe5b76` | pushed project history |
| `shop17_work/page_back17.bundle` | 23.39 | `5b2252d8` | pushed project history |
| `shop17_work/main_writeup.bundle` | 23.08 | `403ee315` | pushed project history |
| `shop17_work/shop17_build.bundle` | 87.63 | `e8a1196c` | pushed project history |
| `shop20_work/run.bundle` | 223.27 | `06a89ec7` | pushed project history |
| `shop20_work/shop20_facts_run.bundle` | 222.05 | `cf993c33` | pushed project history |
| `shop20_work/coord.bundle` | 223.27 | `9d4d3881` | pushed project history |
| `shop20_work/shop20_facts_base.bundle` | 222.02 | `e8533f31` | pushed project history |
| `shop20_work/page_writeup_main.bundle` | 24.04 | `67716093` | pushed project history |
| `shop20_work/board_bundle/shop20_board.bundle` | 223.44 | `01101adc` | pushed project history |
| `shop16_work/main_writeup.bundle` | 23.07 | `21eaecd2` | pushed project history |
| `shop11_work/page_writeup_main.bundle` | 23.03 | `9fb29bf9` | pushed project history |
| `shop07_work/shop07.bundle` | 3.39 | `af4922bb` | pushed project history |
| `shop07_work/shop07_freeze2.bundle` | 0.10 | `84f46018` | pushed project history |
| `shop07_work/shop07_freeze.bundle` | 0.09 | `12b99f46` | pushed project history |
| `shop06_work/shop06_runs.bundle` | 0.17 | `9edf123b` | pushed project history |
| `shop06_work/shop06.bundle` | 3.51 | `b40c4da3` | pushed project history |
| `shop10_work/r4.bundle` | 62.27 | `c9058b82` | pushed project history |
| `shop10_work/shop10A.bundle` | 62.26 | `5f9e4627` | pushed project history |
| `shop10_work/shop10C.bundle` | 62.20 | `06564a8e` | pushed project history |
| `shop10_work/main_base.bundle` | 23.01 | `0979dd3a` | pushed project history |
| `shop10_work/r2.bundle` | 62.30 | `1bbf7ce5` | pushed project history |
| `shop10_work/idsmoke.bundle` | 62.72 | `921e91d8` | pushed project history |
| `shop10_work/shop10B.bundle` | 62.70 | `1940c35c` | pushed project history |
| `shop10_work/r3.bundle` | 62.24 | `686636c5` | pushed project history |
| `shop10_work/main_fix.bundle` | 0.00 | `7b011c6d` | pushed project history |
| `shop10_work/main_edit.bundle` | 0.01 | `aecd92e6` | pushed project history |
| `shop10_work/shop10F.bundle` | 62.68 | `69dc70ce` | pushed project history |
| `shop10_work/r1.bundle` | 62.76 | `f00997fa` | pushed project history |

## Top 5 actions

These are **future proposals only**. Figures are current private-byte estimates, before saving any unique source leftovers elsewhere. Actions 1–4 target disjoint paths as defined here, and action 5 is outside jru; shared-block changes can make later measured savings differ. They are not an authorization to clean production or scratch folders.

1. **Retire completed shop10–20 scratch after reconciling unique edits — approximately 78.8 GB saved.** Scope: shop10_work–shop20_work, **excluding** shop10_work/module; shop18_work/{run,facts}; shop19_work/{run,aov,money}; shop20_work/{run,games_951000,facts}. This is 80.406 GB allocated and 78.828 GB currently private by C3 subtraction. Preserve cited smoke references and unreconciled source first. Do not include shop21. Risk: losing untracked code or unique diagnostics if the reconciliation is skipped.
2. **Consolidate repeated data in the 12 retained production folders — approximately 25.7 GB candidate savings.** C7 found 25.675 GB private matching main by size/fingerprint. Full comparison of the narrowed large-file list is still required. Preserve unmatched/changed rows and all unique raw output. Risk: a sampled match is not full equality; deleting whole data directories would be unsafe.
3. **Retire generated targets outside action 1 — approximately 9.0 GB saved.** C4 private total 9.013 GB: native_obs targets, wt_sapi/{src_ctl,src_dev,src_patched}/target, upstream_jackdaw/jackdaw/target and shop10_work/module/target. Preserve frozen wheels/installed modules and source first. Risk: future rebuild time and loss of an exact build binary if its durable wheel was not retained.
4. **Remove the 35 superseded root transfer bundles — approximately 1.9 GB saved.** C8 du = 1.886 GB, private per C3; all heads verified pushed by C5. Nested project bundles add further opportunities, but many overlap action 1 and are not counted again here. Keep native_obs/jd_cb107f4.bundle. Risk: losing convenient offline transfer copies; GitHub is not a backup for ignored models/evidence.
5. **Trim the global uv cache after production — approximately 1.5 GB immediate savings.** C4 measured 1.538 GB private versus 8.791 GB du. Preserve required pinned wheels/source archives and leave all active venvs intact. Risk: future downloads/rebuilds and disappearance of an otherwise unavailable wheel if it was kept only in cache.

