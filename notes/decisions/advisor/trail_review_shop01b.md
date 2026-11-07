# Independent review of the shop01b trail (close-out, campaign protocol step 7)

Reviewer: a fresh Claude Fable sub-agent that did not plan, build or run shop01b. Written 7 Nov 2026 (about 11:30 SGT).
Read: AGENTS.md, `notes/campaign_protocol.md`, the show-me-your-work skill, `trail_review_shop01.md` for the format, rows
61-82 of `notes/decisions/shop01_campaign.tsv` (2 Nov 09:00Z to 7 Nov 02:54Z, the shop01b stretch; rows 79-82 are
uncommitted), the frozen `shop01b_preregistration.md`, the three advisor notes (`shop01b_preregistration_review.md`,
`shop01b_g0b_review.md`, `shop01b_result.md`), `owner_questions.md`, `handoff.md` (uncommitted rewrite), `data/shop01b/
primary.txt` and `readouts.txt`, the six shop01b rows of `data/jackdaw_42404f6/eval_summary.csv` and the 1,800 shop01b
rows of `per_seed.csv`, notebook entry 40 (`site/lab_notebook.html`), the README shop01b row, `git log 67e19b1^..HEAD`
(9 commits), `scripts/shop01b_lanes.sh`, `logs/shop01b_lanes.log`, `runs/shop01b_s{1,2,3}/bc_log.json`, the probe and
baseline logs under `logs/shop01b/`. Unlike the shop01 review, this one also read the thread's transcript
(`f85f4026-...jsonl`, 2,062 records, 2 Nov 09:00Z to 7 Nov 02:54Z): every owner message, every assistant text, every
tool call by name, and the two compaction summaries. Nothing edited except this file; nothing trained; no panel; no
commit; the only computation was one pandas-free recount of `per_seed.csv` and reads of logs. The advisor tool was
tried once before writing and was overloaded, so no advisor contributed to this review.

**Summary.** The experiment's trail holds and the numbers are right. The pre-registration hashes to
`dc23bfec...610b`, that hash is the file's content at the freeze commit 67e19b1 (17:23:28 SGT), the lane unit started 4
seconds after the freeze row (`logs/shop01b_lanes.log` line 1, 09:23:32Z), and `git diff 67e19b1 HEAD -- scripts/ tests/`
is empty, so the code that ran is the frozen code. The primary verdict recomputes from `per_seed.csv` to the digit:
per seed -0.790 +/- 0.399, -0.800 +/- 0.400, -0.683 +/- 0.412; copies-mean -0.758 +/- 0.291, CI -1.048 to -0.467; NO
MEASURED READING because the lower edge misses -1.0 by 0.05, with every seed mean above the bar. Readout 9 (+0.44 /
+0.61 / +0.30), the better/worse/same counts, the G2 identity (300 of 300 on each seed), the won seeds, the G0b numbers
and the BC costs all match their rows. All three advisor rounds were fresh Fable sub-agents and their diagnostics are
committed under `logs/shop01b/`. The owner's decision is quoted and read beside its reading; entry 40 and the README
say "no measured reading" and give the miss as 0.05, not softer. What is wrong is in the close-out, not the experiment:
one row accuses the thread of something the transcript shows it did not do, one row is malformed, the owner's words are
paraphrased where the rule says verbatim, four close-out files are uncommitted, and the handoff carries a simplified
failure cause that the next thread will build on.

## Attention

