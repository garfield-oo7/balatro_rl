# Disk review C: git, GitHub, and how experiments create files

Measured on the Mac on **17 November 2026, about 01:20 SGT**. Scope: repository history and the process that creates artifacts. This report is the only file written. No training, evaluation, process control, cleanup, git maintenance, fetch, or remote mutation was performed. Heavy scans ran under `nice -n 19`, with sequential git subprocesses and single-threaded Python. The running shop21 Stage B job and its directory were not inspected.

**Git history is small enough to leave alone. The larger opportunities are redundant evaluation checkpoints, retained training checkpoints, plain-text board CSVs, and transfer bundles.** The checked-out tracked files occupy 3.88 GB logically; `.git` occupies about 0.247 GB according to `du`. A 20–30 GB working-folder budget is therefore compatible with keeping the repository and its history, provided run artifacts and retired job copies have a retention policy. This scope does not measure the entire working-folder total. [M1, M2]

## How to read the measurements

- **GB means 1,000,000,000 bytes; MB means 1,000,000 bytes.** Git's own MiB output is preserved where quoted.
- A file's **logical size** is its byte length, measured with git object sizes or `Path.stat().st_size`. It is not necessarily the number of physical SSD bytes that deleting it would release.
- APFS `cp -c` copies can share storage until changed. Adding their logical sizes can substantially overstate physical usage and reclaimable space. Savings below are logical candidate savings, with estimates and conditions stated explicitly.
- A git **blob** is one stored file content. Identical contents at several paths share a blob. Changed content creates a new blob, although git can store only the difference from another version. History-directory attribution below uses the path emitted by `rev-list`; shared content may have other paths too.
- Evidence labels M1–M7 refer to the commands and aggregation methods at the end. Nested categories overlap: do not add all table rows.

## Largest measured categories

| Category, biggest first | Measured bytes / size | What the number includes | Evidence |
|---|---:|---|---|
| Per-game evaluation checkpoint JSONL, closed shop18–shop20 jobs | 5,691,770,850 = **5.69 GB** | Files under each finished panel's `ckpt/`; overlaps in content with the next row | M4 |
| Completed `results.json`, same jobs | 5,604,348,887 = **5.60 GB** | Five finished result files, independent file lengths | M4 |
| Training checkpoint ZIPs, shop18 and shop19 production roots | 4,011,917,834 = **4.01 GB** | 540 ZIPs from 27 trained copies; excludes finals | M4, M5 |
| Current branch's tracked `data/` | 3,759,380,672 = **3.76 GB** | CSVs, compressed CSVs, shared tables and other committed data | M2 |
| Current plain `blinds.csv` files, within tracked data | 2,709,664,039 = **2.71 GB** | 157 files, principally repeated JSON board descriptions | M2 |
| Top-level `~/jru/*.bundle` | 1,886,011,551 = **1.89 GB** | 35 transfer bundles; nested bundles not included | M4 |
| Local `.git` allocated space | 241,212 KiB = **0.247 GB** | `du -sk .git`; all local refs together | M1 |
| Current tracked `notes/` | 95,836,098 = **0.096 GB** | Includes detailed diagnostic outputs, beyond prose | M2 |
| Teacher labels in `shop18_work/run/runs` | 23,053,570 = **0.023 GB** | Files classified by a `labels` path component | M4 |
| Current tracked `site/` | 2,971,937 = **0.003 GB** | Seven files, including dashboard and notebook | M2 |

The closed-job evaluation split is worth retaining as the concrete example:

| Closed job and raw-output location | `results.json` bytes | `ckpt/*.jsonl` bytes | Evidence |
|---|---:|---:|---|
| `~/jru/shop19_work/run/notes/decisions/rust_port/shop19/results/out/` | 3,081,355,385 | 3,126,966,881 | M4 |
| `~/jru/shop18_work/run/out/` | 2,059,373,981 | 2,090,569,552 | M4 |
| `~/jru/shop20_work/games_951000/` | 463,619,521 | 474,234,417 | M4 |

These are two representations of much of the same evidence, rather than two independent sets of games. The code-level reason is explained below. The JSONL files also contain per-game identity and timing metadata, so they are not byte-identical copies of `results.json`.

## GitHub and the two branches

`gh api repos/garfield-oo7/balatro_rl --jq .size` returned **235176 KB**, roughly 0.24 GB. Local `git count-objects -vH` returned **231.32 MiB in two packs**, **2.64 MiB loose**, 17,473 packed objects, 162 loose objects, and zero reported garbage. The GitHub value is a repository-level API statistic, not the size of a checkout or a per-branch bill. [M1]

