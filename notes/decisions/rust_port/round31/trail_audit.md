# Round 31 decision-trail audit (show-me-your-work, 24 Nov 2026 10:50 SGT)

An Opus 5.5 (high) child of the Round 31 close-out thread wrote this audit, working read-only in worktree
`round31-notes` (branch `round31`). The brief named head edd3d7cc5. The head moved during the audit to 5a1ff75ed and
then to 9c2a2619f. `git diff --stat edd3d7cc5 9c2a2619f` touches only rows 1161-1162 of the trail,
`round31/retention.md`, `disk/backup/round31/linux_archive_linux_tmp_sha256.txt` and `round32/lever_brief.md`. Nothing
audited below changed. Trail: `notes/decisions/jackdaw_rust_upgrade_campaign.tsv` lines 1118-1160 (43 rows). Lines
1120, 1123, 1126-1127 and 1145 belong to other threads (Round 30 close-out, shop26 Stage C) and were checked for
evidence only.

## Method

1. **Pointers.** Each hex token in the rows was resolved with `git cat-file` (21 distinct commits, all present). Each commit's
   date was read. Each named file was checked at the commit the row names, or at HEAD where no commit is named.
   `t3/round31-ld-{build,fix1,fix2,fix3}` exist locally and on origin.
2. **Hashes.** sha256 was computed for every git version of every file under `round31/`, `round31_plan.md`, the
   Round 31 advisor notes, `round31/lists/*`, `data/round31_ld_980000/*`, `scripts/ld_rule.py` and the storage lists.
   The raw files in `~/balatro_backup/from_mac/round31/` were hashed too. Every 8-64 hex token in the rows,
   `round31/facts/*.md`, `build_report.md`, the plan, A1 and `lever_decision.md` that is not a git object was matched
   against those hashes.
3. **Numbers.** Row numbers were compared with `facts/{stageF.md, stageP.md, pilot_check.json, go_rule.out,
   f6_check.json, f5_d16.json, f8_receipt.json}` and `closeout/closeout_facts.json`. The per-copy table was recomputed
   from `pairs.csv`. The go rule and its two sensitivities were recomputed from `pairs.csv` and `pilot_check.json` with
   the plan's formula. The F5 median and 99th value were recomputed from `f5_d16.json`.
4. **Rerun.** `scripts/round31_closeout.py --pilot ~/balatro_backup/from_mac/round31/out/pilot --csv <scratch> --facts
   <scratch>` ran under `nice -n 10` on 2 cores (`taskset -c 0,1`), in 18.5 s with exit 0. Its `pairs.csv` (140e46d5)
   and `closeout_facts.json` (9d8326c9) are byte-identical to the committed files (`cmp`). No other script was rerun.
   `round31_check.py` and `go_rule.py` were not run.
5. **Raw copies.** `sha256sum -c` of the Linux second copy, `~/balatro_backup/from_mac/round31/sha256.txt` (2,283
   files): all OK. That list is byte-identical to `notes/decisions/disk/backup/round31/mac_archive_round31_sha256.txt`
   (3644992b). The committed `pilot_check.json`, `f6_check.json`, `f5_d16.json` and `f8_receipt.json` are
   byte-identical to the raw copies in `out/`.
6. **Timing.** Each row's `ts` was compared with the commit that added it (`git blame --line-porcelain`), with the
   commits the row names, and with the raw files' mtimes. The mtimes survived the copy: `f6_launch_pmset.txt` is
   04:03:16 SGT, equal to row 1144's ts. **Threshold:** a stamp counts as wrong when it disagrees with git or a file by a
   minute or more, in either direction (including a ts later than the commit that added the row). Smaller gaps are
   listed as a pattern only.
7. **Append-only.** `git log -m -p 6ae464046..HEAD -- <trail>` (merge diffs included) finds one removed row line, and
   `git blame` puts every other row in the commit that added it. Line 1149 is the only Round 31 row edited in place.
