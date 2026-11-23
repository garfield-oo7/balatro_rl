# Round 30 decision-trail audit (show-me-your-work, 23 Nov 2026 21:10 SGT)

Audited by an Opus 5.5 (high) child of the Round 30 close-out thread, in worktree `round30-notes` (branch `round30`,
head 928cb6367). Trail: `notes/decisions/jackdaw_rust_upgrade_campaign.tsv` lines 1042-1109 (2026-11-22T20:42:06Z to
2026-11-23T12:55:36Z), 68 rows. 63 rows belong to the Round 30 threads (start rows at 1042, 1056, 1084 and 1106).
Lines 1055, 1062, 1070 and 1105 belong to the shop26 Stage C thread and line 1071 to the Round 29 thread. Those five
were checked for evidence only.

Method. Every evidence pointer was resolved against committed files, the commits named in rows (`git cat-file`), and
the raw files on Linux in `archive/round30/` and `jobs/round30/`. Every sha256 stated in a row was recomputed against
every git version of its file. The result and verdict numbers were checked against `round30/stageA/stageA.json`,
`round30/smoke/smoke.json`, `round30/closeout/closeout_facts.json`, `round30/facts/*` and `round30/power_check.out`.
Two diagnostics were rerun: `scripts/round30_closeout.py` with `--out` in a scratch folder (its output equals the
committed `closeout_facts.json` in every key except the input paths), and `public_view.digest()` (7d6e2895, the
pinned obs v2 digest). `round30_check.py` was not rerun. No game was played. The Round 30 thread transcripts live in
other session folders, so rows were checked against files, not against what each thread did turn by turn. The Mac
was unreachable, so claims that need Mac files are listed under "Not checked: Mac only".

## What was checked