There is no local branch named `main` in this checkout. Its available reference is `origin/main`; no fetch was performed, so all remote-tracking comparisons describe the refs already on this Mac. [M1]

| Reference | Tip at inspection | Tracked files at tip | Logical tip size | Reachable historical blob contents, before compression |
|---|---|---:|---:|---:|
| `jackdaw-rust-upgrade` | `0684eaa5` | 6,086 | 3,876,320,618 bytes | 4,381,172,593 bytes |
| `origin/main` | `69f01cce` | 1,045 | 120,391,323 bytes | 546,155,617 bytes |
| `origin/backup-2026-11-08` | `ee4a5dd9` | 1,315 | 191,049,012 bytes | 508,520,575 bytes |

Evidence: M1, M2. The histories share objects; these branch totals cannot be added. Across **all** refs there are 8,461 distinct blobs with **4,556,659,293 logical bytes**, represented by **243,193,760 bytes of object records**. The latter excludes pack indexes, trees, commits and other `.git` overhead, and depends on today's compression/delta layout. Neither number is an additional disk-use category. [M2]

### Which contents dominate history?

| Extension | Distinct blobs | Logical historical bytes | Stored object-record bytes | Evidence |
|---|---:|---:|---:|---|
| `.csv` | 2,230 | 3,915,861,633 | 147,208,568 | M2 |
| `.html` | 199 | 189,376,837 | 2,916,329 | M2 |
| `.tsv` | 921 | 138,433,058 | 2,483,742 | M2 |
| `.gz` | 246 | 76,182,022 | 70,517,734 | M2 |
| `.log` | 334 | 73,242,145 | 5,628,584 | M2 |
| `.jsonl` | 72 | 70,355,859 | 5,014,904 | M2 |
| `.json` | 893 | 39,662,440 | 2,083,890 | M2 |

By directory, `data/jackdaw_0.2.3` accounts for **3,016,125,066 logical historical bytes** and **69,495,610 stored object-record bytes**. `notes/decisions` accounts for **278,704,092 logical bytes** and **25,297,587 stored bytes**. Compressed fresh-block exports are another important contributor: `data/shop19_fresh950000` contributes **54,549,722 stored bytes**, and `data/shop18_fresh920000` contributes **37,893,500 stored bytes**. These are grouped distinct-blob measurements, not current-directory sizes. [M2]

The largest individual uncompressed blobs are ordinary project data:

| Blob / path | Logical bytes | Stored object-record bytes | Status at current HEAD | Evidence |
|---|---:|---:|---|---|
| `ec9eb902`, `data/training_curves.csv` | 27,212,533 | 4,314,953 | Current | M2 |
| `35d0a8b9`, older `data/training_curves.csv` | 25,748,288 | 1,245 | Superseded version | M2 |
| `7ffccc0c`, older `data/training_curves.csv` | 23,826,158 | 1,938 | Superseded version | M2 |
| `a060eddc`, `.../shop19rc_s2+ov2+shopAO/blinds.csv` | 18,629,070 | 44,805 | Current | M2 |
| `8b5e5b94`, `.../shop19fb_s1+ov2+shopAO/blinds.csv` | 18,393,211 | 41,998 | Current | M2 |

The small stored sizes of some older versions are git deltas, not evidence that their contents are absent. Sorted by stored size instead, the current training-curves blob leads, followed by fresh shop18 `blinds.csv.gz` blobs around **1.91–2.04 MB each**. Gzip helps the checkout enormously, but its already-compressed content offers git less opportunity to share differences. [M2]

### Rebuilt files and deleted files

| Repeated path | Distinct historical contents | Sum of logical versions | Sum of stored object records | Current bytes | Evidence |
|---|---:|---:|---:|---:|---|
| `data/training_curves.csv` | 17 | 210,412,344 | 4,323,602 | 27,212,533 | M2 |
| `site/results_dashboard.html` | 69 | 157,862,869 | 2,387,987 | 2,514,466 | M2 |
| `notes/decisions/jackdaw_rust_upgrade_campaign.tsv` | 605 | 128,335,800 | 2,177,291 | 437,102 | M2 |
| `site/lab_notebook.html` | 113 | 31,031,882 | 462,524 | 297,905 | M2 |
| `data/jackdaw_0.2.3/per_seed.csv` | 23 | 22,250,369 | 265,118 | 2,328,080 | M2 |

Each changed dashboard rebuild creates a new blob because the builder embeds its data and date. An identical rebuild can reuse the same blob. Git is handling these repeated text files efficiently: removing dashboard history would save only a small fraction of a GB. Code: [builder data embedding](/Users/garfield007/jru/main/scripts/build_results_page.py:215), [write](/Users/garfield007/jru/main/scripts/build_results_page.py:240).

There are actual add-then-delete examples:

- `notes/decisions/rust_port/stage0/vii/out/py_greedy-discard.json`: added `fabd3508`, modified `0e374fcd`, deleted `b2419edc`, on 9 November. Its largest retained version is **2,439,456 logical bytes / 229,663 stored bytes**. [M2, M6]
- `notes/decisions/rust_port/stage0/vi/out/probe.jsonl.gz`: added `4cc6ef87`, deleted `8112efe3`, also on 9 November. It retains **2,189,180 logical bytes / 1,598,195 stored bytes**. [M2, M6]

Across current-branch history, blobs whose emitted paths are absent at HEAD total **28,552,058 logical bytes / 2,327,964 stored bytes**, in 61 blobs. This is a path-based approximation, including versions and possible renamed/shared contents, not an exact removable-pack-size calculation. Across all refs the corresponding total is larger, mainly because backup-branch logs are absent from the current branch. Those logs were not necessarily deleted from their own branch. [M2]

**Rewriting history is not worth it here.** The entire measured `.git` is about 0.247 GB; the specific deleted-path burden above is about 0.0023 GB of stored records. Rewriting would change commit IDs cited by manifests, frozen plans and bundles, and require coordinating every machine and retained checkout. Deleting a branch or current file alone would not guarantee that GitHub or other clones release the old objects. [M1, M2]

### Did ignored artifacts enter git?

Yes, logs and a little bytecode did. No model ZIPs, bundles, virtual-environment trees, Torch weight files or wheel files were found in the reachable history scan. This statement covers the refs on this Mac, not unknown unreachable objects or unfetched branches. [M2]

- Current HEAD tracks **173 files under `logs/`, 6,263,417 bytes**; this includes analysis scripts and JSON evidence as well as logs. Across HEAD, **114 `.log` files total 4,170,294 bytes**. Ignore rules do not stop updates to files already tracked. [M2]
- `ee4a5dd9` explicitly says “Backup of logs (logs/ and root *.log) from lostcase, 2026-11-08.” The backup ref has **265 blobs / 70,656,241 logical bytes / 5,451,503 stored bytes** not reachable from either current branch or `origin/main`. This was an intentional backup commit, rather than proof of accidental training-model leakage. [M2, M6]
- Two historical files under `logs/__pycache__/` total **19,133 bytes**. They are not at current HEAD; the deletion query found no deletion commit for them. Their presence in another branch must not be described as “added and later deleted.” [M2, M6]
- `tests/fixtures/discard_menu.pkl`, **1,320,944 bytes**, is an intentional test fixture, not a trained model. [M2]

[Root `.gitignore`](/Users/garfield007/jru/main/.gitignore:1) covers `.balatro/`, `runs/`, `logs/`, `tb/`, `.claude/`, bytecode, `*.log`, native build output and native dependencies. `git check-ignore -v --no-index` confirmed those rules. It does **not** cover generic `venv/`, `.venv/`, stray `.zip` or `.bundle` files. Bundles currently outside the repository are outside its protection altogether. Avoid broad CSV/JSON ignores: those formats carry the project's evidence. [M6]

## Growth during the last fortnight

Window used: **3 November 00:00 SGT through inspection on 17 November**, with an upper query bound of 17 November 23:59:59 SGT. `git log --stat` found **1,099 commits** on the current branch and **134** on `origin/main`. `--numstat` found **5,339 touched paths** on the current branch, including 3,741 changes to decision-trail files, 2,614 changes to data files and seven changes to site files. A file can change several times; these are not counts of new files. [M3]

Compared with the current branch's last pre-window ancestor `56acdd48`, newly reachable distinct blob contents total **3,962,005,034 logical bytes**. In today's object layout those blobs occupy **214,963,575 object-record bytes**. This is not a before-and-after measurement of `.git` growth: later packing can change how old and new objects are represented. [M3]

| New historical contents in the window | Logical bytes | Today's stored object-record bytes | Evidence |
|---|---:|---:|---|
| `data/` | 3,655,021,011 | 187,488,349 | M3 |
| `notes/decisions/` | 270,345,994 | 24,582,441 | M3 |
| Other paths | 27,950,636 | 2,592,231 | M3 |
| `site/` | 8,687,393 | 300,554 | M3 |

For a practical campaign budget, current artifacts associated with shop18 total **579,282,767 data bytes** and about **1.35 MB of named notes**; shop19, **1,003,888,125 data bytes** and about **1.18 MB of notes**; shop20, **54,083,245 data bytes** and about **1.95 MB of notes**. These are present-day footprints of paths naming those experiments, excluding shared tables and page updates, not exact commit-time increments. Model-family prefixes can also include later re-evaluations, so they are a planning proxy. [M3]