8. **Reviewed code against run code.** `git diff --stat ec42239d8 c236e8c12 -- scripts tests native` changes only
   `tests/test_round30.py` (6 lines). The run head equals the Sol-reviewed code (r5 PASS on ec42239d8) in every script.
   `origin/t3/round31-ld-{build,fix1,fix2,fix3}` point at f53c8c9f2, 68308bc7e, ce900b316, ec42239d8, the heads rows
   1133-1139 name. The raw shadow, smoke and pilot manifests record head c236e8c12.
9. **Go rule against the plan.** `round31_plan.md` section 5 (lines 325-340) gives N = ceil((2.8 s / Δ)^2), H(N) =
   1.10 x (N / 1,000) x (3,000 c + n t) x f / 43,200 with c = 103.01 s x r_c, n = 1,245, f = 1.42. It sets 16 h at
   base and at each of the three sensitivities, N within 3,000, and 9 net wins with gains in at least 2 copies.
   `stageP.md` and `go_rule.out` use exactly these.

No game was played, no Mac command was run, and nothing was committed. The thread transcripts live in other session
folders, so rows were checked against files.

## What was checked

| Rows | Claim | Evidence checked | Result |
|---|---|---|---|
| 1118 | Lever council r1 launched; close-out merged | `round31/lever_brief.md` at 6ae464046 (blob); commit 6ae464046 21:23:01 SGT; row commit 50904079e 1 s after ts | resolves |
| 1119 | Lever r1: Sol Ante 8 Boss 152 of 3,000, +0.15 to +0.40 points, 4 Mac h cap, ≥ 9 net wins; Opus 1,383, +0.02 blinds, about +0.1 points | `advisor/round31_lever_sol_r1.md:19,27,46,47`; `round31_lever_opus_r1.md:55,103,163,178` (2.6-2.7 wins = +0.09 points) | matches |
| 1120 | Round 30 Mac storage (other thread) | `disk/backup/round30/`: `mac_archive.sha256` 155 lines, sha 4086e2c7; `from_mac.sha256` 16, 7fc34e85; `from_linux.sha256` 84, 3426c9d1; `mac_archive_tmp_rescan.sha256` 6 | resolves |
| 1121 | Lever r2: 1,383 / 1,245; Opus 232 and 108 omitted, 27%, 131 of 334, 7.8 h, N_w = 6; Sol 6 h cap, 16 h power, 9 net wins; 2.6 wins (+0.09), 1.2% vs 3-8% | `round31_lever_opus_r2.md:15,63,69,94,149,170,231,234`; `round31_lever_sol_r2.md:9,11,35,41` (2.59 wins, +0.086); the 16 h comes from brief r2 item 5, which Sol r2 accepted ("Accept with (N_w = 9)") | matches |
| 1122 | Lever r3: Opus AGREE, Sol DISAGREE on The Hook at `rust_score.py:561` and `:622` | first lines of the r3 notes; `scripts/rust_score.py` at 0ab5c5dbd: line 561 `if b.get("key") == "bl_hook":`, 622 `if blind.get("key") == "bl_hook":`, both set disabled | holds |
| 1123, 1126 | Round 30 hand-off; owner notes Mac back | 31ec17e68 exists; `handoff.md`; 1126 is live checks only | resolves |
| 1124 | Thread start, branch from 31ec17e68 | parent of 1a9c87e7a is 31ec17e68 | matches; live checks leave no file |
| 1125, 1128-1130 | Plan v1-v3 and freeze hashes | 69929501 = 1397af281; 9c50c4d3 = 763a37c0e; 2a4b91cc = 999062dbd; 9999c71a = b45691a7f and HEAD (the last plan commit). Two drafts no row names: 2a83f6af (6b5607005) and 08fdc634 (d1f5289b1). `git diff 999062dbd b45691a7f` changes only the title line | matches |
| 1128 | Sol r1 6 blocking, Opus AGREE; `lookahead_hand_rule.py:195-209` derives `lh_type` from the executed index | `round31_plan_sol_r1.md` DISAGREE, 6 numbered items; `lookahead_hand_rule.py` at 763a37c0e: `"lh_type": t(a_lh)[0]` | holds |
| 1129-1130 | Plan r2 (Sol 3 blocking), r3 PASS | `round31_plan_{sol,opus}_r{2,3}.md` first lines (DISAGREE/AGREE, AGREE/AGREE) | matches |
| 1131 | A1 d11004d9, written before any code | `amendment_A1.md` hash at b45691a7f and HEAD; the first commits that add `ld_rule.py` and `round31_{check,dispatch}.py` are at 23:09-23:30 SGT, after b45691a7f (22:53) | matches |
| 1132 | Build delegated from 45b0e530c | commit exists, 22:54:08 SGT | resolves |
| 1133 | Build done f53c8c9f2 (code 0f16810eb), 87 passed + 1 skip, 265 / 9 / 1, 16 open points, 1,245 / 467, 1,233 non-Hook, 12 Hook | `build_report.md` at f53c8c9f2 lines 78-79, 182-183, 198-201, 220-275 (16 items) | matches |
| 1134 | Sol code review r1: 7 blocking; 88 tests and 15 pin tests | `round31_code_review_sol_r1.md` "Blocking" has 7 items; "Verified" names 88 and 15 tests | matches |
| 1135 | Fix round 1: 300 passed, 17 skipped; open points 17 (582 s) and 18 | `build_report.md` at 68308bc7e lines 446-449, 474-477 (60 + 234 + 4 + 2 = 300; 15 + 1 + 1 = 17) | matches |
| 1136-1139 | Code reviews r2-r4: 6, 3, 2 blocking; fix rounds 2-4: 337/16, 343/15, 347/15 | review notes' Blocking sections (6, 3, 2); `build_report.md` at ce900b316:593-594, 7fbf31e77:623, ec42239d8:640; Sol r3 line 27 (338 / 15) | matches |
| 1138 | `ld_rule.py` unchanged, hash 1c1faeda | `ld_rule.py` hashes 1c1faeda at 7fbf31e77, ec42239d8, ce900b316, c236e8c12 (last change b2b67fd50); `f8_receipt.json` binds the same `module_sha256` | matches |
| 1140 | r5 PASS; merge c268e5012; finals = PINS | `round31_code_review_sol_r5.md` "CODE: PASS", 48 tests; `shop20_check.PINS` 164f0d2c / e0a25f7e / 68de30e4 equal the Linux copies in `~/balatro_backup/from_mac/jru/shop19_work/aov/runs/.../final.zip` | matches; the Mac `shasum` itself is not checked |
| 1141 | Mac minimum tests; manifests 7a0bd584 / 0ff1333a / 83a6cc52; test-only fix c236e8c12 | manifest hashes match the Linux copies in `from_mac/jru/shop19_work/aov`; `c268e5012..c236e8c12` changes `tests/test_round30.py` and notes only; `build_report.md:647-657` | matches; timestamp wrong (Wrong claims 1) |
| 1142 | `round30/retention.md` correction appended | section "Correction (24 Nov 2026)" at line 106 | resolves |
| 1143 | F7: wheel cded1ff5 = pin | `scripts/round24_replay.py:38` darwin pin; `stageF.md:20-22` | matches |
| 1144, 1148-1149, 1152 | Launch commands: F6 shadow, F5 at D = 16, F8 smoke, pilot (W 12, 8.0 h, caffeinate) | launchers `f6.sh`, `f5.sh`, `f8.sh`, `pilot.sh` in the Linux second copy: the `round31_dispatch.py` lines match the rows; `out/f6_launch_pmset.txt` (AC Power, mtime 04:03:16 SGT = row 1144 ts) | matches |
| 1145 | shop26 notice (other thread) | `round31_plan.md:342` (deals from 983000 upward inside 983000-985999) | resolves |
| 1146 | F3(a-b): union 0 of 415, 12 Hook, 33 fixtures, 0 of 600 probe plays | `facts/stageF_F3ab.md:13, 340, 350`; `/tmp/round31_f3ab/pytest_f3ab.log` (33 passed); `probe_live.log` (15 cases, `VIOLATIONS 0`); archived in `archive/round31/linux_tmp/round31_f3ab/` | matches; timestamp wrong (Wrong claims 2); /tmp pointer (Gaps) |
| 1147 | F6 PASS: 467, 334/334, 5,402 s; routes 357 / 69; levels 419 / 1 / 3; declines 12 / 10 / 1 / 1 / 2; 0.095 s, 1.082, 1.024 | `f6_check.json` (= raw); `out/f6.log` last line `active_seconds` 5401.6 | matches |
| 1148-1149 | F5 at D = 16: 100 states, 40 Ante 8 Boss, 99th value 0.109 s, median 0.058 s, 0 mismatches | `f5_d16.json` (= raw): 99th value 0.10855, median 0.05801, 40 `a8_boss`, pauses []; `f5_launch_pmset.txt` AC | matches; row 1149 was edited in place (Wrong claims 3) |
| 1150 | F8: 36/36, 408 s, r 1.0371, R 5.557 h, receipt c9ed0b4f | `f8_receipt.json` (= raw): r 1.03712, R 5.55744, S 155,686; bound hashes equal raw smoke/shadow ledger and manifest (71025e6b, 91ab93db, 78fbb86e, e116331d); `out/smoke.log` 408.05 s | matches |
| 1151 | Sol Stage F CLOSE; should-fix done | `round31_stageF_sol.md` ("STAGE F: CLOSE"; line 19: 467, 334/334, 426 comparisons); `stageF.md:123-132` | matches |
| 1152 | Pilot launch: receipt c9ed0b4f, head c236e8c12, W 12, 8.0 h | raw `pilot/manifest.json` fields; `pilot_launch_pmset.txt` AC | matches |
| 1153 | Pilot: 1,305 pass, 16,007 s, per-copy table, 152 Ante 8 Boss, Δ, s, go rule | `pilot/ledger.jsonl` 1,305 `pass`; `manifest.json` `active_seconds` 16007.2, pauses []; `pilot_check.json`; `pairs.csv` recount; go rule recomputed (N 1,432, H 25.33; r_c 6,663.6 / 6,484.6 = 1.0276; t 171,644 / 1,245 = 137.87); `go_rule.out` | matches |
| 1154 | Verdict both AGREE; recomputed go rule; CP 3.4% on 107 deals; 980481 gave 9 of 26 | `round31_verdict_sol_r1.md:21` (1,432, 25.32966); `round31_verdict_opus_r1.md:11, 101`; `closeout_facts.json` `a8_boss.deal_level_cp_upper_95` 0.0339, `largest_deal` | matches; timestamps already superseded by 1160 |
| 1155 | Hand-off; heartbeat deleted | 06db77b47 | resolves; superseded time (1160) |
| 1156 | Close-out start; merge of 2525047c7 adds one row | 9d543bc65 parents 06db77b47 + 2525047c7; `git diff --stat 06db77b47 9d543bc65` is one trail line | matches |
| 1157 | Storage: 2,256 before, 18 new, raw unchanged, ao_check counts, finalize sizes, 2,283 files, list 3644992b | `closeout/out_sha256_{before,after}.txt` (2,256 / 2,274; all 18 new under `out/{pilot,shadow,smoke}/panel{,/ckpt}`; 0 common paths with a changed hash); `ao_check.txt` (16,383 / 1,015; 5,725 / 336; 459 / 28); `finalize.txt` (473.5 → 35.8, 161.3 → 12.4, 13.4 → 1.0 MB); Linux copy `sha256sum -c` OK | matches |
| 1158 | Close-out facts and seat figures | rerun byte-identical; `closeout_facts.json`: U/need 0.2297 (q1 0.13, q3 0.42), 0.607 saved; bins 2/361, 3/41; 154 games, 545 actions (537 in the 152); 980218; routes 2,528 / 849; deal sums; end cells 606 / 475 / 323 / 273 / 241 / 236, 105 won; gap medians 0.52 (109 of 236), Bosses 0.679-0.695, Ante 5-7 Bigs 0.761-0.810 | matches |
| 1159 | Write-up | entry 71 (`site/lab_notebook.html` from line 3388), `build_results_page.round31_table`, `site/results_dashboard.html` (card numbers read from `pairs.csv`: 399 / 1,117 / 5 / +10 ...; +0.0087), README line 92, `data/round31_ld_980000/README.md` | resolves; disagreements below |
| 1160 | Correction of 1154-1155 times | 28324378c 10:17:05, bd05aec87 10:20:30, 18cf83980 10:24:38, 06db77b47 10:25:16 SGT | matches |
| 1118-1140, 1156-1160 | Row ts against the commit that added each row | all within 1 s of their commit | match |

