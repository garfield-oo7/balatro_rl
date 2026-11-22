# Round 29 decision-trail audit (show-me-your-work, 23 Nov 2026 about 04:10 SGT)

Audited by the close-out child (Opus 5.5, high) on branch `round29-closeout`. Trail: the Round 29 rows of
`notes/decisions/jackdaw_rust_upgrade_campaign.tsv`, lines 991-1031 (2026-11-21T09:19:53Z to 2026-11-22T19:49:44Z),
plus this run's five rows (lines 1032-1036). Lines 1008-1010 and 1028 belong to the shop26 Stage C planning thread
and 1024 to the external audit. They were checked for evidence only.

Method: every evidence pointer was resolved against the committed files, the Linux and Mac job folders and the new
archives. Every commit named in a row exists. The numbers in the result rows were checked against the committed
readouts. The Stage B numbers were also checked against `data/round29_lhf_980000/pairs.csv`, rebuilt from the raw
outs. This audit cannot read the Round 29 thread's own transcript. It lives in another workspace's session folder,
so this note checks the rows against files, not against what the thread did turn by turn.

## What was checked

| Rows | Claim | Evidence checked | Result |
|---|---|---|---|
| 993-996 | Facts, plan council r1-r3, freeze | `round29/facts/*`, `advisor/round29_plan_{sol,opus}_r{1,2,3}.md`, `round29_plan.md` sha256 e7e6a836… | resolves; plan hash equals the freeze row |
| 997-1003, 1011 | Build, three Sol code reviews, three fix rounds, fix round 3 verified | `round29/build_report.md`, `advisor/round29_code_review_sol{,_r2,_r3}.md`, commits 487a87596, 8646ea922, 1aa10cba1, d0421c937, 85d617d2a, 639bb361c, 59c6e77fe, e1bb69cf9 | resolves; plan section 11 allows at most three review rounds |
| 1007 | Amendment A1, all Stage B chunks on the Mac | the row; `readoutB.json` `chunks` (every machine `mac`, `reassignments` empty) | consistent |
| 1012, 1015 | Smoke started 16:14Z, smoke PASS | `round29/smoke/smoke.json` (status PASS, seven gates true); status files in both archives | resolves |
| 1016-1017 | Stage A launched, GO, sizing N 1,000 | `round29/stageA/stageA.json` (PASS; P +0.0994 [+0.0502, +0.1487], sd 0.6154; exposure 217/226, 223/231, 228/240; wins 2/1, 3/1, 2/0; Delta1 -0.0674), `sizing.json` sha256 1384bb0d…, N 1,000, floor 181 | matches |
| 1018-1020 | Schedule committed, Stage B first launch, B00 check PASS | `round29/stageB/chunks.tsv` sha256 41a14432… (= readout `schedule_sha256`), `lists/B00_chunk.txt` | matches |
| 1021-1025 | Two pauses and two resumes | `stageB_status.txt` (Mac only: Mac `archive/round29/out/`, Linux `~/balatro_backup/from_mac/round29/out/`) | resolves; the pauses stopped control jobs only (council Opus r1, recounted 150 unique games in B11 and B16) |
| 1026 | Verdict HELPS, P, wins, exposure, Delta1, first F by boss | `readoutB.json` sha256 d99bef1c…, receipt d6ac05f9…; `round29_record.py check` | matches to 1e-12; all 40 chunk checks PASS, none FAIL |
| 1027 | Council PASS | `advisor/round29_verdict_{sol,opus}_r1.md`, both AGREE | resolves |
| 1029-1031 | Panel launched, secondaries, panel row | `round29/stageB/secondaries.{md,json}`, `round29/panel/panel_check.json` (PASS, 900 games, results 57781a4d…), `data/jackdaw_0.2.3/eval_summary.csv` | matches, except one sum (below) |
| 1032-1036 | This run: start, two corrections, write-up, close-out | commits 06adb286d, 401de4c45, 2bfb6e29f; `round29/retention.md`; archives' `sha256.txt` | resolves |

## Corrections made (append-only)

- **Line 1031** gives LH2RR78AOa4's panel wins as "7 / 8 / 13 = 27 of 900 (3.0%)". The sum is 28 (3.1%), as entry 66
  and `eval_summary.csv` say. Superseded by the correction row at line 1033. The thread's brief to this child repeated
  the 27. Entry 68 and the README row use 28.