| Rows | Claim | Evidence checked | Result |
|---|---|---|---|
| 1042, 1056, 1084, 1106 | Thread start rows: state matches the handoff, nothing running | `handoff.md` at 0c1c833b4, 004019d3f and 2b520bfb1; commits 690998521, 13fefb4fa, ca57a1c44, 93b5e4c68 exist; 93b5e4c68 adds only shop26's notice on top of 2b520bfb1 | resolves; the live checks (systemctl, pgrep, ssh) leave no file |
| 1043-1045 | Lever council r1 and r2, PASS on option (c) | `round30/lever_brief.md` sha256 5eca343d... and `lever_brief_r2.md` d186e277... (both current, committed e007beadf and cc85bd521 before the notes); `advisor/round30_lever_{sol,opus}_r{1,2}.md` (r2: Sol AGREE, Opus VERDICT: AGREE at line 201); Opus r1 line 81 gives the control Ante 8 table Leaf 38/57, Bell 35/55, Heart 16/62, Acorn 12/71, Vessel 3/55; Sol r1 line 21 gives 241 of 947; `voucher_rule.py:36` lists `v_directors_cut` in EXCLUDED; `compat_env.py:11` skips type 21 | resolves |
| 1046-1049 | Facts plan v1, v2, v3, freeze; plan council r1-r3 | `facts_plan.md` hashes efb9f462 (0e067bc31), 79ee0e50 (f23c77c21), 41c7d0b8 (3eaafa5d2), a3a4c773 (75fd3811a, current); `facts_plan_council_brief.md` 2d2d618e; `advisor/round30_factsplan_{sol,opus}_r{1,2,3}.md` (r1, r2 DISAGREE both; r3 AGREE both); Opus r1 lines 45, 48, 137 (66/61/85, 109 of 1,800, 93 of 300); `native/.../table.rs:33-34,144-146` drop types 21 and 22; first F1, F4, Track S and block-check outputs were committed after the freeze commit (07:05 to 07:11 SGT against 05:47 SGT; Track S at 05:56 SGT) | resolves; every hash matches its version |
| 1050 | Track D gates PASS, F4 +0.39555, 533 buy, 51 reroll 13/13/25 | `facts/trackD.json` gates (34,400 cells; 12,917 visits; deal cells 300/299/297/293/276/194/96/45; 3,000 + 1,282 games, 0 failures, 0 redeem; 1,220/3,000 = 40.67%; F2 items 1-5 PASS on 988006); `f4.json` (533, 17.77%, 51, 13/13/25, gate a +0.39555, b +0.48827; bootstrap 2.5-97.5% +0.228 to +0.587, 13.3% below +0.3); `trackD.md` lines 35-50 (63 refs, 783 hits), 103 (0 skipped blinds), 110 (40.33%); commit 6e5b0be5e | matches |
| 1051 | Track S: no candidate passes; findings | `facts/trackS.md` lines 66, 108-109, 151-162, 186-187 (1,882 games; E_max 0.288 < 0.363; median 23% vs 45%; 98 of 241; $28 vs $29; 59% vs 55%; 146 of 154); commits ac0644196, 2bbc6be01 | matches, except one wording point (Gaps) |
| 1052-1054 | Owner notice; no separate Stage F result round; hand-off | `facts_plan.md` section 4; `handoff.md` at 0c1c833b4 (committed 00:02:39Z, before the hand-off row) | the notice and the recomputations have no file (Gaps) |
| 1057 | Interim entry 69 | `site/lab_notebook.html` entry `round30-dc-facts` (line 3259): 95% to 62%, 0.33/0.23/0.12, 34,400, 12,917, 40.7%, 13%, +0.488, 482 of 533, 45 deals, Blank, item 8; it now carries the "Superseded by entry 70" pointer | matches |
| 1058 | Power check | `round30/power_check.out`: 386 offered deals, share 0.407, sd 0.0807/0.0909/0.1541, 540/685/1,969 deals and 7.9/10.0/28.7 h at +0.396, 942-1,194 deals and 13.8-17.4 h at +0.3, 15/1,282 | matches |
| 1059-1064 | DC plan v1-v4, council r1-r3, freeze | `round30_plan.md` hashes 8f50f7a3 (5ca477c2c), 58171811 (001d89edf), f28e6a50 (9c4f16113), 8484b832 (f6b0baa46, current); briefs dbcedc33, 2fae37bf, 4cf92c2d; `advisor/round30_plan_{sol,opus}_r{1,2,3}.md` (r3: Opus AGREE, Sol DISAGREE); AOV recount from `data/shop19_aov970000/shop_baseline/*/aov_redemptions.csv` and `runs.csv`: 3,728 redemptions, 2,087 games, 45 baseline wins, 55 flips (2.64%); `shop25_check.py:557` checks `rr_steps` through `q("steps")`; `round30_block_check.refs_scan` exists (line 148) | matches; the 953000-955999 refs-scan output (116 hits) is not committed (Gaps) |
| 1065-1069 | Build v1 stop, A1 drafts, A1 council, A1 in effect, build v2 | `build_brief.md` v1 prefix f3981db2 (0ad0c2630), `rescan_brief.md` bc07c722; `amendment_A1.md` 51ea31ed (211b3c202), f95480a4 (20e4bc8ba), 33b514f4 (cb790190b, current); A1 briefs e1d09990, 749e5a78; `build_stop/proto_reroll.out` (Bell to Leaf, $72 to $62, step 93 to 94, cap 601, agent steps 93); `compat_env.py:57`; `public_view.py:438-460`; `trackD.md:152-156`; `advisor/round30_A1_{sol,opus}_r{1,2}.md` (r1 DISAGREE, r2 AGREE); commits 28e00b1f8, 9d33d6b52; `dc_rule.py` first committed at 2e2fd8c61, after A1 took effect | matches |
| 1072, 1076 | Relays (Round 29 removals; Mac back online) | commits ed7163e83, 7d6e3db09; line 1076 has evidence "-" | 1072 resolves; 1076 has no pointer (Gaps) |
| 1073 | Freeze-time rescan PASS | `facts/block_rescan_freeze.{md,json}`: 70 refs, times, new keys by class (round30_candidate 9,365 of which 6,004 and 3,002, trackD_scan_output 122, offset_short 36, shared note 8, plan 4, build guard 6, hand_listed 4); Linux copies of Track D's and the rescan's `mac.json` both hash d92dcd00; `archive/round30/rescan/` 8 files sha256 OK | matches; the row leaves out the one new `step_count` key, which the note explains |
| 1074-1083 | Build v2, Sol code reviews r1-r3, fix rounds 1-3, merge, hand-off | commits f66ff3150, cb66469d7, ad9c2734a, 0ca06cc34, 323705a41, 0d328c9f7, a821a5a2b, a2733edc3, 242725f3b (merges a821a5a2b); `advisor/round30_code_review_sol_r{1,2,3}.md` (all NEEDS FIXES; r2 lines 31, 42 give the 8 leaked-env failures); `build_report.md` sections Fix round 1-3; `boss_list_983000_985999.tsv` c2986f76; 323705a41..a821a5a2b changes only `round30_block_rescan.py`, `tests/test_round30_check.py` and `build_report.md`; no `native/` or V2 source diff since f6b0baa46 | matches, except the deviation count in line 1074 (Corrections) |
| 1079, 1100 | Round 27 and 28 removals; Linux /tmp cleanup | `round27/retention.md:68`, `round28/retention.md:61` (165.35 to 174.34 GB free) | 1079 resolves on the Linux side; 1100's checks are live commands with no file |
| 1084-1088 | Job copies, Mac tests, both smokes launched | `jobs/round30/run` is a clean detached worktree at d75ca286b; a821a5a2b..d75ca286b changes no file under `scripts/`, `tests/` or `native/`; model sha256 164f0d2c / e0a25f7e / 68de30e4 and manifests 7a0bd584 / 0ff1333a / 83a6cc52 equal in `~/balatro_backup/from_mac/jru/shop19_work/aov/` and `jobs/round30/run/runs/`, and equal `shop20_check.PINS`; `tests/test_round30.py:700` (pin check with a "linux" lambda) and `:773` (`out_platform == "linux"`); Mac wheel cded1ff5 is the pinned darwin wheel (`scripts/round24_replay.py:38`); smoke status files (machine.py 8 on Linux with W=6; machine.py 13 on the Mac with W=11, AC Power) | matches; `mac_tests.log` is Mac only (below) |
| 1089 | Smoke PASS | `round30/smoke/smoke.json` sha256 8a199b44, receipt cff1586e, list a37551d5; coverage 6 purchases and 2 rerolls per copy; 18 qualified, 6 not; diagnostic 7/375, 1/308, 3/400; reconciliation 18, 0 differ; seconds Mac 108.2 / 104.8 / 162.6 / 221.4, Linux 297.8 / 289.3; walls 307 s and 1,330 s; Mac crash marker 504c02b3 on Linux; smoke outs c11d9502 (Mac) and 6f67c841 (Linux) equal `inputs.outs`; the receipt was written at 07:46:16Z, before the Stage A launch at 07:46:33Z | matches |
| 1090-1093 | Stage A launch, battery pause, timer, resume | `stageA.sh` sha256 654c42e4 (31f22b76f); `stageA/stageA_status.txt` (machine.py 12 at 11.0 GB, AC Power at launch, PAUSED 08:21:35Z, RESUMED 09:57:39Z, paused 5,764 s) | matches; see the load note under Gaps |
| 1094-1099, 1101 | Games done, timing council, A2, A2 build, A2 review r1, fix round 1 | `stageA_status.txt` (wall 12,374 s, active 1.8361 h, 39 / 33 / 39 files); `archive/round30/check/stageA_copy.txt` (SHA_OK, one marker per crash dir); `stageA.json` `pause_correction` (12 spanning games, raw 5,809.6 to 6,002.4 s; t 122.43 vs 252.20; skip 118.99; rerun 98.77; factor 1.049 raw, 1.096 corrected; 12,374 x 12 / 72,381.5 = 2.051); `advisor/round30_timing_{sol,opus}_r1.md` (AGREE A; Opus line 108 gives +8.54 h at N 1,450); `amendment_A2.md` 8491f49c, timing ce3f6ff8, status bdbd75c2 (ae9979ebe); `advisor/round30_a2_code_review_sol_r1.md` (NEEDS FIXES); commits 0094b0a49, f4649386e, 0888a9bda; d75ca286b..9c0f6be65 changes only `scripts/round30_check.py` and `tests/test_round30_check.py` | matches |
| 1102 | Stage A check PASS, S2 fires | `stageA/stageA.json` ff7da44a and `sizing.json` 72166bda (equal to `archive/round30/check/`); H_A -0.0357 [-0.0664, -0.0049], sd 0.496, per copy -0.003 / -0.040 / -0.064; R_c 14/16/22 vs 6.5/6.5/12.5; N 950, M 32, T 16.43 h council; raw T 22.02 h council; s_A 0.0960 over 386; purchases 186/177/170 and by ante; cash 77.3 vs 88.8 (median 29.5 vs 33.0); interest 659 (1.24); RR rerolls 3,422 vs 4,034; 40.2% differ; obs-bit 1.2/0.6/0.7%; W_A +0.0013 [-0.0024, +0.0050]; 12/1 and 2/9; checker copy `jobs/round30/checker` at 9c0f6be65; all 599 played deals lie in 980000-980999; list hashes equal `inputs.lists` (533, 30, 36 lines) | matches |
| 1103-1104 | Verdict council PASS STOP; hand-off | `advisor/round30_verdict_{sol,opus}_r1.md` (both AGREE STOP; Sol line 6 and Opus lines 20-35: -0.03567 [-0.06643, -0.00490], sign-flip p 0.011, bootstrap [-0.068, -0.006], 0 dead ends, the 12 spanning games net +1; Opus lines 55 and 162: 23 of 34, Leaf p about 0.05, 27 of 52); `handoff.md` at 2b520bfb1 | matches; one time stamp is wrong (Corrections) |
| 1107 | Close-out facts | `closeout/closeout_facts.json` (reproduced by the rerun): -107; by buy ante +3 (2 games), -20, -82, -14, +2, +3, +1; by cash -71 (384), -21 (92), -15 (36), 0 (21); lost by end ante 62/75/108/58/7; 27 of 52 (23 + 4); 0 mismatches on 52 games, 34 deals; 312/604 = 51.7% and 893/1,799 = 49.6%; wins 105 / 109; listed arrivals 29/212, 40/210, 21/158, 19/52; control 43; Opus's table (verdict lines 145-150) covers 531 games and sums to -110; one-sided binomial P(X >= 23 of 34) = 0.0288 | matches |
| 1108 | Write-up | entry 70 (`site/lab_notebook.html` lines 3316-3389), README line 91, `scripts/build_results_page.py` lines 251-262, `site/results_dashboard.html` (one-line diff in bc7880076) | resolves; disagreements listed below |
| 1109 | Storage, Linux side | `archive/round30/sha256.txt` 174 lines, sha256 -c OK, list sha256 2fbe6ab3; `trackD/` 47 OK; `rescan/` 8 OK; `jobs/round30/{out,from_mac,check,crash}` byte-equal to the archive (`diff -rq`); seven named worktrees clean at the named heads; `retention.md` | matches; the Mac side is pending |
| 1055, 1062, 1070, 1105 | shop26 Stage C notices (evidence only) | `shop26/stageC_prereg.md` lines 172-174 (native/ hold lifted) and 193-194 (blocks released, 988006 and 980000-980999 spent) | resolves; line 1105 repeats a wrong time |
| 1071 | Round 29 removals (evidence only) | `round29/retention.md:128` and 153 (28.16 to 23.86 GB, jobs 12.83 to 8.42 GB) | resolves on the Linux side |