**Sub-minute stamps (a pattern, not corrections).** Some rows were stamped by hand rather than by `scripts/log.sh`, and
their ts runs ahead of or behind the event by seconds. Line 1147: ts 05:33:00 SGT, but `f6.exit` is 05:33:21 and
`f6_check.json` 05:34:15. Line 1152: ts 05:48:00, 11 s after commit f9c4e0b3d (05:47:49) that added it, and
`pilot_launch_pmset.txt` is 05:47:54. Line 1153: ts 10:15:08, `pilot_check.json` 10:15:25. Batches: rows 1141-1144 and
1146 were committed together at 04:24:12 SGT (ab3c1ba8f), 1147-1148 at 05:35:16 (1657ba0a4), 1151-1152 at 05:47:49
(f9c4e0b3d, which also rewrote 1149). Row 1149 was first added in 405541c8e and 1150 in a3b45c550.

**Verdict council timing (brief item 6).** The files show the following, all on 24 Nov (SGT):

| Time | File or commit |
|---|---|
| 10:14:44 | `pilot.exit`, pilot `manifest.json` and `ledger.jsonl` |
| 10:15:25 | `out/pilot_check.json`: the Mac checker took about 41 s on the pilot |
| 10:16:47 | `stageP.md` committed (b746ecf85) |
| 10:17:05 | `verdict_brief.md` committed (28324378c) |
| 10:18:08 | Opus seat `pilot_rows.json`, the earliest seat file (Linux scratch, now `archive/round31/linux_tmp/round31_verdict_opus/`) |
| 10:18:17 | Opus `rows.json` |
| 10:18:35 | Sol seat `check.py` (`archive/round31/linux_tmp/round31_verdict_sol/`) |
| 10:19:25 | Opus `alllist.txt` |
| 10:20:01 | Opus `mac_check.json`, byte-identical to the Mac `pilot_check.json` |
| 10:20:30 | Sol note committed together with the stageP.md should-fix (bd05aec87) |
| 10:24:38 | Opus note and `go_rule.{py,out}` committed (18cf83980) |