Shop18 and shop19 also produced the measured raw-output and checkpoint sizes in the opening tables. Prose and reviews are small beside the raw streams. “One experiment” has no fixed disk cost: the number of trained copies, arms and deals matters. For example, shop18 launches nine trained copies and evaluates both a large fresh block and the fixed panel; shop19 trains eighteen copies. See [shop18 waves and evaluation blocks](/Users/garfield007/jru/main/notes/decisions/rust_port/shop18/results/pipeline.sh:32) and [shop19 arm/copy definitions](/Users/garfield007/jru/main/scripts/shop19_mac_lanes.sh:125).

## How the code creates repeated data

| Stage | What gets written and why | Exact place |
|---|---|---|
| PPO training | A model ZIP roughly every 50,000 environment steps, without automatic expiry. Warm starts also write milestone health sidecars, and sometimes Spectral-layer sidecars. These allow recovery and stop-rule checks. | [milestone interval](/Users/garfield007/jru/main/scripts/train_ppo_baseline.py:262), [save](/Users/garfield007/jru/main/scripts/train_ppo_baseline.py:295), [callback selection](/Users/garfield007/jru/main/scripts/train_ppo_baseline.py:799) |
| Training completion | `final.zip`, manifest, TensorBoard events; optional `teacher.jsonl`, dead-end JSONL and deal-name logs. A final is another model save, rather than a link to a checkpoint. | [manifest](/Users/garfield007/jru/main/scripts/train_ppo_baseline.py:730), [TensorBoard](/Users/garfield007/jru/main/scripts/train_ppo_baseline.py:772), [teacher](/Users/garfield007/jru/main/scripts/train_ppo_baseline.py:777), [diagnostics and final](/Users/garfield007/jru/main/scripts/train_ppo_baseline.py:793) |
| Resumable panel | Each completed game is appended to `ckpt/<agent>_<arm>[_part...].jsonl`, with identity, thresholds, per-game result and recorder streams. Recovery skips those games. Identity is repeated on each line. | [cache and resume](/Users/garfield007/jru/main/scripts/rust_shop_panel.py:249), [append](/Users/garfield007/jru/main/scripts/rust_shop_panel.py:324) |
| Panel completion | Merges the same game rows and streams into `results.json`. JSONL checkpoints remain on disk. This is the main avoidable duplication after successful close-out. | [merge and output](/Users/garfield007/jru/main/scripts/rust_shop_panel.py:619) |
| Recorded evidence | Exports streams again as `events.csv`, `hand_events.csv`, `runs.csv`, `visits.csv`, `blinds.csv`, `hands.csv`, `game_end.csv`, arm-specific logs and identity JSON. Also merges summary, histogram and per-game rows into shared CSVs. | [export loop](/Users/garfield007/jru/main/scripts/rust_shop_panel.py:467), [summary merges](/Users/garfield007/jru/main/scripts/rust_shop_panel.py:508) |
| Board recorder | Each blind includes an entry and end joker board, each containing full joker ability objects. The same largely unchanged board recurs across blinds and in final-state records. Valuable for diagnosis, but verbose. | [schema](/Users/garfield007/jru/main/scripts/blind_recorder.py:43), [board contents](/Users/garfield007/jru/main/scripts/blind_recorder.py:59) |
| Teacher collection | One compressed `.npz` plus JSON metadata per game, with observations, masks and lookahead labels. Digests and training manifests refer to these. | [label format](/Users/garfield007/jru/main/scripts/lh_teacher.py:4), [save](/Users/garfield007/jru/main/scripts/lh_teacher.py:85) |
| Failure capture | One JSON capture per failure under `logs/crash_capture/` by default, with no retention limit. These may contain uniquely useful reproductions. | [destination](/Users/garfield007/jru/main/scripts/crash_capture.py:52), [write](/Users/garfield007/jru/main/scripts/crash_capture.py:60) |
| Training curves and results page | Curve exporter rewrites one growing CSV, replacing rows for selected runs. Dashboard reads three metrics, embeds data in HTML, then rewrites the page. These duplicate selected TensorBoard information, with a useful published view. | [curve export](/Users/garfield007/jru/main/scripts/export_tb_curves.py:53), [rewrite](/Users/garfield007/jru/main/scripts/export_tb_curves.py:69), [page](/Users/garfield007/jru/main/scripts/build_results_page.py:212) |
| Facts/readouts | shop20 already has a slim deterministic gzip export: scalar blind fields, LH decisions and scalar game rows. It intentionally omits boards, so it cannot replace the full board evidence for every analysis. | [slim export](/Users/garfield007/jru/main/scripts/shop20_facts.py:728) |