## Corrections made (append-only)

This audit is read-only, so it appended nothing. The rows below are proposed for the thread to append as written
(tab-separated, ts left for the log helper). Cells are phase, decision, why, evidence, result.

1. **Line 1074** says "11 deviations and open points in round30/build_report.md". The report at f66ff3150 numbers 14
   items (lines 59-93). Sol r1 says so at `advisor/round30_code_review_sol_r1.md:37`, and line 1075 rules on 1-14.
   Proposed row:
   `correction	SUPERSEDES line 1074 (count only): build_report.md at f66ff3150 lists 14 numbered deviations and open points, not 11; Sol r1 ruled on all 14 (1-9 and 11-14 accepted, 10 changed), as line 1075 says	trail audit	git show f66ff3150:notes/decisions/rust_port/round30/build_report.md lines 59-93; advisor/round30_code_review_sol_r1.md:37	corrected`
2. **The "about 21:15 SGT" stamp.** `handoff.md` (header at 2b520bfb1) says "updated 23 Nov 2026 about 21:15 SGT". The
   commit is 20:43:54 SGT, and line 1104 is 12:43:53Z. `round30/retention.md` says "about 21:15 SGT"; commit 928cb6367
   is 20:55:36 SGT, and line 1109 is 12:55:36Z. Line 1105 (shop26) repeats "~21:15 SGT" for the notice, but that row
   itself was written at 12:44:46Z (20:44 SGT). This is the third SGT slip in the Round 30 handoff header: commit
   60dd6144a changed "about 12:30 SGT" to "about 09:00 SGT", and 7862b13b4 changed "about 10:40 SGT" to "about 10:25
   SGT". Proposed row:
   `correction	SUPERSEDES the time in line 1105 and in the headers of handoff.md (2b520bfb1) and round30/retention.md (928cb6367): the run thread's handoff and notice were written about 20:43-20:44 SGT, not about 21:15 SGT; retention.md was written at 20:55 SGT	trail audit	git log -1 --format=%cI 2b520bfb1 (20:43:54+08:00) and 928cb6367 (20:55:36+08:00); log line 1105 ts 12:44:46Z	corrected`