No seat file is older than the brief commit, so the files do not show an earlier launch. Sol's note was committed 3 min
25 s after the brief, and the Opus note 7 min 33 s after. Sol's `check.py` reads a relative `Path("../out")`. It
asserts the pilot manifest, rebuilds the readouts and recomputes N and H (lines 122-125). Sol's note says the checker
was rerun on the Mac (`round31_verdict_sol_r1.md:16`), and the brief allowed read-only ssh. No file shows where or
whether `check.py` ran. Sol's note gives AO counts (16,383 firings, 1,015 reorder events) that were in no committed
file before it. The close-out `ao_check.txt`, written later, gives the same counts. The seats' launch and finish times
and the run location are under Not checked. The coordinator's records of the two delegate tasks (start and finish
times) would settle them.

## Wrong claims (correction rows to append)

This audit is read-only, so it appended nothing. The thread can append the rows below as written. Cells are
tab-separated, and the log helper fills `ts`. The cells are phase, decision, why, evidence, result.

1. **Line 1141 timestamp.** Its ts is 2026-11-23T19:58:00Z (03:58 SGT). The row reports the test-only fix
   c236e8c12 and the Mac job copy fast-forwarded to it, but c236e8c12 was committed at 20:01:37Z (04:01:37 SGT), 3.6
   minutes later. The row was added in ab3c1ba8f at 20:24:12Z.
   `correction	SUPERSEDES the timestamp of line 1141 (Mac minimum tests triaged, 2026-11-23T19:58:00Z): the test-only fix c236e8c12 it reports was committed at 20:01:37Z (04:01:37 SGT) and the job copy was fast-forwarded after that, so the row's events end between 20:01:37Z and 20:03:16Z (out/f6_launch_pmset.txt; the F6 shadow manifest records head c236e8c12); the row itself was committed at 20:24:12Z (ab3c1ba8f)	trail audit	git log -1 --format=%cI c236e8c12 ab3c1ba8f; ~/balatro_backup/from_mac/round31/out/f6_launch_pmset.txt mtime; out/shadow/manifest.json head	corrected`
