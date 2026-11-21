# shop26 Stage C: process and resource facts (planning input)

Gathered 21 Nov 2026, 15:28-15:55Z (23:28-23:55 SGT), by an Opus 5.5 (high) facts agent for the shop26 Stage C planning
thread. Read-only: no games, training or panels; no file moves or deletions; nothing committed. On the Mac only `ls`,
`du`, `df`, `find`, `zgrep`, `gzcat`, `cat`, `awk`, `git log/status`, `pmset`, `uptime`, `ps`, `top`, `vm_stat`,
`memory_pressure`, `shasum` and `scripts/machine.py`.
Small analysis scripts (system `python3 -I`, `nice -n 19`, one core each) read the raw outs and `data/` CSVs; they live
in the agent's scratchpad, not in the repo. A `git fetch` updated the remote-tracking refs: the worktree head
2f0d27cd5 is one commit behind `origin/jackdaw-rust-upgrade` c9f1714d4 (23:27:54 SGT 21 Nov), so campaign rows 1004-1007
below are cited from `origin/jackdaw-rust-upgrade:notes/decisions/jackdaw_rust_upgrade_campaign.tsv` ("log row N" =
line N of that file), and "handoff:N" is line N of `origin/jackdaw-rust-upgrade:notes/decisions/handoff.md` (5 lines
longer than the worktree copy). File mtimes on the Linux box print in SGT (its local zone); they are converted below.

Process note: the project skills `benchmark-checklist`, `technical-writing` and `unslop` were not run on this file; the numbers
are labelled by provenance instead, and the planning thread should vet any number it carries into the plan.

Labels: **measured** (read from a file or command here), **derived** (arithmetic on measured numbers, formula shown),
**inferred** (a judgment; not measured).

## 1. Machines now (15:31Z = 23:31 SGT, 21 Nov)