3. **Line 1051** says `trackS_candidates.md` was "committed alone at 2bbc6be01". That commit also adds `trackS.json`
   (3,688 lines) and `scripts/round30_tracks.py`. The json at 2bbc6be01 has no `candidates` key (keys: inputs,
   plan_sha256, reach, readout, tool, unknowns), and its text holds none of the strings "candidate", "trigger",
   "E_max" or "f_save"; the candidate counts came in e02d2864d. So the substance holds (the list came before any
   trigger count) and only the word "alone" is wrong. Proposed row:
   `correction	SUPERSEDES wording in line 1051: trackS_candidates.md was committed at 2bbc6be01 together with the overall readout (trackS.json, no candidates key) and scripts/round30_tracks.py, not alone; the candidate counts first appear in e02d2864d	trail audit	git show --stat 2bbc6be01; git show 2bbc6be01:notes/decisions/rust_port/round30/facts/trackS.json keys	corrected`
4. **Missing row: A2 code review r2 and A2 in effect** (a gap, not a wrong claim). Proposed row:
   `advisor	Round 30 A2 code review r2 (fresh Sol, xhigh priority) of f4649386e: CODE: PASS, no blocking and no open should-fix; t3/round30-a2-timing merged into round30 at 3f157380e (12:33:44Z) and the review committed at 9c0f6be65 (12:33:52Z); A2 in effect from then, before round30_check stage-a wrote its outputs (12:34:44Z)	A2.2 (in effect after its tests and one fresh Sol review)	advisor/round30_a2_code_review_sol_r2.md; commits 3f157380e, 9c0f6be65; mtime of jobs/round30/check/stageA.json	in effect (recorded late)`