2. **Line 1146 timestamp.** Its ts is 2026-11-23T20:40:00Z (04:40 SGT), 16 minutes after commit ab3c1ba8f
   (20:24:12Z) that added the row. The F3(a-b) probe finished at 04:17 SGT (`probe_live.log`, `probe_live.json`) and
   the fixture run at 04:14 SGT (`pytest_f3ab.log`).
   `correction	SUPERSEDES the timestamp of line 1146 (F3(a-b) PASS, 2026-11-23T20:40:00Z): the row was committed at 20:24:12Z (ab3c1ba8f); its probe finished at 20:17Z and the fixture run at 20:14Z, so the F3(a-b) result is from about 20:17-20:24Z (04:17-04:24 SGT). The /tmp evidence is archived at archive/round31/linux_tmp/round31_f3ab/ (list notes/decisions/disk/backup/round31/linux_archive_linux_tmp_sha256.txt)	trail audit	git log -1 --format=%cI ab3c1ba8f; archive/round31/linux_tmp/round31_f3ab/ file times	corrected`
3. **Line 1149 edited in place.** Commit f9c4e0b3d (21:47:49Z) rewrote line 1149. It inserted "[corrected 24 Nov: 0.058
   s, see stageF.md Corrections]" into a row that 405541c8e had committed with "median 0.054 s". The correction itself is
   right (median of the 100 times = 0.05801 s). But the trail is append-only (`show-me-your-work` SKILL.md line 49), and
   the fix belonged in a new row.
   `correction	RECORDS an in-place edit: line 1149 (F5 at D = 16) was rewritten by f9c4e0b3d at 21:47:49Z to insert '[corrected 24 Nov: 0.058 s, see stageF.md Corrections]'; as first committed (405541c8e) it read 'median 0.054 s'. The value 0.058 s is right (f5_d16.json: median of 100 = 0.05801 s; 0.054 s is the 50th value). No other Round 31 row was edited (git log -p 6ae464046..HEAD); later fixes go in new rows	trail audit; append-only rule	git show 405541c8e f9c4e0b3d -- notes/decisions/jackdaw_rust_upgrade_campaign.tsv; facts/f5_d16.json	recorded`