The older Python `scripted_shop.py` also writes both checkpoint JSONL and a merged `results.json`: [checkpoint](/Users/garfield007/jru/main/scripts/scripted_shop.py:800), [merged result](/Users/garfield007/jru/main/scripts/scripted_shop.py:1166). It needs the same eventual retention treatment.

In the two closed training campaigns, each additional million steps produced **20 checkpoint ZIPs per trained copy**. Across 27 copies, the average checkpoint is about **7.43 MB**. A six-copy campaign therefore produces about **0.89 GB of checkpoint ZIPs alone**, inferred from these measured runs, before finals, evaluations, copies or exports. [M4, M5]

### Why copies survive

The general protocol mandates checkpoints for recovery, retaining stopped folders, per-game panel outputs, committed records and independent reviews, but has **no storage close-out or expiry step**. See [launch](/Users/garfield007/jru/main/notes/campaign_protocol.md:23), [stopped runs](/Users/garfield007/jru/main/notes/campaign_protocol.md:37), [recovery](/Users/garfield007/jru/main/notes/campaign_protocol.md:44), [close-out](/Users/garfield007/jru/main/notes/campaign_protocol.md:63).

The current Mac instructions add APFS `cp -c` job copies, external raw outputs, and copying model finals plus manifests into later jobs. They explicitly say **no bundles now** and **no cleanup of `~/jru`**. Several retired production locations are explicitly marked “keep, read-only.” Those instructions remain in force; the recommendations here do not authorize removing them. See [current Mac rules](/Users/garfield007/jru/main/notes/decisions/handoff.md:30), [shop20 preservation](/Users/garfield007/jru/main/notes/decisions/handoff.md:104), [shop19 preservation](/Users/garfield007/jru/main/notes/decisions/handoff.md:152), [shop18 preservation](/Users/garfield007/jru/main/notes/decisions/handoff.md:200).

The Mac directories contain more than one working source copy per experiment. A shallow metadata scan found **eight** direct source-copy children under `shop18_work`, **two** under `shop19_work`, and **five** under `shop20_work`; fourteen have `.git`, one is an archive-style source copy. This does not mean fifteen independent physical copies of every byte: APFS sharing and differing contents matter. `git worktree list --porcelain` in main lists only main; the listed scratch copies are not registered worktrees of this repository. [M5, M6]

The scripts make model copying concrete: shop19 copies three shop13c and six shop18 comparator finals and manifests [here](/Users/garfield007/jru/main/notes/decisions/rust_port/shop19/results/pipeline.sh:29); shop21 copies three shop13c finals and manifests [here](/Users/garfield007/jru/main/notes/decisions/rust_port/shop21/results/pipeline.sh:43). Hashing 39 finals across the closed shop18–shop20 production roots found 30 distinct contents and **66,863,999 bytes of extra identical finals**. Different training-seed models are not duplicates and should not be discarded for having the same recipe. [M5]

The older transfer pattern also left bundles. A bundle can contain much of the same git history as another bundle, but its name and size do not prove that all of its commits exist on GitHub. The report has not verified every bundle tip. The current handoff's ban on new bundles already addresses future accumulation.

Finally, [sync_machines.sh](/Users/garfield007/jru/main/scripts/sync_machines.sh:31) copies **all of `runs/`, `logs/`, and skills**, not just required models. Its `--update` and no-delete behavior intentionally retain receiving-side files. Consequently, deleting a file on one machine would not remove the other copy, and a later broad pull could bring an old artifact back. This is an accumulation mechanism, not a reason to add `--delete` to an unreviewed sync.

## What should stay, and what can be regenerated?

**Keep durable evidence:** source commits; pre-registrations and amendments; deal reservations; validity/verdict outputs; data rows and schemas; model/engine hashes; manifests and recoveries; distinct finals used for published results or future controls; stop/gate readouts; irreplaceable bug captures; and one complete, verified raw representation for each accepted measurement. Keep label/bank inputs used by any continuing training or retained teacher recipe, or put their exact hashed contents in an archive with an index.

**Keep while active:** the job directory, all needed recovery checkpoints, per-game JSONL, frozen code/model inputs, and live logs. The production job remains untouched. Old checkpoints may still be used by a published comparison: [the evaluator registry](/Users/garfield007/jru/main/scripts/reevaluate.py:46) explicitly references historical intermediate checkpoints. A global “delete all ckpt folders” rule would break reproducibility.

**Candidates after verified close-out and an owner-approved retention change:**