## Gaps found (not wrong claims)

- **No row records A2 taking effect** (proposed row 4). Line 1101 ends with "Fresh Sol code review r2 delegated" and
  line 1102 already runs the checker "at 9c0f6be65 = round30 with A2 merged". The order is sound: the merge
  (3f157380e, 12:33:44Z) and the CODE: PASS commit (9c0f6be65, 12:33:52Z) precede the readout files in
  `jobs/round30/check/` (12:34:44Z).
- **The verdict council brief is not named in any row.** `round30/verdict_brief.md` was committed at cc98b16a8
  (12:35:57Z) before the verdict notes (9fc81ae3e). Every earlier council row named its brief, most with a sha256.
- **Evidence with no committed file.** Line 1053 cites "scratchpad probe_visits.txt". Line 1063's refs scan of
  953000-955999 (116 hits) has no committed output. Line 1052 cites "thread reply" (owner notice), and its stated
  time, "about 06:40 SGT ... after the facts-plan council r1", cannot be checked (r1 was logged at 05:33 SGT, the
  freeze at 05:47 SGT). Lines 1076 and 1086 have "-" as evidence. Lines 1043, 1046, 1053, 1107 ("item 6") and 1108
  ("item 13") cite the advisor tool, which leaves no file. Lines 1042, 1056, 1084, 1094, 1100 and 1106 rest on live
  commands (systemctl, pgrep, ssh, df, lsof). Lines 1085, 1090 and 1104 cite a T3 heartbeat that leaves no file here.
- **Thread recomputations by hand.** Lines 1044, 1050 and 1053 report thread checks from scratch scripts. The
  committed outputs they confirm (trackD.json, f4.json, the lever notes) do match, but the checks themselves cannot be
  rerun from the repo.
- **Line 1090 load.** It says the Mac had load 0.4 and "memory_pressure 80% free" before launch. The archived status
  line at the launch shows load averages 0.52 0.75 1.46 and no memory-pressure line. The 0.4 probably comes from an
  earlier ssh check that was not kept.