## Gaps found (not corrected by a row; they are not wrong claims)

- **Lines 1004 and 1006 have an empty evidence cell.** Line 1004 records an owner message and line 1006 a thread
  launch. The owner's words are quoted in the decision cell, and the shop26 thread is named, so the claims can be
  traced. No pointer resolves them.
- **Lines 1015 and 1016 carry later timestamps than when they were written.** Line 1017 says so: they were written at
  about 17:05Z and stamped 17:25Z and 17:26Z. The Stage A launch was at 17:07:40Z. The order of events is not in doubt.
- **Status-file evidence lives outside git.** Lines 1012, 1016, 1019 and 1021-1025 and 1029 point at
  `jobs/round29/out/*_status.txt` and `jobs/round29/logs/stageB_linux_status.txt`. Once the owner approves the
  removal list, those paths stop resolving. The same files are in `archive/round29/` on the machine that wrote them
  and in the other machine's `~/balatro_backup/from_*/round29/`. `retention.md` gives the mapping.
- **This run's first four rows share one timestamp (2026-11-22T20:06:23Z).** The log helper stamps the time of writing,
  and all four were written together after the work (the run started at about 19:50Z; the first commits were at
  20:01Z). Commit times give the order.
- **`progress.tsv` names the lists and receipts by their `round29-sched` worktree paths**, which are on the removal
  list. The committed copies in `round29/stageB/lists/` are byte-identical (`diff -rq` against the worktree: no
  difference), and the readout binds them by sha256.

## Independent review

A fresh Opus 5.5 (high) reviewer that did not do the work read the trail, this run's transcript and the outputs, and
spot-checked the numbers (it reran `round29_record.py check` and recomputed the failure-analysis counts, the panel
comparison and the archive counts): no high flags, 2 medium, 7 low. Taken: the panel "74 deals" corrected to 77
deals with a differing game (74 have a non-zero copy mean); the headline's "deaths at Antes 6-8" reworded (Ante 6
deaths fall, 936 to 900); Stage A's `machine.py` 8 added to the worker disclosure; the panel's two builds disclosed
(the 540 panel games LHF never touched are identical in blinds, steps and result, rechecked here); the post-removal
rerun workaround added to retention.md; the four sha256 lists committed in `notes/decisions/disk/backup/round29/`;
the shared timestamp of this run's rows noted above. Not taken here: its medium flag M1, below.

## Attention

1. **The results page has no Round 29 card.** The Rust card tables live in `scripts/build_results_page.py`, and this
   child's brief forbids editing `scripts/`. The rebuilt page changes only its date. The card is ready in
   `round29/results_card.patch`: it applies with `git apply`, the patched script builds, and the card renders. The
   Round 29 thread applies it or decides otherwise. The page and notebook are not published (branch only, not merged
   into `main`).
2. **The wrong win count reached the brief.** Line 1031's "27" came back in the brief as a fact. Entry 68 says the
   panel tie is 28 against 28, which reads differently from "one more win". Any reply already sent to the owner with
   "27" needs the same correction.
   Entry 68 also had three claims that came from no source and were fixed after the final check: LH v2 reads hand
   identities and the exact pile contents, not the pile order; the Stage B honesty gate is structural, and the leak
   is ruled out by tests H1-H5 and the smoke's live check; "The House has the most uncertainty" is now labelled an
   untraced reading.
3. **Twelve workers on the Mac while `scripts/machine.py` printed 8 (Stage A), 9 (B00) and 10 (panel).** The plan and Round 27 used
   12. Swap stayed flat in Stage A. It changes wall time only, and entry 68 discloses it. AGENTS.md says to size
   `--workers` from `machine.py`, so a reader may expect 9 or 10.
4. **Fix round 3 was checked by the thread, not by a fourth Sol review** (line 1011). That follows plan section 11
   (at most three rounds, then the smoke at the final code). The smoke, Stage A and every chunk check then passed on
   that code. The record has no fresh review of the round 3 diff.
5. **The declared secondaries came after the readout** (line 1030). The plan declared them and the readout left them
   out, a known deferred item. They are descriptive and do not touch the verdict file. Entry 68 discloses it.