1. The redundant panel JSONL can be retired once `results.json`, identity, expected deal coverage, stream counts, validity outputs and exports have been checked and preserved. Retain checkpoint-only timing or incident information if it matters. This removes panel resume capability from that representation; do not treat an exported summary CSV alone as a complete substitute.
2. Most intermediate training ZIPs can be retired once the final, pinned evaluation milestones, gate evidence and any resumed-from checkpoint are preserved. Health JSON/layer sidecars are small; keep them with their retained models and gate record. Current lane code checks checkpoint files and sidecars: [rollout checks](/Users/garfield007/jru/main/scripts/shop19_mac_lanes.sh:213), [health sidecar reader](/Users/garfield007/jru/main/scripts/shop02_checks.py:197). Pruning requires an explicit retired state so rerunning an old lane does not silently imply the original files still exist.
3. Full CSV evidence can be compressed losslessly. Do not drop board columns merely to match the slim facts export: the board analysis uses them. Readers must first support compressed paths.
4. Published HTML is rebuildable from the matching committed source and data. Removing its present-day copies offers little benefit; moving deployment output out of git is optional housekeeping, not the main storage fix.
5. Bundles and retired source copies can be removed or archived only after verifying that their unique commits and unique outputs have another durable home. Keep an inventory mapping the old path to hashes and archive locations. Do not discard unpublished work based on a filename.

“Regenerate” here means offline export from preserved raw evidence where possible. Current `rust_shop_panel.py --record-from` supports recording from a validated finished results file [without playing games](/Users/garfield007/jru/main/scripts/rust_shop_panel.py:601). Recreating trained model weights or replaying a panel is costly and is not a sensible default backup policy. Reconstructing a merged result from JSONL would need an explicit offline reducer; the ordinary panel launcher can execute missing games, so it is unsuitable as a cleanup verification command.

## Concrete future changes

These are recommendations for a later approved implementation, not changes made by this review.

1. **Add a retention manifest to campaign close-out.** At [protocol step 7](/Users/garfield007/jru/main/notes/campaign_protocol.md:63), list source head, input/final hashes, raw archive, required intermediate checkpoints, exported evidence, copy locations and a retired/active marker. Add a proposed storage budget at [pre-registration](/Users/garfield007/jru/main/notes/campaign_protocol.md:17): trained copies × checkpoint policy, evaluation games × recorder output, and number of source copies. Require an inventory before launch and close-out, using metadata rather than repeated games. Set the working-set target to 20 GB with a 30 GB ceiling, subject to the owner's chosen boundary and archive destination.
2. **Keep 50k recovery saves, limit permanent retention.** At [milestone save](/Users/garfield007/jru/main/scripts/train_ppo_baseline.py:295) and [fallback callback](/Users/garfield007/jru/main/scripts/train_ppo_baseline.py:799), introduce an opt-in retention policy. During a run retain the latest two completed recovery saves plus every pinned gate/evaluation checkpoint and matching sidecars. Only expire an older recovery save after the replacement is complete. After close-out, retain explicitly named milestones and the final. Do not alter an already frozen experiment's required evidence. On the measured completed 1M runs, keeping four 250k milestones rather than all twenty 50k ZIPs would reduce 540 ZIPs to 108, saving **3,209,559,342 logical bytes**; this is a measured selection scenario, conditional on reference/gate checks. [M5]
3. **Add an offline panel finalizer, rather than retaining both full raw formats forever.** Place it beside [merged-result output](/Users/garfield007/jru/main/scripts/rust_shop_panel.py:623). It should verify game IDs/counts, identities, recorder streams and file hashes, then emit a close-out manifest identifying the canonical raw result and the now-redundant JSONL. Keep deletion separate from finalization and disabled until explicitly authorized. A frozen job's raw-result bytes and hash must remain unchanged.
4. **Write large CSV streams as deterministic gzip and teach readers to open either form.** Change [the shared CSV writer](/Users/garfield007/jru/main/scripts/rust_shop_panel.py:431), especially the [blind stream export](/Users/garfield007/jru/main/scripts/rust_shop_panel.py:474). Reuse `mtime=0, filename=""` from [shop20's exporter](/Users/garfield007/jru/main/scripts/shop20_facts.py:744), but retain full columns. [shop20_board_facts.py](/Users/garfield007/jru/main/scripts/shop20_board_facts.py:90) already supports gzip; [shop20_facts.py's readers](/Users/garfield007/jru/main/scripts/shop20_facts.py:140) also need review before changing shared output paths. Two in-memory compression-count probes, with no output file created, reduced **36,843,173 input bytes to 771,276 gzip bytes**. Extrapolating that measured ratio to all current plain blind CSVs gives **about 2.65 GB saved in one checkout**; this is an estimate, not a guarantee or a measured physical saving. Historical plain blobs stay in git. [M7]
5. **Prepare small job inputs and sync a manifest.** Replace the broad artifact selection at [sync_machines.sh:33](/Users/garfield007/jru/main/scripts/sync_machines.sh:33) with an optional allowlisted set of required finals, manifests, labels/banks and active recovery files. Keep the existing dry-run default and do not introduce blanket deletion. For new job preparation, archive/export only the frozen source tree and copy the required inputs with `cp -c` where suitable; continue the owner's copy-not-link rule. Avoid inheriting every old `data/`, output directory and `.git` into a scratch job. Current [handoff copy instructions](/Users/garfield007/jru/main/notes/decisions/handoff.md:30) need the corresponding explicit amendment. Do not change the active shop21 copy.
6. **Close the ignore-rule gaps without hiding evidence.** At [.gitignore](/Users/garfield007/jru/main/.gitignore:1), add the actual generic environment/scratch/archive paths chosen for future work. Keep large model files inside `runs/`. Review staged files for ignored paths and unexpectedly large blobs before committing; use an explicit fixture/evidence exception rather than force-adding an entire logs tree. Moving existing tracked diagnostic scripts to a deliberate source/evidence directory is a future migration, with path references preserved.
7. **Keep page and curve optimization proportional.** At [export_tb_curves.py:69](/Users/garfield007/jru/main/scripts/export_tb_curves.py:69), per-run exports would avoid repeatedly rewriting the growing combined CSV; at [build_results_page.py:223](/Users/garfield007/jru/main/scripts/build_results_page.py:223), chart-only downsampling could keep page payloads bounded without discarding raw evidence. These are lower priority than run retention. The report does not propose weakening the after-every-experiment publication requirement.