4. **Line 1127 and `round30/retention.md` (Round 30 close-out thread, evidence only).** The row says "owner reply 23
   Nov ~22:40 SGT". The retention section is headed "Removals done (23 Nov 2026, about 22:45 SGT ...)". Both the row
   and that section were committed in 1aef9b9b7 at 22:33:32 SGT, so both stamps are later than the commit that records
   the removals as done. This is the same kind of error as Round 30's "about 21:15 SGT".
   `correction	SUPERSEDES the times in line 1127 ('owner reply 23 Nov ~22:40 SGT') and in round30/retention.md 'Removals done (23 Nov 2026, about 22:45 SGT ...)': both were committed in 1aef9b9b7 at 22:33:32 SGT (14:33:32Z), so the owner's approval and the removals happened before 22:33 SGT	trail audit	git log -1 --format=%cI 1aef9b9b7; git log -S'Removals done (23 Nov 2026' -- notes/decisions/rust_port/round30/retention.md	corrected`

## Write-up disagreements

| File | Current text | Proposed text |
|---|---|---|
| `site/lab_notebook.html` entry 71, summary | "At the Ante 8 Boss the best last hand was worth at most about a quarter of the chips still needed." | "At the Ante 8 Boss, in the median game, the best last hand could score at most about a quarter of the chips still needed (median U / need 0.23; a quarter of games were above 0.42)." The unqualified sentence reads as every game. `closeout_facts.json` `u_over_need_first_ld_row.a8_boss_triggers`: median 0.2297, q3 0.425 |
| entry 71, "What this suggests next" | "Wider searches or more draws cannot reach a hand that is three quarters short." | "... a hand that is typically three quarters short." (same source; the median, not every game) |
| `scripts/build_results_page.py:240-241` (card) | "the best last hand was worth at most about a quarter of the chips still needed (median)" | "in the median game the best last hand could score at most about a quarter of the chips still needed". Consistent as it stands, since U is an upper bound and "(median)" is stated, but it reads awkwardly; optional |
| entry 71, Corrections | "Both recomputed at the close-out." (19.2 h at the measured factor, 20.5 h without deal 980481) | No committed file computes these: `closeout_facts.json` and `go_rule.out` lack them. They come from `advisor/round31_verdict_opus_r1.md:44, 83`. This audit reproduced them from `pairs.csv` (19.216 h; 20.50 h whether deal 980481 is dropped or set to 0). Either add them to `round31_closeout.py` or `go_rule.py`, or write "from the Opus verdict note, rechecked by hand at the close-out" |
| entry 71, "How the pilot worked" | "Re-running the checker on the Linux copy at the close-out gave the same report, key for key." | Keep, but name the evidence: no output of that rerun is committed (row 1158 is the only record). Commit the Linux output or say "(not kept; row 1158)" |
| entry 71, Costs | "388 MB with the compressed merged panels" | Row 1157 says 386 MB (Mac archive). The Linux second copy's `out/` is 386 MB by `du -sm`, and 338 + 49.2 MB of panels makes about 387 MB. Use "386 MB (Mac archive, row 1157)" |
| entry 71, failure analysis vs row 1158 | entry: "at the Big Blinds 76–82%"; row 1158: "Big blinds 0.76-0.81" | Both are right for their scope (Ante 5-8 vs Ante 5-7; `a8_big` 0.817). Entry: "at the Ante 5–8 Big Blinds 76–82%" |
| `data/round31_ld_980000/README.md`, "Zero fill" | "Every one of the 3,000 pairs not listed here is a difference of 0 by design" | "Each of the 1,695 pairs (of the 3,000) not listed here is a difference of 0 by design" |
| `README.md:92` | "F3(c) 334/334 bound checks" | "F3(c) 334/334 roll candidates covered (426 bound comparisons, 0 failures)" (`f6_check.json` `roll_coverage`; `round31_stageF_sol.md:19`) |