| | Linux box (main) | MacBook (`ssh mac`) |
|---|---|---|
| `scripts/machine.py` | `Linux x86_64, 8 physical cores (16 threads), 14.5 GB total, 9.9 GB available -> 8 workers` | `Darwin arm64, 15 physical cores (15 threads), 24.0 GB total, 7.4 GB available -> 7 workers` |
| Python used | `~/.cache/jdvenvs/py-rust023/bin/python` (the handoff's path; `~/personal_projects/balatro_rl/.venvs/` does not exist on Linux) | `~/personal_projects/balatro_rl/.venvs/py-rust023/bin/python` (`.venvs/` holds `py-rust023`, `wheels`) |
| `df -h` of the home | `/dev/nvme0n1p2 468G size, 233G used, 212G avail (53%)` | `/dev/disk3s5 926Gi size, 295Gi used, 603Gi avail (33%)` |
| Load, uptime | `up 5 days, 59 min, load 1.73 1.35 1.23` | `up 26 days, 11:20, load 0.75 0.97 1.16` |
| Power | n/a | `Now drawing from 'AC Power'`, `90%; AC attached; not charging` |
| Project jobs running | none (`systemctl --user list-units 'round*' 'shop*'`: 0 units; no trainer or panel in `ps`) | none (`ps` for `rust_shop_panel`, `train_ppo`, `caffeinate`, `round29`: nothing) |

- **Mac worker count.** machine.py's 7 comes from 7.4 GB available (min(15 cores, (7.4 - 1.5) / 0.75); `scripts/machine.py:8-9`, constants `PER_WORKER_GB = 0.75`, `RESERVE_GB = 1.5`). The owner's desktop apps hold the memory (`top -o mem`: Firefox and its plugin containers about 5.2 GB, T3 Code 0.9 GB). Precedent: Mac jobs ran W=12 while machine.py printed less (log rows 709 "W=12 (machine.py suggested 8)", 788 "12 workers (machine.py suggests 10)", 955 "Mac dispatcher ran W=12 while launch-time machine.py printed 10"). The smoke report measured about 313 MB per runner process (`shop26/smoke_report.md:42-43`), so 12 workers are about 3.8 GB (derived). The plan picks W; estimates below are given at W=7 and W=12.
- **Mac `jobs/shop26/build` (4.0 GB by `du`).** A clone with its own `.git` (259 MB), detached at `0314a13b2` ("shop26 Stage B frozen at 97fa9d015; pinned tests pass", 13:05:56Z = 21:05:56 SGT 19 Nov); `97fa9d015` is an ancestor. Log row 867 (13:45:55Z = 21:45:55 SGT 19 Nov): "Prepared the Mac: job copy jobs/shop26/build at 0314a13b2 (APFS clone, 3 models sha256 = pins, training manifests rsynced by explicit list)". Contents: `data/` 3.5 GB (tracked data), `notes/` 117 MB, `runs/` 21 MB, `logs/` 17 MB (git-ignored logs cloned from the home: `run07_*`, `run08_*`, `shop01_*`).
  - **Models:** `runs/jackdaw_0.2.3+scoreapi.597d581/shop13c_s{1,2,3}/final.zip` + `manifest.json`; sha256 `164f0d2c...`, `e0a25f7e...`, `68de30e4...` = the plan's pins (`shop26_plan.md:188`). No other model, no `out/`.
  - **Untracked:** only `notes/decisions/rust_port/shop26/expected_identity_mac.json`, sha256 `1711e0a4...` = the committed copy (commit 62fba6f6d, 21:45:55 SGT 19 Nov). It was prepared for amendment M1, which was **not adopted** (log rows 888-892; `shop26/amendment_M1.md`).
  - Nothing in it is unique (inferred from the above: models equal pins, the identity file is committed, logs are clones). It holds no shop26 output; Stage B ran entirely on Linux.
- **Mac `jobs/`** now: `round24/` and `shop25/` (empty, left after the approved removal, log row 1005), `round27/` (`run`, `panel`; removal NOT approved, log row 1004), `shop26/build`. No Round 29 job copy yet.
- **Native training module: no current build on either machine.** Training runs on the native route with a "module venv" (`scripts/shop19_mac_lanes.sh:15`, `PY=<module venv python> MODULE_SHA256=<digest>`; shop19's lanes pinned module `a6471310` per `shop19_plan.md:24`, manifest `engine.module_sha256 a64713100c...`). Searched for a compiled `balatro_native` (`*native*.so`, `-not -path */target/*`): Mac `~/personal_projects`, `~/balatro_backup`, `archive/`, `.venvs/`, `~/jru` (now only `main/` source): **none**. The old recipe `rust_port/shop10/build/module_build.sh:5-14` reads `~/jru/native_obs/jackdaw-src`, `~/jru/req_nojd.txt` and the scoreapi wheel under `~/jru/native_obs/wheels/`; `~/jru` is retired, but the ingredients are in Mac `archive/jru/`: `native_obs/jd_cb107f4.bundle` (accepted by `native/fetch_jackdaw.sh` as a bundle source), `native_obs/wheels/jackdaw-0.2.3+scoreapi.597d581-cp312-abi3-macosx_11_0_arm64.whl`, `req_nojd.txt`. Mac `~/.cargo/bin/cargo` exists (not on the non-interactive PATH, as in the recipe's `export PATH=$HOME/.cargo/bin:$PATH`).
- **Linux has no record of native-route training.** `native_obs/build.md:156`: "G6 (Linux libm, run07 and run10) not run ... a precondition before Linux trains on the native route"; log row 210: "--native (additive; Mac only until G6)". No later log row records G6 or a Linux native lane (searched the campaign log for Linux + native/train/lane). The only Linux build is `~/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/native/python/balatro_native/_native.abi3.so` (mtime 04:50 SGT 11 Nov = 20:50Z 10 Nov), linked by `~/.cache/jdvenvs/py-shop05-scratch/.../balatro_native.pth`; it predates the native obs v2 build (log row 524, 13 Nov), so it is not a training module for this recipe (inferred). Search scope: the campaign log, `native_obs/build.md`, `~/.cache/jdvenvs`, `~/.t3/worktrees/balatro_rl`, `~/personal_projects`, `~/balatro_backup`.
- The plan's training layer needs a new native step `step_one_scripted` (`shop26_plan.md:259-262`), so Stage C changes `native/`: AGENTS.md "Tests" then calls for the clean-clone regression, and a new module build on the training machine.

## 2. Round 29's Mac plan (coordination facts)

Plan `rust_port/round29_plan.md`, FROZEN 21 Nov (log row 996, 11:03:36Z = 19:03 SGT; sha256 `e7e6a836...`). Amendment A1 (log row 1007, 15:27:54Z = 23:27 SGT 21 Nov, owner instruction 3 of 23:25 SGT): every Stage B chunk on the Mac; Linux only for the smoke's Linux half and as battery fallback.

| Stage | Machine | Expected time (plan text) | Deals |
|---|---|---|---|
| Smoke (once, final code) | Mac and Linux (Linux-Mac identity of the LHF path) | "about 0.3-0.5 h Mac and 1-1.5 h Linux" (`round29_plan.md:515`) | 964000-965249 pairs only (spent Round 27 world), `--round29-production smoke` |
| Stage A (697 pairs + checks) | Mac (idle, on AC), W=12 | "About 2.3-4.5 h" (`:349-352`) | 966000-966599 (spent), `--round29-production A` |
| Sizing record, stop rules S1-S5 | (checker) | S5 stops if N > 2,500 or projected cost > 40 Mac-equivalent h (`:369-376`) | |
| Stage B | **Mac only** (A1); Linux only as a whole-chunk battery fallback | N = 1,600: "about 18-31 Mac h"; N = 2,500: "about 28-48 Mac h" (`:511-515`); 50-deal chunks (`:438`); 7-day deadline from the first Stage B launch (`:422-426`) | **980000-982499** reserved; first N played (`:381`, `:450`) |
| Panel row, only on HELPS | Mac | "about 3-4 h with LHF's time" (`:418-419`) | 100000-100299 |

- **Launch rule (`round29_plan.md:430-432`):** "Before each Mac launch `ssh mac uptime`, no project job running, `pmset -g batt` on AC (logged)". AGENTS.md ("Use the Mac when it is idle") says the same. S5 and the sizing record use **measured Mac per-game seconds** (`:372-376`), so a concurrent Stage C job on the Mac would inflate Round 29's cost inputs (inferred). The two campaigns therefore take the Mac in turn.
- **Status at 15:42Z (23:42 SGT):** build -> code review r1 FIX REQUIRED (row 999) -> fix 1 (row 1000) -> r2 FIX REQUIRED (row 1001) -> fix 2 (row 1002) -> final review r3 FIX REQUIRED, 2 blocking (row 1003, 15:20:17Z) -> **fix round 3 running**: its commits exist on the local `round29` branch (`d0421c937` 15:20:54Z = 23:20:54 SGT, `85d617d2a` 15:29:20Z, `639bb361c` 15:30:05Z, `59c6e77fe` 15:31:09Z = 23:31:09 SGT) but not yet on `origin/round29` (head `478a12210`, 15:15:01Z = 23:15:01 SGT). Per row 1003 the thread then verifies the fixes against the review (no 4th review), then minimum tests, then the smoke. No Round 29 job copy exists on the Mac and nothing runs. **A smoke launch looks hours away, not days** (inferred from that sequence).
- **Mac hours Round 29 claims (derived from the plan):** about 0.5 + 2.3-4.5 + 18-31 (N = 1,600) = 21-36 Mac h; S5 stops Stage B before it starts if its projection exceeds 40 Mac-equivalent h, so the ceiling is about 45 Mac h (0.5 + 4.5 + 40), plus 3-4 h for the panel on HELPS. Stage B may span days (7-day deadline).
- **Deals Round 29 reserves or uses:** 964000-965249 (smoke, spent), 966000-966599 (Stage A, spent), **980000-982499** (Stage B, reserved, `round29_plan.md:445-454`), 100000-100299 (panel, only after HELPS). `ROUND28_RESERVED` 976200-979999 stays as is and Round 29 does not use it (`:453-454`).

## 3. Cost references and C1 estimates

### 3.1 Training (+1M from the shop13c finals, shop19 F recipe)
All shop19 lanes ran on the Mac, three lanes at a time (one per lineage), each n_envs 5, `native_threads 4`, `torch_threads 2` (manifest `shop19fa_s1/manifest.json`: `args.n_envs 5`, `args.native_threads 4`, `args.torch_threads 2`, `platform macOS-27.0.1-arm64`, `init_from.sha256 164f0d2c...`, `reseed True`, +1,000,000 steps from anchor 6,006,272). Wave times from Mac `archive/jru/shop19_work/pipeline_status.txt.gz` (measured):

| Wave (3 lanes, s1-s3) | UTC (15 Nov) | SGT | Wall | 1M / wall (derived, lane incl. start-up and gates) |
|---|---|---|---|---|
| shop19ra | 07:32:09-07:53:35 | 15:32-15:53 | 21 min 26 s | 778 steps/s |
| **shop19fa** | 07:53:35-08:15:27 | 15:53-16:15 | 21 min 52 s | 762 steps/s |
| shop19rb | 08:15:27-08:36:03 | 16:15-16:36 | 20 min 36 s | 809 steps/s |
| **shop19fb** | 08:36:03-08:56:38 | 16:36-16:56 | 20 min 35 s | 810 steps/s |
| shop19rc | 08:56:38-09:17:07 | 16:56-17:17 | 20 min 29 s | 814 steps/s |
| **shop19fc** | 09:17:07-09:37:41 | 17:17-17:37 | 20 min 34 s | 810 steps/s |

- Trainer-reported speeds on the Mac with three lanes side by side: shop18 "786-821 steps/s per lane" (teacher lanes included; handoff:550-551, "training three waves of three lanes 62 min"); shop10 smoke "747/745/745" (log row 566); shop08 "797/804/801" (row 461).
- **Linux:** no measured native-route training (section 1). The only Linux training speeds are the old Python/`--subproc` route: one run about 1,050-1,300 steps/s, two side by side about 475 each, three about 160 each (README:180-185; `linux_dev_box_audit.md:40-45`). These do not apply to the native route. shop26 plan section 10 says Linux training is "roughly two to three times as long" (`shop26_plan.md:375`); no measurement backs it. Per-process simulator speed Mac/Linux is 2.5-2.8x (log row 83, random play).
- **Teacher cost:** shop18's nine lanes (teacher and plain together) reported 786-821 steps/s (trainer-reported); shop19's plain lanes ran about 760-810 (wall-based, start-up included). The two measures differ, but neither shows a large teacher cost (inferred; shop26's loader is new).
- **AO2 inside training (the O and OT lanes), inferred:** on Linux each AO2 decision on a copier board costs 0.603 s mean (scan shadow decisions, 3,236 boards) or 0.573 s (`ao2_log.seconds`, 3,203 real calls, median 0.706 s); greedy AO games have 0.216 copier-board exits per game (scan). At about 12,000 training episodes per 1M steps (AGENTS.md glossary) that is about 2,600 decisions, about 26 min of serial Linux time, about 9-10 min on the Mac at the 2.5-2.8x per-process ratio, added to a 21-min lane. This assumes sampled training play meets copier boards as often as greedy play; OT is meant to raise that, so OT lanes may cost more ("more if copier boards become common", `shop26_plan.md:367`). The plan's smoke measures it (`:398`).
- **C1 training estimate on the Mac (derived + inferred):** three waves of three lanes (one lineage's P, O, OT per wave, `shop26_plan.md:189-191`): wave time = slowest lane, about 21 min (P) to about 30-35 min (O/OT); **about 1.5-1.8 h for 9 lanes** (plan: "about 1.5 h, more if copier boards become common"). Plus a module build and the clean-clone regression before the first lane (no figure measured here).

### 3.2 Evaluation (AO-type arms, greedy)

| Source | Machine, W | Agents, arm, deals | Measure | Value |
|---|---|---|---|---|
| shop19 fresh (log of pipeline, 09:37:43-12:29:35Z = 17:37-20:29 SGT 15 Nov) | Mac, W=12 | 24 copies (18 shop19 + 6 shop18), AO, 950000-950999, 24,000 games | wall x W / games (derived) | **5.16 worker-s/game** |
| shop19 panel (12:29:35-13:48:48Z = 20:29-21:48 SGT) | Mac, W=12 | 18 shop19 copies, arms A and AO, 100000-100299, 10,800 games | wall x W / games | 5.28 |
| shop19 AOV (13:52:28-14:36:27Z = 21:52-22:36 SGT) | Mac, W=12 | **shop13c finals**, AO and AOV, 970000-970999, 6,000 games | wall x W / games | 5.28 |
| same AOV out, per-game `seconds` (Mac `archive/jru/shop19_work/aov/.../out/aov970000/ckpt/*.jsonl.gz`) | Mac, W=12 | shop13c finals, 3,000 games per arm | per-game `seconds` (measured) | **AO 4.965**, AOV 5.111; wall factor 5.28 / 5.04 = 1.05 |
| shop26 scan AO26 (15:51Z 19 Nov-22:40:17Z = 23:51 SGT-06:40 SGT) | Linux, W=8, idle | shop13c finals, AO + shadow recorder, 922000-926999, 15,000 games | per-game `seconds` in `ckpt/*.jsonl` (measured) | **12.81** mean (median 10.0, p90 25.8); recorder share 0.13 -> plain AO about **12.68**; wall factor 24,533 s x 8 / (53.37 h x 3,600) = 1.02 |
| shop26 AO2 (06:41-07:33 SGT 20 Nov) | Linux, W=8 | shop13c, AO2, 1,629 copier-selected games | per-game `seconds` | 14.58 (these games run longer; the same 1,629 games cost 14.87 under AO26) |
| shop26 KkAO2 / KfAO2 rest | Linux, W=8 | shop13c, 777 games each | per-game `seconds` | 21.38 / 19.96 |
| shop26 smoke (idle) | Linux, W=8 | 30 games each | per-game | AO26 10.5, AO2 10.5, KkAO 20.8, KfAO 18.8 (`smoke_report.md:28-35`) |

- **AO2 vs plain AO:** AO26 already runs AO2's decision in shadow on every copier board (`scripts/shop26_stage_b.py:212-213`, `shadow_fields` calls `jor.decide_v2`, `:263-267`), so the paired AO26-vs-AO2 ratio (0.98) is not an AO-vs-AO2 cost. The direct measure: AO2's decisions cost 0.57-0.60 s each on Linux, 0.216 per greedy game, i.e. about +0.13 worker-s per game over plain AO (about 1%; derived).
- **Mac vs Linux ratio for AO-type games: about 2.55 (derived):** the same agents (shop13c finals), the same measure (per-game `seconds`), different deals: Linux 12.68 (AO26 minus recorder, W=8, 922000-926999) / Mac 4.965 (AO, W=12, 970000-970999). For LH arms Round 28 measured 2.70 (all games) and 3.00 (games reaching 23+ blinds), `round28/facts/data_facts.md:175`. The estimator costs a median 0.24 s per attempted exit in rule R's records (`shop26_plan.md:363-365`).
- **C1 evaluation estimate (derived):** 9 copies x 1,000 games (971000-971999) at about 5.3 Mac worker-s/game: **W=12: about 1.1 h; W=7: about 1.9 h** (W=7 assumes per-worker speed unchanged; it is likely somewhat faster with fewer workers, so this is an upper end). The extra block 973000-973999, if triggered: the same again. Screen games on 925500-926999 ("a few dozen" per lineage x 9 copies, `shop26_plan.md:214-217`): minutes. Probes: network forward passes on held-out states, minutes (inferred). Linux fallback: 9,000 x 12.8 / 8 x 1.02 = **about 4.1 h**.
- **C1 total on the Mac (derived + inferred):** about 1.5-1.8 h training + 1.1-1.9 h evaluation + minutes of probes and screens, about **3-4 h of Mac time**, plus 1.1-1.9 h if the extra block fires. Plan section 10 said about 1.5 h + 1.2 h (+1.2 h).
- **C2 (plan section 10, for scale):** 15,000 parent games (about 1.8 h at W=12 from 5.16-5.28 s; plan "about 1.7 h"), 30 lanes in 10 waves (about 3.5-5.5 h at 21-33 min per wave), evaluation about 54,000 games (about 6.6 h at W=12; plan "about 6-7 h"). About 12-14 Mac h in all at W=12 (derived).

### 3.3 Memory and disk per game (Linux, measured)
- `smoke_report.md:40-52`: runner about 313 MB per process; the scan's out is 175 KB per game before finalizing (results, checkpoints, side files).

## 4. Deals

**Result: 927000-929999, 934000-939999, 971000-971999 and 973000-973999 have no recorded game on either machine and are not reserved by any other experiment.**
Caveat: today's code refuses AO2 and every `--deal-list` run outside 922000-929999 and 972000-972029 (guards row below).

| Check | Scope | Result |
|---|---|---|
| Committed text, every branch | `git grep` of notes/scripts/tests/README/AGENTS (not csv/json/out, not shop26's own notes) on all 38 local and remote refs | only the block endpoints appear (929999 x231, 971999 x194, 971000 x145, 927000 x87, 973000 x66, 973999 x52, 939999 x14, 934000 x14); no individual deal |
| What the endpoint mentions are | contexts read | "unseen"/"unspent" lists (handoff:228-229, 324-325, 385-386, 466-467, 509-510), shop26's own plan and council notes, Round 27/28/29 deal tables naming 971000-971999 "shop26 C1 evaluation (planned)" and 973000-973999 "shop26 C1 extra block (planned)" (`round29/facts/data_facts.md:295-297`), and code guards below |
| Code guards | worktree (= `origin/jackdaw-rust-upgrade` code), local and remote `round29` | `voucher_rule.RESERVED = ((950000, 950999), (970000, 971999))` (`scripts/voucher_rule.py:39`) refuses only arm **AOV** there without `--aov-production` (`:53-58`). `shop26_stage_b.STAGE_B_DEALS = ((922000, 929999), (972000, 972029))` (`:59`); `check_stage_b_deal` (`:62-64`) raises SystemExit for any other deal, and `rust_shop_panel.py:758-771` applies it to **every run with `--deal-list` or any `s26` arm (AO26, AO2, KkAO2, KfAO2, KkAO, KfAO)**; `tests/test_shop26.py:629` asserts 973000 is refused. So today's code **refuses AO2 (and any deal-list run) on 971000-971999, 973000-973999 and 934000-939999**: Stage C needs a guard change or new arms/flags while the code that rebuilds Stage B's saved states stays pinned. `shop26_readout.py:56-58` `FIT` includes 927000-929999 as the untaken extension. No guard of another experiment touches the four blocks. |
| `data/` CSVs | 2,836 CSV files with a seed/deal column, 16,073,985 rows | **0** seeds in the four blocks; positive control on `data/shop19_aov970000` found 970000-970999 |
| Raw outs, Linux | `rg -uu -z` (ignore files off, so git-ignored folders are searched) for `"seed"|"seed_offset"|"deal": <block>` in `*.json(l)(.gz)` under `jobs/`, `archive/`, `~/balatro_backup`, `~/.t3/worktrees/balatro_rl`, `runs/`, `logs/` | **0** files; positive controls: 922xxx found the shop26 Stage B outs, 966xxx/970xxx (same roots, `-uu`) found `archive/round27/from_mac/B06_control` |
| Raw outs, Mac | file names matching the blocks (catches the per-deal side files), and `zgrep -E` of every `*.json(l)(.gz)` over 2 kB under `archive/`, `jobs/`, `~/balatro_backup`, `~/jru` (15:40-15:55Z) | **0** names, **0** files; positive control (970xxx) found the shop19 AOV out |
| Campaign log and handoff | ranges named (`grep` of 90xxxx-94xxxx ranges) | 927000-929999 only as the untaken Stage B extension; 934000-939999 only inside "unseen" ranges and the shop26 plan |

Other uses inside the four blocks or next to them that the plan should know:
- **927000-929999** sits inside the Stage B guard and the readout's `FIT` tuple (labels 927000-929099, probes 929100-929999 if the extension had been taken; Fable r3, `advisor/shop26_plan_fable_r3.md:101-102`). Using it for Stage C needs no other experiment's consent, but Stage B's code treats it as Stage B's.
- **971000-971999** is inside `voucher_rule.RESERVED`; only AOV is refused there.
- C1's screen games replay **925500-926999** (spent, Stage B probe block) by design (`shop26_plan.md:214`).

Blocks reserved or spent by others in 900000-999999 (sources: handoff, campaign log, `round28/facts/data_facts.md:218-262`, `round29/facts/data_facts.md:265-310`):

| Block | Status | Owner, source |
|---|---|---|
| 900000-900499 | spent | shop12-17 calibration and facts (log rows 626, 657, 667: "seen, tune nothing") |
| 909001-909096, 909480-909959 (pieces) | spent | shop09 facts and smokes (log rows 511, 532) |
| 910000-910299 | spent | shop17 confirmation (row 655) |
| 920000-921999 | spent | shop18 fresh evaluation (`data/shop18_fresh920000`) |
| 922000-926999 | spent | shop26 Stage B (log rows 878-928) |
| 930000-930149, 931000-931049 | spent | shop18 facts (row 667) |
| 932000-932299 | spent | shop19 money facts (row 687) |
| 933000-933149 (+933000-933004 smoke) | spent | shop20 facts (row 704) |
| 933150-933299 | spent | shop21 Stage A (row 717) |
| 941000-943599 | spent | shop18 labels |
| 950000-950999 | spent | shop19 fresh; `voucher_rule.RESERVED` |
| 951000-951799 | spent | shop20; `SHOP20_RESERVED` |
| 952000-952449 | spent | shop21 Stage B; `round24_replay.ALLOW` |
| 952450-952999 | reserved, never played | `SHOP21_BLOCKS` B |
| 960000-960009 | spent | shop19 build smoke |
| 961000-961249 | spent in parts (961010-961019 reserved, unused) | shop22; `SHOP22_BLOCKS` A |
| 962000-962999 | reserved, never played | `SHOP22_BLOCKS` B |
| 963000-963059 | spent | shop25 smoke/tests; Round 27 and 28 smokes |
| 963100-963249 | spent | shop25 Stage A |
| 964000-965249 | spent | shop25 Stage B; Round 27 Stage A; Round 28 Stage 1; **Round 29 smoke (replays)** |
| 966000-966599 | spent | Round 27 Stage B; Round 28 Stage 1; **Round 29 Stage A (replays)** |
| 966600-967999 | reserved, never played | `ROUND27_BLOCKS` B (admits LH2RRAOa4 / LH2RR78AOa4 only) |
| 968000-968019 | spent | Round 27 Linux identity |
| 968020-968059 | reserved, never played | `ROUND27_BLOCKS` I |
| 970000-970999 | spent | shop19 AOV |
| 972000-972029 | spent | shop26 smoke (972000-972009, 972018) and tests/M1 fixture (972010-972029) |
| 975000-975029 | spent | shop19 voucher smoke |
| 976000-976099 | spent / avoid | disk thread test panel; 976030-976039 allowed to reviewers, unused |
| 976200-979999 | reserved by Round 28, unspent | `ROUND28_RESERVED` (Stage 2 never ran) |
| **980000-982499** | **reserved by Round 29** | `round29_plan.md:381, 450` |
| 990001-990012, 990101-990110 | spent | shop13 restore spike |

Unseen and unguarded at present (for any further need): 944000-949999, 951800-951999, 953000-959999, 961250-961999, 965250-965999, 968060-969999, 974000-974999, 976100-976199, 982500-986999 (Round 29 facts list 980000-986999 as free before its reservation).

Mac positive control: the same `zgrep` for 970xxx over `archive/**/results.json*` found `archive/jru/shop19_work/aov/notes/decisions/rust_port/shop19/results/out/aov970000/results.json.gz` (shop19 AOV), so the Mac null result above is valid for the files scanned.

## 5. Training-copy variability references (for a C2 power calculation)

| Number | What it measures exactly | Source |
|---|---|---|
| **s = 0.144** (95% CI 0.103-0.237, df 12) | Pooled sd of **copy means** within (lineage, stream) cells: 18 copies continued +1M from the shop13c finals with `--reseed` (6 cells x 3), each copy's mean blinds over the same **1,000 ordinary fresh deals** 950000-950999, arm AO, greedy. Per copy, not per pair. Includes the deal part (below). Recomputed here from `data/shop19_fresh950000/per_seed.csv`: 0.1438. | `shop19_plan.md:171`; handoff:486-489 |
| s_F = 0.124, s_R = 0.161 (df 6 each) | The same, within the fresh-stream cells (F = the shop19 F recipe that Stage C uses) and within the replayed-stream cells | `shop19_plan.md:171`; recomputed 0.1237 / 0.1614 |
| deal part 0.0119 (variance); sigma_train about 0.094 | Deal part = mean over copy pairs of var(per-deal difference) / (2 x 1,000); sigma_train^2 = s^2 - deal part. Descriptive point estimate only (Sol r1). | `shop19_plan.md:104-107, 171` |
| Cell sds (3 copies each) | R1 0.075, F1 0.147, R2 0.136, F2 0.144, R3 0.233, F3 0.061 | recomputed from `per_seed.csv` |
| sd 0.187 of all 18 copy means | ignores lineage (includes lineage differences); range 14.24-15.08 | recomputed |
| Budget line | copies per arm for +0.15 at 80% power: 15 at s, 40 at the CI upper end; "three copies per arm read about +0.33 at 80% power (+0.54 at s's upper end)" (independent-arm normal approximation) | `shop19_plan.md:114-116, 171-172, 186` |
| **shop18d - shop18c = +0.252 +/- 0.129** | Two plain continuations per lineage (one pair per lineage, 3 pairs), deal-paired on **2,000 fresh deals** 920000-921999, AO, greedy; per pair +0.312 / +0.544 / -0.101 (recomputed); the interval is deal noise for these fixed copies only. shop18d differs from shop18c in the **training-deal stream only** (legacy warm start restored the parent's PPO seed). sd of the 3 pair differences 0.327 (2 df; derived), i.e. about 0.23 per copy if pairs are independent (derived, descriptive). | `shop18_plan.md:106-110, 124`; handoff:528, 542-545 |
| Per-game sd within one copy | 4.65 (range 4.26-5.14), ordinary deals, AO | recomputed from shop19 `per_seed.csv` |
| sd of the per-deal difference between two copies of one cell | 4.87 (range 4.55-5.34; 18 pairs, 1,000 deals each) | recomputed; gives the deal part 4.87^2 / (2m) for m deals |
| Stage B tranche sizing (fixed agents) | Blueprint-only paired sd Kk-base 2.71, Kf-base 2.27 (per game, deals 922000-922999) | log row 922; entry 65 |
| Probe reference | plain copies median log10 P about -1.8 to -3.8 for Blueprint, within-lineage sd 0.44 (F4c, slot-free only) | `shop26_plan.md:205-206` |

**Expected C2 list size (measured on Stage B, family AO2):** the first eligible K exit was Blueprint-only on 37 / 40 / 35 games (922000-922999, row 920) and 148 / 155 / 157 games (923000-926999, row 927) for s1 / s2 / s3: **185 / 195 / 192 of 5,000 deals per lineage (3.7-3.9%)**. C2's parent scan of 934000-938999 (5,000 deals per lineage) should give lists of about 190 deals per lineage (inferred: same parents, same reorder, fresh deals).

**Scope warning.** s = 0.144 is a copy-mean sd at **1,000 ordinary deals per copy**. It does not carry over to C2's short (about 190-deal), parent-selected lists: there the deal part is larger and the per-deal sd on Blueprint-opportunity deals is unmeasured. For scale only (derived, not a power method): with the ordinary-deal difference sd 4.87, the deal part at m = 190 is 4.87^2 / 380 = 0.062, so a copy-mean sd would be about sqrt(0.0088 + 0.062) = 0.27 at sigma_train 0.094, or about sqrt(0.044 + 0.062) = 0.33 at s's upper end (0.237^2 - 0.0119 = 0.044). The plan requires the council to freeze the power method before any C1 readout (`shop26_plan.md:281-289`).

## 6. Baselines

- **LH2RR78AOa4** (Round 27, entry 66): the three fixed shop13c finals (+ov2), greedy, with LH v2 hand play from Ante 4, rule RR allowed at Antes 4-8 and AO v1: `ARMS["LH2RR78AOa4"] = dict(scripted=False, money=False, lh=2, ao=True, lh_var=(8, 2, 4, False, 8), rr78=True)` (`scripts/rust_scripted_shop.py:125`). Baseline since Round 27 HELPS (handoff:81-85); Round 28 B1 not adopted (handoff:28-36).
- **Its panel row** (`data/jackdaw_0.2.3/eval_summary.csv:221-223`, 100000-100299, 300 games per copy, descriptive, Mac at 2342c2b9f): mean blinds **15.82 / 15.72 / 16.09** (mean 15.88), win_rate 0.0233 / 0.0267 / 0.0433 = 7 + 8 + 13 = **28 of 900 (3.1%)**. For reference, shop13c with AO alone on the panel: 14.62 / 14.82 / 14.66, 2 + 1 + 5 = 8 of 900 (`eval_summary.csv:135-139`).
- **shop26's evaluation arm and controls:** Stage B's family record chose **AO2** (log row 914, `stageB/records/o2.json`). `ARMS["AO2"] = dict(scripted=False, money=False, ao2=True, s26=True)` (`rust_scripted_shop.py:134`): **no LH, no R, no RR**. Stage B's prereg says "No arm uses LH" (cited by `advisor/next_after_shop25_opus_r1.md:130-131`).
- **C1 and C2 compare within the campaign, not against the new baseline.** C1's gate lines compare each candidate copy with "the matched P copy" of the same lineage, all evaluated "with the same reorder" (`shop26_plan.md:227-246`); C2's primary B is "the passing arm against P" on the lineage lists (`:290-296`); panel rows are descriptive. Handoff:139: "shop26 keeps its frozen controls (both council seats)". Opus (`next_after_shop25_opus_r1.md:130-135`): "Stages C1 and C2 evaluate trained copies under the reorder ..., not under the reference shop rule. ... any later shop26 step (Stage D, or a check of a trained copy under the reference shop rule) uses LH2RRAOa4" (since superseded by LH2RR78AOa4). Sol (`next_after_shop25_sol_r1.md:13`): "its later training contrasts use their planned controls." Entry 65: "shop26 keeps its own frozen controls, not shop25's new baseline."

## 7. Publication state of shop26 Stage B

| Item | State (checked 15:4xZ = 23:4x SGT 21 Nov) |
|---|---|
| Notebook entry 65 (`site/lab_notebook.html#shop26-stageB-copier-value`) | Present on `origin/main` (head 8aef4b9f4, 09:19Z = 17:19 SGT 21 Nov) and `origin/jackdaw-rust-upgrade`; first added in 31559ac9f (01:22Z = 09:22 SGT 20 Nov), fixes 478eb8e9c (an ancestor of main). The site checkout `~/personal_projects/balatro_rl` is on `main` at 8aef4b9f4; `http://127.0.0.1:8090/lab_notebook.html` and `http://lostcase.taile462c1.ts.net:8080/lab_notebook.html` both serve the anchor. |
| Results page card | `site/results_dashboard.html` mentions shop26 on both branches; the tailnet results page serves it (HTTP 200, shop26 present). |
| README row | `README.md:87` on both branches ("shop26 Stage B (interim; Stage C not run)", route C1: value confirmed). |
| claude.ai pages | README:19 says the tailnet pages are the published copies since 24 Oct; the claude.ai copies (last updated 20 Oct) are an archive. No log row updates them for shop26. |
| `data/` CSVs | **No Stage B rows**: no `data/shop26*` folder and no AO26 / AO2 / KkAO2 / KfAO2 row in any `data/*/eval_summary.csv`. Stage B's numbers live in `shop26/stageB/records/` and the log (the README row says "no per-arm means were read"). |
| Handoff | `handoff.md:230-235` still says "Next: publish entry 65 and the results page ... needs a main merge"; that is **stale**: entry 65 is on main and live. |

**What entry 65 told the owner (one paragraph).** With no training, a scripted rule K bought a Blueprint at the first shop where the fixed shop13c agents could afford one; with the copier's sale barred (Kk), those 572 Blueprint-only games (324 deals, 3.8% of 15,000 scanned games) beat +0.832 more blinds than the same deals under AO2 (95% CI +0.553 to +1.111), but the same forced buy with the agent free to resell (Kf) gained only +0.131 (CI -0.141 to +0.403), so the measured value comes with the sale bar; over all games the gain is +0.049 blinds, below the about 0.11 half-width an ordinary-deal comparison at 15 copies per arm could see. The reorder AO2 replaced AO by its frozen rule (fewer idle copiers, 158 -> 41) without a shown gain (O2 +0.107, CI -0.116 to +0.331). The route is "C1: value confirmed"; the teacher's 1,336 labels hold buys only (no declines, Blueprint and Brainstorm mixed), so Kf - AO2 is the nearer forecast for a buy-only teacher and C1's keeping line is the crux. Stage C needs its own plan and council, keeps shop26's frozen controls, pins the code that rebuilds Stage B's saved states (e.g. 97fa9d015), and fixes C2's precision rule before any C1 readout. Two disclosures: KfAO2's rank-order check ran late (passed), and sale-bar lifts and copier removals were recorded but not read. Raw outputs (about 4 GB) stay in `jobs/shop26/run/out/` for Stage C's probe rebuilds.

## 8. Disk

Linux `~/personal_projects/balatro_rl/jobs/shop26/` (measured `du -sh`): `run/` 3.5 GB, `smoke/` 13 MB. `run/` is a plain folder (scripts `scan_initial.sh`, `ao2_initial.sh`, `k_part.sh`, `fixture.sh`; `logs/` 136 KB; `fixture_linux/` 14 MB with AO2 and AO26 subfolders) plus `out/`:

| `run/out/` | Total | `ckpt/` (*.jsonl) | `results.json` | `side/` (*.json.gz) |
|---|---|---|---|---|
| scan_initial | 2.6 GB | 1.4 GB (150 files) | 1.3 GB | 24 MB |
| ao2_initial | 350 MB | 169 MB (60) | 159 MB | 23 MB |
| KkAO2_rest | 218 MB | 93 MB (75) | 88 MB | 38 MB |
| KfAO2_rest | 187 MB | 88 MB (75) | 82 MB | 18 MB |
| KkAO2_tranche | 58 MB | 25 MB (30) | 24 MB | 9.8 MB |
| KfAO2_tranche | 50 MB | 24 MB (30) | 22 MB | 4.5 MB |
| chunkcheck_smoke | 5.1 MB | 2.6 MB (12) | 2.5 MB | 40 KB |

- **Not finalized:** every `results.json` and `ckpt/*.jsonl` is uncompressed; no `finalized.json`. The side files are written gzipped by the runner.
- **`finalize_panel.py` on this branch cannot finalize these outs:** they are deal-list outs (`results.json` has `seed_offset: null`, `deal_list_sha256`, e.g. KfAO2_tranche), and `check_complete` exits "no seed_offset, n or results" (`scripts/finalize_panel.py:26-30` on this branch). Round 29's branch adds list-out support (`round29:scripts/finalize_panel.py:44-63, 139`; +90 lines vs `origin/jackdaw-rust-upgrade`), not yet merged. Finalizing also removes the uncompressed originals after a verified read-back (`finalize_panel.py:9-12`), which is a removal the owner must approve (log row 1006: "no deletion without Agam's approval (incl. jobs/shop26/run/out)"). Expected compressed size: JSON shrinks 30-45x (`finalize_panel.py:3-4`), so about 3.4 GB of JSON -> about 0.1 GB (derived).
- **No second copy exists:** Mac `~/balatro_backup/from_linux/` holds `personal_projects/balatro_rl/runs` (old runs), `round24`, `round27`, `round28`, `shop22`, `shop25`, no shop26; Mac `archive/` has no shop26; Linux `archive/` (round24, round27, round28, shop22, shop25) and `~/balatro_backup/from_mac/` have no shop26 (`find -iname '*shop26*'`). The Stage B outs are the only copy of the raw games, side files and labels' sources.
- **C1 on the Mac would need these side files moved** (probe rebuilds and the bank's labels read them; handoff:225-226): side folders total about 117 MB (derived from the table), by rsync from an explicit list with sha256 (AGENTS.md).
- **Expected C1 disk (plan section 10, `shop26_plan.md:368-374`):** training 9 x about 60 MB (a shop19 F lane folder with all 20 milestone checkpoints is 149 MB; `final.zip` 7.4 MB; with `--keep-ckpt 2` and the four named `--keep-ckpt-at` steps about 7-8 zips, about 55-60 MB, derived); evaluation and probes about 1.5 GB (9,000 x 175 KB = 1.6 GB, derived from the smoke report); screen games under 0.2 GB; the extra block about 1.5 GB if it fires; job copies `jobs/shop26/{build,run}` about 3.7 GB each (on the Mac APFS clones share blocks: removing two 4 GB Mac clones freed 94 MiB, log row 1005). Free space: Linux 212 GB, Mac 603 GiB.