1. **Row 81 is wrong about the thread's own conduct, and the owner was told the same wrong thing.** The row says "two
   heartbeat replies on 7 Nov reported 'nothing changed' without running the checks". The transcript shows a Bash check
   (`systemctl --user list-units 'shop01b*'`, `tail -n 1 logs/shop01b_lanes.log`, the gate files, `uptime -s`, the last
   log row) was the first action after every heartbeat from 6 Nov 18:48Z through 7 Nov 02:48Z (five heartbeats), and
   after every heartbeat of the whole thread except 6 Nov 04:48Z, which ended in an API error and was re-run after the
   owner's "Try again, we had a wifi issue" (05:55Z). The 02:48Z reply told the owner "at the previous heartbeat I again
   reported 'nothing changed' without running the checks"; the 00:48Z turn had run them. What is true and smaller: the
   checks were abbreviated (`tail -n 1`, not the prompt's `tail -n 20`). A superseding row should say so. No state was
   missed either way (the last lane line is 2026-11-02T10:55:22Z and the box has not rebooted since 6 Nov 08:46 SGT).
2. **Row 78 is malformed.** The 6 Nov reboot row was appended with `printf`, not `log.sh`, and has three fields: `why`,
   `evidence` and `result` are empty (the row's text carries the evidence in prose). It is committed in 05490e9. A
   superseding row with the three cells filled would fix the table without editing the row.
3. **Four close-out artefacts are uncommitted, and one states something not yet done.** `git status`: rows 79-82 of the
   campaign log, the rewritten `handoff.md`, and `owner_questions.md` (untracked). Step 7's "Done when" needs them
   committed with this review. `owner_questions.md` Q2's "rule taken" says "new thread launched on Opus 5.5 medium"; the
   transcript to 02:54:51Z shows only the Spectral thread launched (`t3_thread_launch`, 02:53:42Z). The shop01c thread
   is still to launch (protocol step 8.2), which is right, since this review and the commit come first.
4. **The owner's words are paraphrased, not quoted.** Transcript, 7 Nov 02:51:51Z: "Ok go please go ahead with your
   recommissions sounds good to me". Row 79 and `owner_questions.md` quote 'go ahead with your recommendations'. The
   reading is plainly right (dictation), but the project rule is verbatim with the reading beside it; a superseding row
   should carry the actual words. The same applies to the owner's 6 Nov 16:58Z question ("option B instead of option
   eight ... /advisor"), which has no row at all (next flag).
5. **The 6 Nov owner round and its advisor consultation have no row.** On 6 Nov the owner asked three things (16:48Z:
   status, what needs their hand, win rate; 16:48Z: the computer was switched off; 16:58Z: how long B takes vs A, is B
   worth it, "/advisor"). The thread called the advisor tool once (16:58:52Z), named it to the owner ("This answer
   comes from the advisor tool (Fable)"), and changed the recommendation from "A" to "A with B's speed test alongside";
   that is the recommendation row 79 records as accepted. The change of recommendation and the advisor round are
   logged nowhere between rows 78 and 79. One `advisor` row dated 6 Nov would close the gap. (The only other advisor
   tool call in the thread is 2 Nov 09:01:36Z, the one rows 62-63 cite; it precedes the first edit, as they say.)
6. **The handoff hands the next thread a simplified failure cause.** `handoff.md` "Why it still falls short": the clone
   sells less "because the sell probability is split across up to five SellJoker rows and greedy argmax rarely picks
   one". The result review (`shop01b_result.md` section 2b) puts most of the shortfall on the operating point falling
   with ante and money (argmax recall 0.50 / 0.42 / 0.20 / 0.00 at Antes 2-5 while AUC stays 0.93-0.97); the mass-vs-best
   rule that undoes the split lifts held-out recall from 0.385 to 0.517 and costs 0.11 false sells per game. shop01c is
   pre-registered on that rule, so its prediction should rest on the 0.385 to 0.517 figure, not on "rarely picks one".
   Entry 40's "Learn" line has the same sentence; its "What this suggests next" paragraph is right.
7. **AGENTS.md line 44 is stale again.** "one win in a network's own shop, by shop01_s2 on seed 100281" was the owner's
   wording of 2 Nov (row 59). shop01b_s2 also won 100281 (`per_seed.csv`: the only two agents at 24 on that seed among the
   121). Two own-shop wins, two recipes, one seed. The owner chose the sentence, so the rewording is theirs; a
   suggestion: "two wins in a network's own shop, both on seed 100281 (shop01_s2, shop01b_s2) in the corrected
   simulator".
8. **A prediction was frozen already known to be mis-specified.** Readout 7 predicts "2-3 s per game per worker" and
   row 74 reports it MISSED "as shop01 8.1-8.5: the readout measures something other than the prediction assumed". The
   shop01 close-out had already found this (row 52 of the same log); the shop01b pre-registration copied the prediction
   unchanged instead of redefining the readout or the bar. Harmless to the verdict; a wasted readout.
9. **Fifty-one heartbeats over five days with nothing running.** The pipeline finished 2 Nov 10:55Z; the heartbeat fired
   every 2 h until 7 Nov 02:48Z, each turn re-running the check and re-sending the Decision-needed block. Row 66
   promised deletion "at close-out or handoff", and the pause was put to the owner as Q3 from 2 Nov; it was honoured
   only when the owner answered. A rule for the protocol: when the only open item is an owner decision, the thread may
   stop the heartbeat itself and say so, since nothing on the box can change.
10. **Freeze-to-launch gap of 4 seconds, as in shop01.** Freeze row 09:23:28Z, lane start 09:23:32Z, launch row
    09:23:37Z. Order holds, hash and commit match, and the fresh reviewer's four conditions were applied before the
    freeze (the `test_shop01_tooling` prefix fix is in 67e19b1's stat; the full suite's 198 passed / 1 failed is in
    `logs/shop01b/full_suite.log`). Noted for the record only.
11. **Carried over from the shop01 review, still open:** the results page lists hand-play recipes only (row 76 says so;
    `site/results_dashboard.html` changed one date line in 56acdd4), so shop01b is on the notebook, README and `data/`
    but not the dashboard URL the owner opens.

## Question 1: do the rows have reasons and evidence that exist and support them?

Yes for every row from 61 to 77 and 79 to 82; row 78 has no `why` or `evidence` cell (Attention 2); row 81's claim is
contradicted by its own evidence pointer, the transcript (Attention 1). Evidence pointers resolve: `data/shop01b/
primary.txt`, `readouts.txt`; `logs/shop01b_lanes.log`, `shop01b_bc_s{1,2,3}.log`, `shop01b_panel_s*.log`; `logs/shop01b/
emb_probe.log`, `baseline_gate_s1.log`, `smoke_bc.log`, `full_suite.log`, `g0b_review/`, `result_review/` (39 files
tracked with `git add -f`); `runs/shop01b_s*/bc_log.json`; `tests/fixtures/shop01b_oracle.npz`; the three advisor notes.

Numbers recomputed (row, claim, found, source):

| Row | Claim | Found | Source |
|---|---|---|---|
| 62 | emb probe D 8 linear 0.911/0.910, MLP 0.908/0.909, board 0.894/0.901, D 16 0.893/0.891, D 32 0.877/0.875 | identical | `logs/shop01b/emb_probe.log` |
| 64 | shop01_s1 baseline AUC 0.759 (7,526 / 493), SellJoker 0.002 (n 495), hard 0.794, overall 0.921; 33 s, 2.3 GB | 0.7592, 0.00202, 0.7938, 0.9215; 33.11 s, 2,267,364 KB | `logs/shop01b/baseline_gate_s1.log` |
| 67 | suite at a383850 198 passed, 1 failed (`test_shop01_tooling` registration) | "1 failed, 198 passed ... 706.53s"; the failed test is `test_shop01_is_registered_with_the_shop_actions_encoding` | `logs/shop01b/full_suite.log` |
| 68 | sha256 dc23bfec...610b, commit 67e19b1 | working-tree hash and `git show 67e19b1:` hash both dc23bfec...610b; 67e19b1 is the last commit touching the file | `sha256sum`, `git` |
| 69 | unit launched at the frozen commit; 6 workers | lane script `WORKERS=6`; `git diff 67e19b1 HEAD -- scripts/ tests/ requirements.txt` empty | `scripts/shop01b_lanes.sh` |
| 70 | BC s1 682 s, RSS 3.65 GB, epoch 57, head 38,769; G0b hard 0.816, SellJoker 0.263 (495), AUC 0.959 (7,526 / 493) | 681.7 s, 3,653.4 MB, best_epoch 57; lane log G0b line 0.8157 / 0.2626 / 0.95916 | `runs/shop01b_s1/bc_log.json`, `logs/shop01b_lanes.log` |
| 71 | shop01b_s1 greedy 10.27 +/- 0.47, max 19, win 0; G2 300/300; G1 10.273 | identical | `eval_summary.csv` row 145, lane log |
| 73 | per seed -0.79 / -0.80 / -0.68 (+/- 0.40 / 0.40 / 0.41); copies-mean -0.76 +/- 0.29 (-1.05 to -0.47); wins own s2 100281; C s1, s3 four seeds, s2 two; pipeline 09:23-10:55Z | -0.790 / -0.800 / -0.683; -0.758 +/- 0.291 (-1.048 to -0.467); better/worse/same 57/103/140, 64/114/122, 69/120/111; wins identical; lane log 09:23:32Z to 10:55:22Z | `per_seed.csv`, `primary.txt`, lane log |
| 74 | readout 9 +0.44 +/- 0.30, +0.61 +/- 0.31, +0.30 +/- 0.32; Ante-4 deaths 98/97/108 vs 69/74/72; AUC 0.959/0.960/0.955; SellJoker 0.263/0.318/0.279; 2b identical True x3 | +0.440 +/- 0.297, +0.607 +/- 0.309, +0.303 +/- 0.316; all other figures identical | `per_seed.csv`, `readouts.txt`, `bc_log.json` (s2 best_epoch 59, s3 42) |
| 75 | advisor verdict recompute -0.758 +/- 0.291; 900 arm A rows 0 masked, 0 dead ends | matches my recount; `eval_summary.csv` notes: score checks 5,710 / 5,969 / 5,569 with 0 unexplained | `per_seed.csv`, `eval_summary.csv` |
| 77, 78 | reboots 3 Nov 16:17:39 and 6 Nov 08:46:55 local, after the pipeline finished | transcript heartbeats 3 Nov 09:14Z and 6 Nov 00:48Z ran `uptime -s` and logged at once; commits b2a778e, 05490e9 | transcript, `git log` |
| 80 | heartbeat deleted | `delete_scheduled_task` returned `deleted: true` at 02:52:14Z | transcript |
| 82 | Spectral thread launched | `t3_thread_launch` returned thread `mcp:ccd17125-...` at 02:53:42Z (first attempt failed on a parameter shape and was retried) | transcript |

Row 70's "prediction 0.3-0.6 MISSED low" and row 74's "s2 only" are consistent (0.263 / 0.318 / 0.279). Row 74's readout
4 "within 25 s2 only" is right (+29 / +23 / +36). The eval_summary note for shop01b_s2 (max 24, ante 9, win_rate
0.0033) matches the win claim.

## Question 2: were the protocol steps followed in order?

**Pick-up (step 1).** Row 61 at 09:00:42Z, nine seconds after the owner's launch message; box state checked
(`systemctl`, `pgrep`, `uptime -s`).

**Pre-registration before anything trained (step 2).** The probes (row 62, oracle snapshot and embedding probe), the
build (row 63) and the baseline and smoke (row 64) are exploratory and declared in the frozen text's "Evidence before
the run". Draft row 65 at 09:13:26Z; fresh Fable freeze review launched 09:13:43Z (Agent, `model: fable`); its four
required changes applied (row 67); freeze row 68 and commit 67e19b1 at 09:23:28Z. One advisor-tool call at 09:01:36Z
preceded the first code edit (09:06Z), as rows 62-63 say. The full suite's one failure was a test-only prefix fix,
recorded in the row, the pre-registration and the freeze commit.

**Launch (step 3).** Heartbeat armed 09:13:52Z (row 66), before the unit (09:23:32Z). Unit launched 4 s after the
freeze (Attention 10). Lane order BC s1, G0b, plain, panels, G2, G1, seeds 2-3 with G2 each, primary, readouts: as the
frozen text, and the lane log shows each step with the gate lines.

**Monitor and recover (steps 4-5).** Every heartbeat ran its check first (Attention 1 for the one self-accusation that
says otherwise). Two reboots, both after the pipeline finished, both logged and committed within the same heartbeat
(rows 77-78). The thread's own wait loops timed out three times on 2 Nov and it said so to the owner each time.

**Advisor rounds (step 6).** All three fresh Fable sub-agents: freeze (row 67), G0b (row 72, with the diagnostics copied
into `logs/shop01b/g0b_review/`), result (row 75, diagnostics in `logs/shop01b/result_review/`). Each row carries a
"checked here" list. This is tighter than shop01 (which used the advisor tool for G0 and folded G1/G2 into the result
review). Rows 73-76 logged the verdict, the readouts, the write-up and the owner question in the same hour as the
pipeline's end. The 6 Nov advisor-tool round is unlogged (Attention 5).

**Owner decisions.** Row 59 (2 Nov, "go with everything you recommend") authorised shop01b and is quoted in the
pre-registration's header. Row 79 records the 7 Nov answer, paraphrased (Attention 4). The owner's 6 Nov messages
and the summary's "new rule" (questions file) are reflected in `owner_questions.md`, which was created at 02:53:57Z on
7 Nov, after the answer, so the file records the round rather than asking it; the round itself had been asked in full
in every Decision-needed reply since 2 Nov 11:13Z, so the owner saw the questions.

**Amendments.** None were made after the freeze: no gate fired, no `.waived` file, no deviation row. The post-freeze diff
is data, logs, advisor notes, log rows, the notebook page and the dashboard date line.

**Close-out (step 7).** Heartbeat deleted and logged (row 80); this review spawned 02:54:16Z; handoff rewritten
02:54:42Z (uncommitted); the show-me-your-work transcript audit is row 81, which this review finds wrong on its one
claim (Attention 1). The next thread is not yet launched (Attention 3), which is the right order.

## Question 3: are entry 40 and the README row consistent with the data and the result review?

- **Verdict.** Entry 40: "no measured reading, again, but close. Every copy is within 1.0 blind of C; the interval for
  the mean of the copies, -1.05 to -0.47, dips 0.05 below the bar". README: "pre-registered: **no measured reading**,
  own minus C -0.76 +/- 0.29 (CI -1.05 to -0.47; every seed above -1.0)". Both match `primary.txt`. Neither softens;
  the entry's title ("closes about 40% of the gap", 0.45 of 1.21 is 37%) is a fair description, and the advisor's
  requested framing ("not the same reading as shop01's") is in the entry's verdict paragraph.
- **Gain over shop01.** "+0.30 to +0.61 blinds; every interval is above zero" matches readout 9 and my recount.
- **Win claim.** Entry and README: one own-shop win, shop01b_s2 on 100281, "as shop01_s2"; "lost every C-won seed".
  Both true (`per_seed.csv`).
- **Predictions met and missed.** The entry's lists match rows 73-74 item by item, including the two SellJoker seeds
  below 0.3, Ante-4 deaths within 25 on one seed, and the readout-7 caveat.
- **Failure cause.** The entry's "What this suggests next" paragraph follows the result review (sells fade with ante;
  buy errors about one per game, unchanged since shop01; 100276 the one clean missed sale). Its "Learn" line and the
  handoff's "Why it still falls short" use the simpler split-mass story (Attention 6).
- **Mechanism wording.** The entry says "the head just did not read them"; the freeze review called that slightly too
  strong (the frozen trunk's latent carried the offers, untrained) and the pre-registration says "no direct view". A
  nuance, not an error, and the G0b review's shuffle test (latent 0.958 vs 0.959) shows the latent contributed nothing.

## Question 4: what is owed before the experiment closes?

1. Superseding rows for row 81 (the checks did run; what was abbreviated) and row 78 (fill why / evidence / result),
   and a row with the owner's verbatim 7 Nov words beside the reading; optionally an `advisor` row for the 6 Nov
   advisor-tool round.
2. Commit rows 79-82 plus the new rows, `handoff.md`, `owner_questions.md` and this review together (step 7 "Done when").
3. Fix the two sentences the next thread will build on: `handoff.md` "Why it still falls short" (Attention 6) and
   `owner_questions.md` Q2's "new thread launched" (not yet).
4. AGENTS.md line 44 wording: the owner's call (Attention 7); put it in round 2's questions rather than editing it
   silently.
5. Then step 8.2: launch the shop01c thread. Step 8.3: this thread stops acting on the experiment.
6. Optional, carried: the results-page backlog line (Attention 11); the readout-7 definition for the next
   pre-registration (Attention 8); a protocol line on stopping the heartbeat while waiting on the owner (Attention 9).
7. Data rows, logs and advisor notes: all committed at 56acdd4 or earlier. Nothing owed there.

## Claims to check

1. `sha256sum notes/decisions/shop01b_preregistration.md` and `git show 67e19b1:notes/decisions/shop01b_preregistration.md | sha256sum`
   both print dc23bfec2e953e67c5aa1e7dd4c4af708be7550b55f20f2f95596de2303d610b; `git diff --stat 67e19b1 HEAD -- scripts/ tests/ requirements.txt` prints nothing.
2. `logs/shop01b_lanes.log` line 1 `2026-11-02T09:23:32Z start bc_s1`; G0b line 0.8156914310760465 / 0.26262626262626265 on 495 / 0.9591620955858919 on 7526, 493; three G2 lines "300 of 300 games identical"; G1 10.273; last line `2026-11-02T10:55:22Z shop01b pipeline finished`.
3. `per_seed.csv`: paired differences shop01b_sK minus ft01_sK@1M+shopC give -0.790 / -0.800 / -0.683 (1.96 sd/sqrt(300) = 0.399 / 0.400 / 0.412); copies-mean -0.758 +/- 0.291; shop01b_sK+shopC equals ft01_sK@1M+shopC on 300 of 300 blinds for each K; at seed 100281 only shop01_s2 and shop01b_s2 reach 24 among the 121 agents with a row there.
4. `sed -n 78p notes/decisions/shop01_campaign.tsv | awk -F'\t' '{print NF}'` prints 3.
5. Transcript: after each `shop01b heartbeat` user record from 6 Nov 18:48Z to 7 Nov 02:48Z the next assistant record is a Bash tool_use whose command begins `systemctl --user list-units 'shop01b*'`; the only heartbeat with no tool call first is 6 Nov 04:48Z (API error). The 7 Nov 02:48:40Z assistant text contains "at the previous heartbeat I again reported 'nothing changed' without running the checks".
6. Transcript user record 2026-11-07T02:51:51Z: "Ok go please go ahead with your recommissions sounds good to me".
7. Transcript: `advisor` tool_use records at 2026-11-02T09:01:36Z and 2026-11-06T16:58:52Z, none else; Agent calls with `model: fable` at 09:13:43Z, 09:35:30Z, 10:56:49Z (2 Nov) and 02:54:16Z (7 Nov); `t3_thread_launch` succeeded once, 02:53:42Z, title "Spectral cards: how they behave".
8. `git status --short`: `M notes/decisions/handoff.md`, `M notes/decisions/shop01_campaign.tsv`, `?? notes/decisions/owner_questions.md`; HEAD 05490e9.
9. `shop01b_result.md` section 2b table: argmax recall 0.385, mass-vs-best 0.517 (false sells 1.04% to 1.83%, 0.11 to 0.22 per game); per-ante recall 0.50 / 0.42 / 0.20 / 0.00.
10. AGENTS.md line 44 contains "by shop01_s2 on seed 100281".