The other numbers in entry 71, the card, README line 92 and the data README trace to committed files:
`closeout_facts.json` (per-copy saves and blinds, cells, U/need bins and medians, Ante 8 Boss 154 / 545 / 3.4%, end
cells, gap medians, 980481, 980218), `pairs.csv` (1,245, 1,231, 3,377, per-copy discards, +0.0087, sd 0.117, 1,695
zero pairs), `pilot_check.json` (declines 28 / 13 / 4 / 2 / 1, 1,305 pass, stops), `go_rule.out` (1,432; 25.3; 45.0
/ 39.6 / 27.6 h), `f5_d16.json` (0.11 s, 0.058 s), `f6_check.json` (467, 334/334), `out/f6.log` (1.5 h), the pilot
`manifest.json` (4.45 h, no pauses), `lever_decision.md:46-47` (2.6 wins, adopt nothing likely), the code-review notes
(7, 6, 3, 2, PASS), `build_report.md:647-657` (three Mac failures), and commit times for the Costs windows. "148 KB"
reproduces with `du -k`; the file is 149,778 bytes.

## Gaps (claims with no file evidence)

- **19.2 h and 20.5 h** (entry 71, README line 92, row 1159, `stageP.md`): no committed computation (see above). They reproduce.
- **"Key for key" Linux checker rerun** (row 1158, entry 71): no committed output. `pilot_check.json` equals the Mac
  raw file, which is evidence for the Mac run only.