- **Line 1102 labels.** "summed copy differences -1:10, 0:365, +1:9, +2:1, +3:1 (21 non-zero deals)" is the
  distribution of summed *win* differences over the 386 offered deals (`scripts/round30_check.py:1149-1152` and 1168), not of
  blinds. It sits next to s_A, which is also a win spread, so the row is right, but a reader can take it for H_A
  (Opus counts 130 non-zero deals for H_A). "Ante 8 entry cash" is the JSON key; the code reads `entry_dollars` at
  the Ante 8 Boss row (line 1127), which is what entry 70 says.
- **Start rows name no ts range or session id.** The skill asks each `start` row to name the ts range of earlier rows
  it did not write and to cite its run. Lines 1042, 1056, 1084 and 1106 name the launching thread and the handoff time
  instead.
- **Status markers not copied.** The Mac `*_DONE` and `stageA_WAIT_AC` markers were not copied to Linux. Line 1092
  cites `stageA_WAIT_AC present`; the archived `stageA_status.txt` keeps the PAUSED and RESUMED lines, which carry the
  same facts.
- **Cited paths on the removal list.** Rows cite `jobs/round30/...`, which `retention.md` asks to remove. Kept copies:

  | Line | Cited file | Kept copies (all byte-equal, checked with `cmp`) |
  |---|---|---|
  | 1085 | `jobs/round30/out/smoke_linux_status.txt` | Linux `archive/round30/out/`; git `round30/smoke/smoke_linux_status.txt` |
  | 1088 | Mac `jobs/round30/out/smoke_mac_status.txt` | Linux `archive/round30/from_mac/out/`; git `round30/smoke/smoke_mac_status.txt` |
  | 1089 | `jobs/round30/check/smoke_check.log`, smoke readout and receipt | Linux `archive/round30/check/`; git `round30/smoke/` (readout, receipt) |
  | 1090-1094 | Mac `jobs/round30/out/stageA_status.txt`; `jobs/round30/from_mac/out/stageA_{status,timing,wall}.txt` | Linux `archive/round30/from_mac/out/`; git `round30/stageA/` |
  | 1094 | `jobs/round30/check/stageA_copy.txt` | Linux `archive/round30/check/` |
  | 1102 | `jobs/round30/checker` (worktree at 9c0f6be65); readout, sizing, checker log | commit 9c0f6be65; Linux `archive/round30/check/`; git `round30/stageA/` |
  | 1050, 1073 | Track D job folder; rescan `jobs/round30_rescan/` | Linux `archive/round30/trackD/` (47), `archive/round30/rescan/` (8) |
  | 1085, 1087 | Mac `jobs/round30/out/mac_tests.log` | **none**: one copy, on the Mac, inside a folder on the Mac removal list |

## Not checked: Mac only

- `mac_tests.log` (lines 1085, 1087: 101 passed, 2 failed in 166 s). The two failing test lines exist and do hardcode
  "linux" (`tests/test_round30.py:700`, `:773`). Retention step 1 must copy this file before any Mac removal.
- The Mac finals at `archive/jru/shop20_work` (lines 1084, 1085). Their Linux counterparts match the pins.
- Equality of the Mac smoke crash marker before and after transfer (line 1089). The Linux copy hashes 504c02b3.
- Live Mac state: 15 checkpoint files and process state T at the pause (1091), the WAIT_AC marker (1092), the
  checkpoint line count at the resume (1093), `~/jru` present (1081), Mac idle and pmset at launches beyond the lines
  kept in the status files (1042, 1056, 1084, 1088, 1090).
- The Mac sides of the Round 27, 28 and 29 removals (lines 1071, 1079) and of the rescan's Mac scan (line 1073; the
  Linux copies of both `mac.json` files are byte-identical).
- The F1 validity 2 recheck "from the Mac originals" (lines 1050, 1053). The Linux copy of the 36 probe games is in
  `archive/round30/trackD/shop19_full2/`.
- The whole Mac storage step (line 1109 says it is pending).

## Write-up disagreements