## Measurement record

All commands ran from `/Users/garfield007/jru/main` unless paths say otherwise. Commands here are evidence, not cleanup instructions. Python heredocs imported only the standard library, did not import the project or run games, and did not create cache/output files.

**M1 — repository and branch inventory.**

```sh
gh api repos/garfield-oo7/balatro_rl --jq .size
git count-objects -vH
git branch -avv
nice -n 19 du -sk .git
git rev-parse --git-dir --git-common-dir
git log -1 --format='%H %aI %s'
```

**M2 — all reachable historical blobs and tip trees.** Run via `nice -n 19 /usr/bin/python3 -` with subprocesses executed sequentially:

```python
rev = subprocess.check_output(['git', 'rev-list', '--objects', '--all'])
raw = subprocess.check_output([
    'git', 'cat-file',
    '--batch-check=%(objecttype) %(objectname) %(objectsize) %(objectsize:disk) %(rest)'
], input=rev)
# Split each line into type, oid, logical bytes, disk bytes, path.
# Keep blobs; sort by logical or disk bytes; sum by suffix, path and directory.
# OIDs are already unique in rev-list --objects output.
```

This is the requested `rev-list | cat-file --batch-check` measurement split into sequential subprocesses to limit concurrent work and avoid a sort spilling temporary files. Tip totals used `git ls-tree -r -l HEAD`, and the same command for `origin/main` and `origin/backup-2026-11-08`, summing blob-size fields. Branch-history totals used `git rev-list --objects REF` to select OIDs from the measured blob table. Deleted-path totals tested emitted paths against the HEAD tree; explicit deletion histories were checked separately in M6.

**M3 — fortnight/campaign aggregation.** Commands executed for both `origin/main` and `jackdaw-rust-upgrade`:

```sh
git log REF --since='2026-11-03T00:00:00+08:00' --until='2026-11-17T23:59:59+08:00' --stat --format=COMMIT:%h
git log REF --since='2026-11-03T00:00:00+08:00' --until='2026-11-17T23:59:59+08:00' --numstat --format=
git rev-list -1 --before='2026-11-03T00:00:00+08:00' jackdaw-rust-upgrade
git rev-list --objects 56acdd486a54dfaf2bb2914a71134a9a0a942506
git rev-list --objects jackdaw-rust-upgrade
```

The Python driver counted `COMMIT:` markers, grouped numstat rows and distinct paths, and subtracted pre-window OIDs before joining to M2. Current campaign footprints summed `git ls-tree` sizes for paths matching `(^|/)shopNN(?![0-9])`, grouped by top directory; they are deliberately labeled as a proxy.

**M4 — targeted file metadata, no active-job traversal.** Command: `nice -n 19 /usr/bin/python3 -u -` using `os.walk(..., followlinks=False)` and `Path.stat().st_size`, skipping symlink files. Roots scanned:

```text
/Users/garfield007/jru/shop18_work/run/runs
/Users/garfield007/jru/shop19_work/run/runs
/Users/garfield007/jru/shop20_work/run/runs
/Users/garfield007/jru/shop18_work/run/out
/Users/garfield007/jru/shop19_work/run/notes/decisions/rust_port/shop19/results/out
/Users/garfield007/jru/shop20_work/games_951000
```