6. **Steps the Round 29 thread still owns:** the heartbeat deletion and the handoff (protocol steps 7 and 8; the
   handoff still says "descriptive panel PENDING"), the merge and publication, the results card, and the owner's
   decision on the removal list. The other Round 29 worktrees (`round29-notes` and the three T3 child worktrees of
   `round29-stageB`, `round29-panel` and `round29-secondaries`, 4.0 GB each) are not on the list. They are named in
   `retention.md` for the owner.
7. **The independent trail review was an Opus seat, not Sol.** AGENTS.md asks for a fresh GPT-6.2-Sol reviewer for
   close-outs and independent reviews, and Round 27 and shop25 used one (`advisor/round27_trail_review_sol.md`,
   `advisor/shop25_trail_review_sol.md`). This child cannot start a Sol review (T3 child rules), so the Round 29
   thread should run one, or log why not.
8. **After the removals `round29_check.py stage-b` cannot rerun as is.** `progress.tsv` is hash-bound and names the
   job and `round29-sched` paths. `retention.md` gives the workaround (recreate the old paths from the archive and a
   checkout); the record itself rebuilds from the archive.
9. **LHF is admitted only on the Round 29 routes.** The pinned code refuses LHF elsewhere, so the next experiment
   that uses LHF2RR78AOa4 as its control needs its own admission (the handoff says so; the shop26 Stage C draft
   already names LHF2RR78AOa4).

## Status note (23 Nov 2026, after the Sol trail review)

This note updates the Attention list above and leaves it as written. Source: the fresh Sol trail review
`advisor/round29_trail_review_sol.md` (GPT-6.2-Sol, TRAIL: NEEDS FIXES), checked at `402557b92`. Its fixes are applied on
branch `round29-trailfix`.

- **Item 1 (no Round 29 card) is resolved.** The card is in `scripts/build_results_page.py` and in the generated
  `site/results_dashboard.html` on `main` at `402557b92`. The trail fixes changed only its short text ("HELPS on blinds",
  the unresolved win effect, and the panel's win difference next to its paired gain).
- **Item 6 (steps the thread still owns) is partly resolved.** The card, the merge and the handoff are done. The
  handoff now records HELPS on blinds, the complete panel and the heartbeat state. The removal list in `retention.md`
  still waits for Agam's approval.
- **Item 7 (the review was an Opus seat) is answered by the Sol trail review above.**
- **Pause and launch evidence after cleanup.** The evidence cells cite these status files under `jobs/round29/`,
  which the removal list takes away. Their kept copies:

  | Log lines | Cited file | Kept copies |
  |---|---|---|
  | 1012 | `out/smoke_{mac,linux}_status.txt` | Linux `archive/round29/out/` (both); Mac `archive/round29/out/smoke_mac_status.txt`; Mac `~/balatro_backup/from_linux/round29/out/smoke_linux_status.txt` |
  | 1016 | `out/stageA_status.txt` | Mac and Linux `archive/round29/out/` |
  | 1019, 1021-1023, 1025 | `out/stageB_status.txt` (Mac only) | Mac `archive/round29/out/`; Linux `~/balatro_backup/from_mac/round29/out/` |
  | 1019 | `logs/stageB_linux_status.txt` (Linux only) | Linux `archive/round29/logs/`; Mac `~/balatro_backup/from_linux/round29/logs/` |
  | 1029 | `out/panel_status.txt` (Mac only) | Mac `archive/round29/out/`; Linux `~/balatro_backup/from_mac/round29/out/` |

  The sha256 of each is in `notes/decisions/disk/backup/round29/`. The Stage B file holds both PAUSED lines (04:19:37Z
  and 12:43:03Z 22 Nov) and the WAIT_AC line before the first resume. Line 1024 is the external audit's row.
- **Twelve workers against machine.py's 10 at the panel launch** (campaign log line 1029). Entry 68's disclosure
  "Twelve workers on the Mac" and the archived `panel_status.txt` first lines ("W=12" and "9.6 GB available -> 10
  workers") record it.
- **Item 4 (fix round 3).** Entry 68 now says that the thread checked fix round 3 against Sol r3's text and that the
  final smoke followed at that code (campaign log line 1011, then the smoke rows).