Entry 70 (`site/lab_notebook.html` lines 3316-3389), the README row (line 91) and the card
(`scripts/build_results_page.py` lines 251-262) agree with `stageA.json` and `closeout_facts.json` on every number
checked: H_A, per copy, S1-S3, W_A, the 12/1 and 2/9 splits, both by-boss tables (control 105/341, kept 90/284,
rerolled 19/52; rerolled pairs 8/43 vs 19/52), the buy-ante table, cash bands, interest, RR rate 0.48 vs 0.52, end-ante
losses, Ante 8 Boss cash, reroll replica shares, the binomial p, 27 of 52, A2 hours, game counts and times. These
differ:

1. **Entry 70, line 3376:** "Spending $10 there [Antes 3-5] cost about a fifth to half a blind per game." Per game
   it is -0.21 at Ante 3, -0.51 at Ante 4 and -0.10 at Ante 5 (`closeout_facts.json` `by_buy_ante`). Correct: about a
   tenth to half a blind.
2. **README line 91:** "the 107 lost blinds ...; by buy ante 3: -20, 4: -82, 5: -14, 6-8: +6". The parts sum to -110.
   Ante 2 (2 games, +3) is left out, the same omission line 1107 found in Opus's table.
3. **Card, line 262:** "purchases at Antes 3-5 lost 116 blinds, Antes 6-8 gained 6". It also leaves out Ante 2's +3.
   It states no total, so nothing contradicts it, but the three parts do not sum to the -107 of H_A.
4. **Card, line 259:** the row labelled "Mean of the copies (1,000 deals)" shows totals (533 purchases, 52 rerolls,
   14 / 10 wins gained and lost), not means.
5. **Entry 70, line 3327:** "No game hit a dead end or the step cap." This comes only from the Opus verdict note
   (`advisor/round30_verdict_opus_r1.md:33`). Neither `stageA.json` nor `closeout_facts.json` holds it, and the
   entry's note (line 3318) says its numbers were recomputed by a committed script. That note covers the failure
   analysis only, so this is a sourcing gap, not a false claim.
6. **Entry 70, "What this suggests next":** "Track S: 146 of 154 Ante 7 losses with discards left". Track S counts
   Ante 7 Big losses in the LHF world (`trackS.md:108-109`). Correct: "Ante 7 Big losses".
7. **Entry 70, Costs:** "Raw outs about 14 MB; the record in git is about 1 MB." The raw outs check out (`du`: 14 MB
   in `archive/round30/from_mac`, 0.6 MB in `out`). The git record does not: `round30/stageA`, `smoke`, `closeout` and
   `lists` hold about 0.1 MB (apparent size), and the whole `round30/` folder 5.8 MB, 5.0 MB of it the facts stage.
   Neither is about 1 MB. Name what "the record" covers, or give one of those sizes.

## Independent review

Not part of this child's brief. The close-out thread runs a fresh GPT-6.2-Sol trail review on this note next.

## Summary

Every pointer in the 68 rows that names a file or a commit resolves. The rows listed under Gaps rest on pointers that
leave no file (live commands, a thread reply, the advisor tool, a scratchpad file, "-"). Every stated sha256 (31 file
versions plus the model, list, marker and raw-file prefixes) matches a committed version or a raw file. Every named
commit exists. Every result and verdict number matches its readout, and the close-out facts reproduce exactly.

The play path and the checker are the reviewed code. d75ca286b differs from the reviewed a821a5a2b only under
`notes/`. The Stage A checker at 9c0f6be65 differs from d75ca286b only in `round30_check.py` and its test, reviewed
by Sol (A2 r1, r2). No `native/` or V2 source changed since the plan freeze. Two launchers sit under `notes/` and no
review row covers them: `round30/smoke.sh` (in d75ca286b) and `round30/stageA.sh` (31f22b76f). Their outputs passed
the checker's gates.

The five archived outs (599 Stage A games, 24 + 24 smoke games) hold only deals in 980000-980999. The build and fix
round games (lines 1066, 1077, 1080: probe 988006 and deals 980003, 980059, 980066, 980067, 980075) left no archived
out, so "released unplayed" for 983000-985999 and 953000-955999 rests on those rows and the code guards for them.

Three claims are wrong: the deviation count in line 1074 (14, not 11), the "about 21:15 SGT" stamp (handoff,
retention.md, repeated in line 1105), and the word "alone" in line 1051. One decision has no row: A2 code review r2
PASS and A2 taking effect. Seven write-up lines need small fixes. One raw file, `mac_tests.log`, has no second copy.