- **Row 1146 evidence** `/tmp/round31_f3ab/probe_live.log` is a /tmp path. It still exists, and a copy is in
  `archive/round31/linux_tmp/round31_f3ab/` (list committed at 5a1ff75ed). Correction 2 names it.
- **Live checks with no file:** row 1124 (pgrep, systemctl, ssh), 1126 (pmset), 1140 (Mac `shasum` of the finals,
  `api_available()`), 1143 (pmset; the F7 result is recorded in `stageF.md`), 1152 ("pmset 05:47 SGT", "load 1.3"),
  1155 (heartbeat deletion), 1156 (Mac du 338 MB / 4.4 GB, load).
- **Verdict seat launch times:** no file records them; see the timing table.
- **`handoff.md` header** still reads "about 10:55 SGT" at HEAD. Row 1160 supersedes it in the trail; the file is
  rewritten at protocol step 8.

(The "2 reached after an earlier save" in `stageP.md` and entry 71 does trace: `pairs.csv` has two non-Ante-8-Boss
trigger games with `a8_boss_ld_actions` > 0, copy 1 deal 980411 and copy 2 deal 980218, both Ante 7 Boss saves.)

## Not checked

- **Mac only:** the Mac archive `archive/round31/` on the Mac and its `shasum -c`, the Mac job copy being clean, the
  Mac minimum-test runs (rows 1140-1141), the Mac finals path under `shop20_work` (row 1140; the Linux copies of the
  pinned hashes exist under `shop19_work`), the Mac du figures. The Linux second copy was checked instead.
- **Script reruns other than `round31_closeout.py`:** `round31_check.py` (pilot, shadow), `go_rule.py`, F5 and F8.
  The go-rule numbers were recomputed independently.
- **Per-case play counts in the F3(a-b) probe** (15 cases seen, the "x 40" not counted), and the Hook roll-board detail
  (copy 2, deal 980267) in row 1147.
- **Rows 1161-1162** (retention, the audit launch and the Round 32 lever council): after this audit's range.
- **Verdict seats:** their launch and finish times, and where Sol's `check.py` ran.
- **Row 1125's exposure figure** (`facts/exposure.out`: Acrobat/Dusk, 4 triggers, preview = executed).
- **Thread transcripts:** not available; rows were checked against files and commits.

## Summary

Every file and commit pointer in the 43 rows resolves. Every stated sha256 matches a committed version or a raw file:
the plan's four named versions, A1, the F8 receipt and its four bound hashes, the list files, `pairs.csv`,
`closeout_facts.json`, the storage lists, the pinned models, manifests and wheel. Every result number in the table
above matches its facts file. The close-out script reruns byte-identical, and the Linux second copy verifies in full.
The committed facts JSONs equal the raw Mac outputs. The run head c236e8c12 differs from the Sol-reviewed ec42239d8
only in `tests/test_round30.py`. The go rule in `stageP.md` and `go_rule.out` is the frozen section 5 formula with its
constants and gates.

There are four wrong claims, all about time or record keeping rather than results. Line 1141's ts precedes the commit
it reports. Line 1146's ts follows the commit that added it. Line 1149 was edited in place (the correction it carries
is right). Line 1127 and `round30/retention.md` give removal times later than their commit. Nine write-up items need
small fixes, chiefly entry 71's "at most about a quarter", which drops "median". The 19.2 h and 20.5 h sensitivities
and the Linux checker rerun have no committed computation. The verdict council's files fit a launch at about 10:17 SGT
and do not show an earlier one.

AUDIT: 4 corrections