Run categories used `final.zip`, `.zip` with parent `ckpt`, a `tb` path component, and a label path; raw-panel categories used filename `results.json` or `.jsonl` beneath `ckpt`. The earlier probe of `shop18_work/run/notes/.../out` found only readouts; the actual raw outputs were measured at `run/out`, as the pipeline's `O=out` specifies. Top-level bundles used `Path('/Users/garfield007/jru').iterdir()`, selecting regular files with suffix `.bundle`, and summed their lengths. `main/runs` was also tested and was absent; no claim about its size is inferred.

**M5 — retention scenario, copy inventory and final hashes.** Command: `nice -n 19 /usr/bin/python3 -u -`. For each `**/ckpt` in the shop18/shop19 run roots, sort `ppo_*_steps.zip` by the numeric step counter; all 27 directories had 20 ZIPs. Sum all lengths and the lengths of `paths[4::5]` (the four 250k milestones of each 1M continuation). The result was 4,011,917,834 bytes total, 802,358,492 kept, and 3,209,559,342 candidate bytes. This models a policy, not authorization to prune or a completed dependency audit.

Copy inventory used each closed `shopNN_work` directory's direct children containing `scripts/train_ppo_baseline.py`, recording whether `.git` exists. Final-file comparison streamed `**/final.zip` from the three closed run roots through `hashlib.sha256()` sequentially, then summed extra file lengths in equal-hash groups.

**M6 — deletion history, ignores and worktrees.**

```sh
git log --all --format='%h %aI %s' --name-status -- notes/decisions/rust_port/stage0/vii/out/py_greedy-discard.json
git log --all --format='%h %aI %s' --name-status -- notes/decisions/rust_port/stage0/vi/out/probe.jsonl.gz
git log --all --oneline -- logs/shop02/shop02_s1.log logs/run10_s3.log
git log --all --oneline --diff-filter=D -- '*.zip' '*.bundle' '*.pyc'
git check-ignore -v --no-index runs/test/final.zip .balatro/test tb/test logs/example.log .claude/skills/test/SKILL.md native/target/test native/third_party/test example.log example.bundle example.zip venv/test .venv/test
git worktree list --porcelain
nl -ba .gitignore
```

**M7 — lossless-compression estimate, no files compressed or rewritten on disk.** Command: `nice -n 19 /usr/bin/python3 -u -`; stream input into `zlib.compressobj(6, zlib.DEFLATED, 31)`, count returned byte lengths and discard them. Results:

| Input | Input bytes | Counted gzip bytes |
|---|---:|---:|
| `data/jackdaw_0.2.3/shop_baseline/shop19rc_s2+ov2+shopAO/blinds.csv` | 18,629,070 | 392,102 |
| `data/jackdaw_0.2.3/shop_baseline/shop13c_s3+ov2+shopLH2AO/blinds.csv` | 18,214,103 | 379,174 |
| `data/training_curves.csv` | 27,212,533 | 4,314,961 |

Only the first two probes were used for the blind-CSV extrapolation. They are samples, not a complete compression census. The scan did not read or mutate shop21 output, contact Linux, or inspect running processes.

## Top 5 actions

These are **conditional logical savings**, not a promise of freed SSD space. They require releasing the existing keep/read-only instructions, verifying preservation and dependencies, and keeping the active job excluded. Do not add these to other reviewers' overlapping totals.

1. **Finalize closed panels and retire their redundant JSONL checkpoints: about 5.69 GB.** Keep the canonical results, provenance, exports and validity record; preserve any checkpoint-only evidence that matters. Measured candidate file lengths from shop18–shop20. [M4]
2. **Retain named gate/evaluation milestones instead of every training save after close-out: about 3.21 GB.** Measured four-per-1M scenario for the 27 completed shop18/shop19 runs; preserve required historical references and sidecars first. [M5]
3. **Make full blind evidence gzip-backed: estimated 2.65 GB in one current checkout.** Based on two measured samples and the 2.71 GB plain blind-CSV inventory. Implement reader support first; git history stays intact. [M2, M7]
4. **Verify and retire obsolete transfer bundles: up to 1.89 GB at the top level.** This is the measured ceiling, not confirmed redundant content; keep any unique unpublished commits. Continue the current no-new-bundles rule. [M4]
5. **Stop carrying redundant model finals into retired working sets: about 0.067 GB confirmed duplicate file content across the measured roots.** Keep distinct trained copies, canonical finals, manifests and hashes; honor all source-path dependencies before retiring copies. Selective input copying and sync prevent wider future duplication, whose physical savings are not quantified here. [M5]
