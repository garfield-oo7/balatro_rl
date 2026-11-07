# Independent review of the shop01c trail (close-out, campaign protocol step 7)

Reviewer: a fresh Claude Fable sub-agent that did not plan, build or run shop01c. Written 7 Nov 2026 (about 14:45 SGT).
Read: AGENTS.md, `notes/campaign_protocol.md`, `trail_review_shop01b.md` for the format, rows 89-107 of
`notes/decisions/shop01_campaign.tsv` (7 Nov 03:03:50Z to 06:28:22Z, the shop01c stretch; all committed), the frozen
`shop01c_preregistration.md`, `shop01c_facts.md`, the two advisor notes (`shop01c_preregistration_review.md`,
`shop01c_result.md`), `owner_questions.md` rounds 1-2, `handoff.md` (still shop01b's, as expected before step 8),
`data/shop01c/` (four files), the six shop01c rows of `data/jackdaw_42404f6/eval_summary.csv` and the 1,800 shop01c
rows of `per_seed.csv`, notebook entry 41 (`site/lab_notebook.html`, id `shop01c-sell-rule`), the README shop01c row,
AGENTS.md line 44, `git log b09b033..HEAD` (13 commits), `scripts/shop01c_lanes.sh`, `logs/shop01c_lanes.log` and the
other `logs/shop01c*` files, `logs/shop01c/` (facts, suite, tooling check), `runs/shop01c_panel/results.json`,
`runs/shop01b_s{1,2,3}_panel/results.json`, `runs/shop01c_lc_s1/bc_log.json`, `runs/shop01b_s1/bc_log.json`, the
derived zips' `derived.json`, and the thread's transcript (`f6387ca8-...jsonl`, 890 records, 7 Nov 03:03:33Z to
06:28:33Z): every owner message, every assistant text, every tool call by name. Nothing edited except this file;
nothing trained; no panel; no commit; computation limited to recounts of `per_seed.csv`, `results.json` and the two
`bc_log.json` files on one core. The advisor tool was consulted once before writing (it ran); the two extra checks it
asked for (own-shop wins on seeds other than 100281; whether the owner was told which advisor answered and given the
published URLs) are in Question 2 below.

**Verdict: trail holds with fixes.** The experiment's trail is sound and every number reproduces. The pre-registration
hashes to `ec4a1646...ab13d` in the working tree and at the freeze commit 83d0fb1; no commit touches it after the
freeze; `git diff 83d0fb1 HEAD -- scripts/ tests/ logs/shop01c_primary.py logs/shop01c_readouts.py` is empty, so the
code that ran is the frozen code. The one advisor-tool call (03:08:19Z) came before the plan rows (03:11:47Z), and the
first code edit (03:13:21Z) after them; the heartbeat was armed (03:50:03Z) before the unit started (03:50:10Z), 13 s
after the freeze commit. The primary recomputes to the digit for both arms (mass +0.132 +/- 0.063, CI +0.069 to +0.196;
ln 3 +0.270 +/- 0.092), as do the vs-C lines, the G2c counts, the sells by ante, the Ante-4 deaths, the blinds per extra
sell, the learning-curve statistic, the smoke's steps/s and the determinism readout. No amendment was needed after
the freeze; the two deviations (cost 86 min against 45-60 predicted; one pooled statistic computed outside the
pre-registration) are logged in row 103 and disclosed in entry 41. The owner's words are verbatim in both rounds.
What needs fixing is provenance and wording: one number on the README and in entry 41 lives in no data file, two
ranges in entry 41 are narrower than the log, the result review's scratch scripts were not kept, and the results page
the owner opens still lists no shop recipe.

## Attention

1. **The pooled "about 0.75 blinds per extra sell" (README row; entry 41 "0.77 for the rule, 0.75 for ln 3, pooled
   over copies") is in no data file.** `data/shop01c/readouts.txt` section 4 prints per-seed slopes only; the pooled
   figures come from row 103 ("my computation, not pre-registered") and the result review's recompute. They are right
   (copies-mean difference over the mean extra sells: 0.132 / 0.172 = 0.767, CI 0.40 to 1.14; 0.270 / 0.361 = 0.748,
   CI 0.49 to 1.00; recomputed here), but AGENTS.md line 75 says "the CSVs are the only place numbers live".
   Fix: the shop02 thread adds a pooled line to section 4 of `logs/shop01c_readouts.py` and regenerates
   `data/shop01c/readouts.txt` (seconds, no panel); until then entry 41's sentence should end "(campaign log row
   2026-11-07T05:17:40Z; not pre-registered)".
2. **Entry 41 narrows the smoke's sell share.** "in the smoke the sampled head sold on 0.74-0.81% of actions": the
   log's `SellJoker` share per rollout is 0.881, 0.618, 0.861, 0.798, 0.800, 0.773, 0.777, 0.786, 0.737, 0.807 % (ten
   rollouts), so the range is 0.62-0.88 %, and 0.74-0.81 % holds only from the fourth rollout. Row 105 states
   "0.0074-0.0081" the same way, correcting the result review's "0.0088" (which is the first, update-free rollout).
   The conclusion stands either way (median 0.79 %, against the mass rule's panel rate 0.68-0.90 % and ln 3's
   0.90-1.13 %). Fix, entry 41 "What this suggests next": "sold on 0.6-0.9 % of actions (0.74-0.81 % once the updates
   had begun), about the mass rule's rate in the panel"; a superseding row for row 105's range.
3. **Entry 41 "without them the ln 3 result is unchanged (+0.23)".** Dropping panel seeds 100000-100019 from
   shop01c3_s1 gives +0.236 (recomputed: 280 seeds, sum 66), which rounds to +0.24; the result review wrote 0.236.
   Fix: "(+0.24 instead of +0.23)". Trivial, but the sentence is about the peek's honesty, so the digit should be
   the recomputed one.
4. **The result review's diagnostics were not kept.** `shop01c_result.md` says its scripts (`verify.py`, `fail.py`)
   lived under `/tmp/shop01c_result/` and "none kept in the repo"; shop01b's result review committed its under
   `logs/shop01b/result_review/` (`git add -f`). Entry 41 and the README do not depend on them (every figure they
   carry traces to `readouts.txt`, `primary*.txt`, `vs_C.txt` or `per_seed.csv`, checked here), but section 3 of the
   review (sells per game reaching each ante, gains by the ante of the first rule sell, the three worst games, seed
   100201's cascade) is reproducible only by rewriting the script. Fix: the shop02 brief for any review agent requires
   `logs/<experiment>/result_review/` as an output path; optionally `SendMessage` the result-review agent to copy the
   two scripts there now (read-only on the data, seconds).
5. **The results page still lists no shop recipe.** `grep -c shop01c site/results_dashboard.html` is 0; commit
   05b1334 "page rebuilt" changed two lines of the dashboard (a date). This is the third carry of the same flag
   (shop01 review, shop01b review Attention 11, `handoff.md` "Owed, not blocking"). The owner is sent the dashboard
   URL in every close-out reply (05:28:19Z, 06:08:02Z) and sees hand-play recipes only. Fix: one line in the rewritten
   handoff's "Next steps" that names the builder change (per `handoff.md`, the builder lists hand-play recipes only;
   `scripts/build_results_page.py` lines 50-76 pair every listed row against a run07 copy with C, which no own-shop
   agent has; add the shop rows from `eval_summary.csv`), with an owner question in round 3 if it is more than an hour.
6. **`owner_questions.md` round 2 Q9 "rule taken" says "shop02 thread launched (Opus 5.5 medium) after the trail
   review."** Written at 06:28Z, before this review and before any launch (the transcript to 06:28:33Z shows no
   `t3_thread_launch`); the same pattern the shop01b review flagged (its Attention 3). Fix: "to be launched after the
   trail review", or leave it and launch, since step 8 follows this file.
7. **The owner's 06:07:48Z message has no row.** "what's next over here now" (transcript, 06:07:48Z) was answered at
   06:08:02Z with the full Decision-needed block (nine numbered questions, nine recommendations, 3,388 characters), as
   the repeat rule requires. It carried no decision, so a row is optional; the shop01b review flagged unlogged owner
   messages, so one `owner` row ("asked for status; round 2 repeated in full") would keep the two reviews consistent.
8. **README "C 0.74-0.83" sells per game.** `readouts.txt` and my recount give C 0.74 / 0.79 / 0.82 on these three
   seeds; 0.83 is shop01b's wording (entry 40), carried into the frozen pre-registration ("C's 0.74-0.83"). One digit,
   frozen in the pre-registration, so leave the pre-registration; the README row and entry 41's table (which already
   says 0.74 / 0.79 / 0.82) can say 0.82. Noted, not required.
9. **Readout 2's frozen prediction said "both still below C's 0.74-0.83 at Antes 4-5"; ln 3 s1 sold 42 at Ante 4
   against C's 38.** Row 105 records Ante 4 as mixed (42 / 43 / 33 vs 38 / 52 / 54) and entry 41 lists "sells per
   game" under Met, which is true of the totals. One clause in entry 41's Predictions line ("Met: ... sells per game
   (ln 3 at Ante 4 on seed 1 slightly above C's)") would make it exact. Optional.
10. **Freeze-to-launch gap of 13 s, as in shop01 and shop01b (4 s).** Freeze commit 83d0fb1 at 03:49:57Z, freeze-row
    commit 4263f4c at 03:49:58Z, heartbeat 03:50:03Z, unit 03:50:10Z, launch row 03:50:15Z. The order holds and the
    reviewer's two changes were applied before the freeze (both visible in the 83d0fb1 diff of
    `logs/shop01c_readouts.py` and `scripts/shop01c_lanes.sh` line 64, `--epochs 120`). Noted for the record only.
11. **Carried from the shop01b review and still open:** the readout "seconds per game" was dropped this time (good);
    the protocol line on stopping the heartbeat while waiting on the owner was applied (row 106 cites the owner's
    round-1 Q3 rule) but is still not in `campaign_protocol.md`. One sentence under step 7 would close it.

## Question 1: do the rows have reasons and evidence that exist and support them?

Yes for every row from 89 to 107; every row has six fields. Evidence pointers resolve: `data/shop01c/primary.txt`,
`primary_shop01c3.txt`, `vs_C.txt`, `readouts.txt`; `logs/shop01c_lanes.log`, `shop01c_plain.log`, `shop01c_panel.log`,
`shop01c_lc_s1.log`, `shop01c_smoke.log`, `shop01c_primary*.log`, `shop01c_vsC.log`, `shop01c_derive*.log`;
`logs/shop01c/facts_rule_scope.{py,log}`, `full_suite.log`, `tooling_check/*.json` (row 95 cites `/tmp` paths and says
they were copied; they are at `logs/shop01c/tooling_check/shop01c_s1_8seeds.json` and `shop01c3_s1_20seeds.json`);
`runs/shop01c_lc_s1/bc_log.json`, `runs/shop01c_panel/results.json`; the two advisor notes; the transcript for row 91's
"advisor reply in this thread's transcript" (one `server_tool_use: advisor` block at 03:08:19Z).

Numbers recomputed (row or file, claim, found, source):

| Row | Claim | Found | Source |
|---|---|---|---|
| 90 | facts script 15 s, 1.0 GB; s1 reproduces diag3 0.385 / 1.04 %, 0.517 / 1.83 %, 0.651 / 3.44 % | 14.68 s, 1,000,976 KB; 0.3854 / 0.0104, 0.5172 / 0.0183, 0.6511 / 0.0344 | `logs/shop01c/facts_rule_scope.log` |
| 94 | `tests/test_shop01c.py` 13 passed; held-out counts 255 / 129 mass, 321 / 242 ln 3 | 13 collected (`pytest --collect-only`); 255 / 129 and 321 / 242 are the facts log's s1 counts | `tests/test_shop01c.py`, facts log |
| 95 | tooling check: shop01c_s1 8 seeds, 0 changed; shop01c3_s1 20 seeds, 8 changed, net +2 | 0 changed, net 0; 8 games with `sell_rule_changed` > 0, net +2 vs shop01b_s1 arm A | `logs/shop01c/tooling_check/*.json`, `runs/shop01b_s1_panel/results.json` |
| 96 | full suite 209 passed, 3 failed (play_seed `.policy`); rerun 55 passed | "3 failed, 209 passed ... 620.12s"; the three are `test_lookahead_shop_panel` x2 and `test_recipe_readouts`, `AttributeError` at `scripted_shop.py:723`; "55 passed in 269.97s" | `logs/shop01c/full_suite.log` |
| 97 | condition numbers 14.6 / 17.8 / 32.4; shop01b_s1 held-out BuyCard 0.842-0.878 over the last 10 epochs; last-20 mean 0.8632, sd 0.0128 | 14.6 / 17.8 / 32.4 from the facts-log differences; last-10 range 0.842-0.878; last-20 mean 0.8632, sample sd 0.0131 (`readouts.txt`); row 97's and the pre-registration's 0.0128 is the population sd (0.0131 x sqrt(19/20)), immaterial | `facts_rule_scope.log`, `runs/shop01b_s1/bc_log.json` |
| 98 | s3 ln 3 false sells per held-out game 0.291 (174 states / 597 games), not 0.254 | 0.291 (174) | facts log |
| 99 | sha256 ec4a1646...ab13d, commit 83d0fb1 | working tree and `git show 83d0fb1:` both ec4a1646c5e1b8e914eb75011d0170ba1401498420093aaaf829891b030ab13d; 83d0fb1 is the last commit touching the file | `sha256sum`, `git log --` |
| 101 | unit at the frozen commit, 5 workers, RuntimeMaxSec 7200 | `WORKERS=5` (lane line 18); the transcript's `systemd-run` at 03:50:10Z carries `--property=RuntimeMaxSec=7200`; HEAD was 4263f4c | `scripts/shop01c_lanes.sh`, transcript |
| 102 | mass s1 +0.083 +/- 0.108, s2 +0.117 +/- 0.104, s3 +0.197 +/- 0.137; copies-mean +0.132 +/- 0.063 (+0.069 to +0.196); 253 / 256 / 252 unchanged; ln 3 copies-mean +0.270 +/- 0.092 (+0.178 to +0.362) | identical (better / worse / same 21 / 8 / 271, 21 / 9 / 270, 31 / 9 / 260; ln 3 41 / 12 / 247, 44 / 17 / 239, 55 / 15 / 230); G2c identical 253 / 256 / 252 and 210 / 209 / 207 | `per_seed.csv`, `logs/shop01c_lanes.log` |
| 103 | vs C copies-mean -0.63 +/- 0.29 (-0.91 to -0.34), ln 3 -0.49 +/- 0.28 (-0.77 to -0.21); per seed -0.71 / -0.68 / -0.49 and -0.56 / -0.53 / -0.37; wins 100281 (s2) vs C 4 / 2 / 4 | -0.626 +/- 0.288 (-0.913 to -0.338); -0.488 +/- 0.278 (-0.766 to -0.210); per seed identical; own wins [100281] on s2 only for both arms, C [100079, 100230, 100276, 100279] / [100079, 100279] / four | `per_seed.csv` |
| 103 | sells per game shop01b 0.39 / 0.61 / 0.41, mass 0.56 / 0.75 / 0.61, ln 3 0.74 / 0.96 / 0.79, C 0.74 / 0.79 / 0.82; Ante-4 deaths 98 / 97 / 108, mass 91 / 89 / 102, ln 3 87 / 82 / 98, C 69 / 74 / 72; rule changed 47 / 44 / 48 and 90 / 91 / 93 games; dead ends 0, masked 0 | identical, from the arm A events and rows | `runs/shop01c_panel/results.json`, `runs/shop01b_sK_panel/results.json` |
| 103 | blinds per extra sell mass 0.49 / 0.81 / 0.97, ln 3 0.64 / 0.78 / 0.82; pooled 0.77 (0.40-1.14), 0.75 (0.49-1.00) | 0.083 / 0.170 = 0.49, 0.117 / 0.143 = 0.81 (0.82 from the printed, rounded inputs; the file divides unrounded ones), 0.197 / 0.203 = 0.97; 0.227 / 0.353 = 0.64, 0.273 / 0.350 = 0.78, 0.310 / 0.380 = 0.82; pooled 0.767 (0.401-1.140), 0.748 (0.493-1.003) | `readouts.txt` section 4 (Attention 1 for the pooled line) |
| 103 | learning curve BuyCard last-20 half 0.8574 vs full 0.8632, diff -0.006; SellJoker +0.014; smoke fps 161..79; lane 75 steps/s; plain 34 min, panel 36 min, unit 86 min | 0.8574 (sd 0.0214, 120 epochs, best 72) vs 0.8632 (sd 0.0131, 60 epochs, best 57); SellJoker 0.2997 vs 0.2853; fps 161, 102, 92, 86, 84, 82, 81, 80, 79, 79; "20480 steps in 4.6 min (75 steps/s incl. training)"; plain 04:01:21Z-04:35:31Z (34 min 10 s), panel 04:35:31Z-05:11:50Z (36 min 19 s), unit 03:50:10Z-05:16:34Z (86 min 24 s) | `bc_log.json` x2, `logs/shop01c_smoke.log`, `logs/shop01c_lanes.log` |
| 104 | NLL last-20 0.261 vs 0.218; steady 74.5 steps/s; pooled sign counts 73 / 26 and 140 / 44 sum the copies; per panel seed 56 / 21 and 93 / 33 | 0.261 vs 0.218; `time_elapsed` 12, 40, 66, 94, 121, 149, 176, 203, 230, 258 s (2,048 steps per 27 s after the first); 21+21+31 = 73, 8+9+9 = 26, 41+44+55 = 140, 12+17+15 = 44; copies-mean positive / negative 56 / 21 and 93 / 33 | `bc_log.json`, smoke log, `per_seed.csv` |
| 105 | ln 3 Ante 4 42 / 43 / 33 vs C 38 / 52 / 54; Ante 3 125 / 164 / 137 vs 124 / 129 / 131; Ante 5+ 5 / 9 / 5 vs 15 / 12 / 12; smoke SellJoker share 0.0074-0.0081 | ante counts identical; smoke share 0.0062-0.0088 over ten rollouts (Attention 2) | `readouts.txt` section 1, smoke log |
| 106 | heartbeat deleted; round 2 (9 questions) asked | `delete_scheduled_task` on `...shop01c-heartbeat-2026-11-07` at 05:27:59Z; the 05:28:19Z reply opens "Decision needed (round 2)" with nine numbered questions | transcript |
| 107 | owner: "go with the recommendations" | T3 comment at 06:28:04Z on the quoted line "You can answer "go with your recommendations" or change any number.", comment text `go with the recommendations` | transcript |
| entry 41, README | own shop 10.36 / 10.55 / 10.81 and 10.50 / 10.71 / 10.92; antes 3.99 / 4.03 / 4.14 and 4.03 / 4.08 / 4.16; 24 blinds s2 100281; 1 h 26 min | identical; `eval_summary.csv` max 24 and win_rate 0.0033 on both s2 rows; 86 min 24 s | `eval_summary.csv`, `per_seed.csv`, lane log |
| pre-registration | `derived.json` source sha256 equals shop01b_s1's zip; 593,720 parameters | a42276da...60b0 both; 593720; the lane's four derives log "593720 parameters identical" | `runs/shop01c*_s1/derived.json`, `sha256sum`, `logs/shop01c_derive*.log` |
| pre-registration readout 9 | panel rows equal the tooling-check rows, 8 of 8 and 20 of 20 | 8 of 8 and 20 of 20 on blinds, steps, ante, jokers at end, `sell_rule_changed`, won | `tooling_check/*.json`, `runs/shop01c_panel/results.json` |
| shop01b identity | `ft01_sK@1M+shopC` equals `shop01b_sK+shopC` on all 900 games (so vs C is the shop alone) | 0 non-zero differences on each seed | `per_seed.csv` |
| AGENTS.md 44 | own-shop wins only on panel seed 100281 (shop01_s2, shop01b_s2, shop01c_s2, shop01c3_s2) | of 71 rows at 24 blinds in `per_seed.csv`, the only agents without a `+shop` suffix are exactly those four, all on 100281 | `per_seed.csv` |

Row 102's "Prediction +0.0 to +0.15 MET" is a point-estimate reading (+0.132; the CI's upper edge is +0.196); the
pre-registration wrote the prediction as a copies-mean value, so MET is fair, and the result review says the same.
Row 103's "REACHES C" is the frozen script's verdict word at the -1.0 margin (`logs/shop01_primary.py`, `BAR = -1.0`);
row 104 relays the result review's wording ("inside the -1.0 margin, still 0.5-0.6 below C, CI excludes 0, no win
added"), and entry 41 and the README use that wording. No superseding row is owed there. The same holds for row
103's "79 fps cumulative" (also in commit 8a65045's message): row 104 carries the correction ("steady state 75
steps/s"; "checked here: steady 74.5 steps/s"), and entry 41 and the README use 75.

## Question 2: were the protocol steps followed in order?

**Pick-up (step 1).** Row 89 at 03:03:50Z, 17 s after the launch message (03:03:33Z); `systemctl`, `pgrep`,
`uptime -s`, `machine.py` checked; state matched the handoff (box budget 5 workers while the Spectral thread runs).

**Facts, then the advisor, then the build (owner's standing flow; step 2).** Facts row 90 at 03:08:17Z; the first file
written in the thread was `shop01c_facts.md` (03:08:11Z). One advisor-tool call (`server_tool_use: advisor`,
03:08:19Z, the only one in the thread); plan rows 91-93 at 03:11:47Z; first code edit (`scripts/shop_head.py` via a
Bash heredoc) at 03:13:21Z. The owner was told which advisor did what: the 03:50:35Z reply says "**Plan** came from the
advisor tool (Fable)" and "**Freeze by a fresh Fable sub-agent:**"; the 05:28:19Z reply says "**Advisor:** a fresh
Claude Fable sub-agent froze the pre-registration and reviewed the result; the advisor tool (Fable) drafted the plan"
(transcript, verbatim). The build row 94 (03:19:44Z) and the disclosure
row 95 precede the draft; the draft row 96 (03:35:15Z) is the build commit 8ee211c; the fresh Fable freeze review was
launched at 03:35:32Z (Agent, `model: fable`) against that commit; its two required changes and four of five optional
suggestions were applied (row 97, verified in the 8ee211c..83d0fb1 diff: `logs/shop01c_readouts.py` 71 lines changed,
`shop01c_lanes.sh` 10 lines including `--epochs 120`, the pre-registration 64 lines); freeze row 99 and commit 83d0fb1 at 03:49:57Z. The pre-freeze panel peek
(28 panel games in tooling checks) is disclosed in row 95 and in the frozen text, with a determinism readout that
turns it into a check (8 of 8, 20 of 20, verified) and a recount showing it immaterial (+0.236 without the 20 seeds).
The derived s1 zips (03:18:42Z, 03:19:11Z) predate the build commit; they carry weights plus `policy_kwargs`, the
weights equal shop01b_s1's (`derived.json`, `th.equal` in the derive script), and the determinism and G2c checks
cover what their `_predict` did at panel time.

**Launch (step 3).** Heartbeat armed 03:50:03Z (row 100; bound to the thread, first run 05:50Z), unit launched
03:50:10Z with `RuntimeMaxSec=7200` (row 101). Lane order derive -> learning-curve BC -> plain x6 -> arm A panel ->
G2c x6 -> primary x2 -> vs C -> smoke -> readouts, as frozen; the lane log shows every step with its gate line.

**Monitor and recover (steps 4-5).** The unit ran 86 min with no gate fired, no crash, no reboot (`uptime -s`
2026-11-06 08:46:55 at pick-up). The heartbeat never fired: it was deleted at 05:27:59Z, before its first run. The
thread waited on the unit with a background Bash wait (notification 05:16:54Z) and logged the result at 05:17:40Z,
66 s after the pipeline's last line.

**Advisor rounds (step 6).** Plan: the advisor tool (row 91, with the "40 min" claim corrected to summed worker time).
Freeze: a fresh Fable sub-agent (row 97). Result: a fresh Fable sub-agent launched 05:17:57Z against commit 8a65045
(row 104), its claims checked (row 104's "checked here" list and the clarification on pooled sign counts; row 105's two
corrections, both verified above). The result review reports the advisor tool overloaded and relied on its own checks;
its scratch scripts were not kept (Attention 4). Data, logs and log rows were committed together (8a65045: 21 files,
including the 1,800 `per_seed.csv` rows and all `logs/shop01c*` files with `git add -f`).

**Owner decisions.** Round 1 (shop01b's close) authorised shop01c and the smoke; the frozen pre-registration quotes the
owner's words verbatim ("Ok go please go ahead with your recommissions sounds good to me", 10:51 SGT), which the
shop01b review verified against that thread's transcript. Round 2 was asked at 05:28:19Z with nine questions, repeated
in full at 06:08:02Z when the owner asked "what's next over here now", and answered at 06:28:04Z as a T3 comment, "go
with the recommendations", on the reply's own sentence "You can answer "go with your recommendations" or change any
number." Row 107 and `owner_questions.md` quote the comment verbatim. The AGENTS.md line 44 rewording (round 2 Q8) was
committed at 06:28:22Z, 18 s after the answer, and its content is right (Question 1, last table row).

**Amendments.** None after the freeze: no gate fired, no `.fired` file, no seed dropped. Deviations logged: the cost
(plain 34 min and panel 36 min against 9 and 6-10 predicted; row 103 and entry 41's "Missed" line give the reason, torch
threads at defaults under contention, the review's declined suggestion 1); the pooled blinds-per-sell statistic
(row 103 says "my computation, not pre-registered"; Attention 1). Nothing was run that the pre-registration does not
name, except that statistic and the result review's own read-only diagnostics.

**Close-out (step 7).** Heartbeat deleted and logged (row 106, under the owner's round-1 Q3 rule, while nothing ran);
verdict per the frozen rule (row 102); entry 41, README row, page rebuild (05b1334; the dashboard change is a date
line, Attention 5); owner round 2 recorded (efaa804); this review spawned at 06:28:33Z, 11 s after the round-2 commit.
`handoff.md` is still shop01b's: step 8 follows this file, which is the right order. The tree is clean at efaa804.

## Question 3: are entry 41 and the README row consistent with the data and the result review?

- **Verdict.** Entry 41: "the rule helps. The interval for the mean of the copies, +0.07 to +0.20, is above zero";
  README: "pre-registered: **helps**, shop01c minus shop01b +0.13 +/- 0.06 (CI +0.07 to +0.20); shop01c3 +0.27 +/-
  0.09". Both match `primary.txt` and `primary_shop01c3.txt`. The title's "no win added" and "about half a blind
  below" C are right (own wins [100281] on s2 only, `new []` on every seed; -0.63 / -0.49).
- **vs C.** Entry and README say "inside the one-blind margin, not equal to C" / "inside the -1.0 margin, CI excludes
  0", the result review's requested wording, with "1 seed against C's 4 / 2 / 4". The "Learn" line on non-inferiority
  margins is the right lesson. The missed prediction (NO MEASURED READING predicted) is listed under Missed.
- **Table.** Every cell matches the data files (Question 1).
- **Blinds per extra sell.** "0.77 for the rule, 0.75 for ln 3 ... seed 1 of the rule includes zero" is right
  (s1 CI -0.15 to +1.13) and carries the result review's per-seed caveat; the source is the log row, not a data file
  (Attention 1).
- **Learning curve.** 0.857 vs 0.863 inside 0.015, and the NLL caveat 0.261 vs 0.218: both recomputed.
- **Smoke.** "75 steps/s on 4 environments (ft01 with C: 29)", "the PPO update takes about half of each cycle",
  "about 11 h": the steady-state figure the review asked for (row 104), not the 79 of row 103's first clause; 15 s of
  27 s per iteration is 56 %; 1M / 75 x 3 = 11.1 h. The sell-share range is narrower than the log (Attention 2).
- **Predictions met and missed.** Match rows 102-103 item by item; the two optional sharpenings are Attention 3 and 9.
- **Failure analysis.** The entry's "the remaining half blind is not the number of sales" paragraph gives the Ante 3
  and Ante 5+ counts (verified) and attributes the reading to the advisor. The ranked next steps match
  `shop01c_result.md` section 6 and the round-2 questions.
- **The peek.** Disclosed in the entry with the recount (Attention 3 for the digit).

## Question 4: what is owed before the experiment closes?

1. Nothing blocks the close: data rows, logs, advisor notes, log rows, the notebook, the README and the owner's
   answers are all committed at efaa804 or earlier, and the tree is clean.
2. Fixes to apply with this review's commit, all wording or provenance: entry 41's three sentences (Attention 1, 2,
   3; optionally 9); a superseding row for row 105's smoke range; `owner_questions.md` Q9 (Attention 6); optionally an
   `owner` row for the 06:07Z message (Attention 7).
3. Then step 8: rewrite `handoff.md` for shop02 and launch the thread. The handoff should carry the "next thread"
   items below, including the readouts-script pooled line (Attention 1), the result-review output path rule
   (Attention 4) and the dashboard line (Attention 5).
4. Optional, carried: a protocol sentence on pausing the heartbeat while waiting on the owner (Attention 11).

## What the next thread (shop02) must know

- **Start from `runs/shop01b_sK/final.zip`, rule off.** The derived `shop01c*_sK` zips carry `sell_rule` in
  `policy_kwargs`; the rule acts in `_predict` only (greedy with a mask), `forward` ignores it, so PPO rollouts would
  not see it while evaluation would. The frozen pre-registration's "Known limits" and the owner's round-2 Q2 say so.
- **"REACHES C" from `logs/shop01_primary.py` means only "copies-mean lower CI edge above -1.0".** shop01c reads
  -0.63 (CI -0.91 to -0.34) and shop01c3 -0.49 (-0.77 to -0.21): inside the margin, below C, no win added. Do not
  write "reaches C" for the owner without the margin.
- **The owner's round-2 answers are rules now** (`owner_questions.md` round 2): shop02 from shop01b's zips; trunk
  frozen; no anchor, drift readouts every 250k steps and a pre-registered stop rule; 3 seeds x 1M with a
  pre-registered extension to 2M after a second 5-minute smoke with more learner threads; lr 1e-4, ent 0.01, run10's
  reward unchanged; torch-thread cap in panel workers only after a 20-seed replay shows rows unchanged bit for bit
  (the determinism readout compared two runs at the same default, so it does not settle this).
- **Throughput reference:** 75 steps/s steady at 4 subproc envs and one torch thread, update about 57 % of each
  iteration; the first rollout alone is 171 steps/s. The sampled head sells on about 0.6-0.9 % of actions in rollouts,
  so exploration does not need the rule.
- **Baselines for shop02's primary:** `shop01b_sK` greedy rows (own shop 10.27 / 10.44 / 10.61) as the paired
  baseline; `ft01_sK@1M+shopC` (11.06 / 11.24 / 11.29) as the campaign readout; the shop01c rows (10.36 / 10.55 /
  10.81) and shop01c3 rows (10.50 / 10.71 / 10.92) as the no-training bound on what the operating point is worth.
- **Costs under contention:** plain rows 34 min for six agents at 5 workers, arm A panel 36 min for 1,800 games, both
  about 4x the prediction with torch threads at defaults; budget from these, not from the pre-registration's.
- **Box:** the Spectral-cards thread may still hold one core (budget 5 workers until it reports); the heartbeat was
  deleted, arm your own; `logs/` is gitignored, `git add -f` cited evidence; keep result-review scripts under
  `logs/<experiment>/result_review/`.
- **The results page lists no shop recipe** (Attention 5).

## Claims to check

1. `sha256sum notes/decisions/shop01c_preregistration.md` and `git show 83d0fb1:notes/decisions/shop01c_preregistration.md | sha256sum`
   both print ec4a1646c5e1b8e914eb75011d0170ba1401498420093aaaf829891b030ab13d; `git log --format=%h -- notes/decisions/shop01c_preregistration.md`
   prints 83d0fb1 then 8ee211c; `git diff --stat 83d0fb1 HEAD -- scripts/ tests/ logs/shop01c_primary.py logs/shop01c_readouts.py` prints nothing;
   `git status --short` prints nothing at efaa804.
2. `logs/shop01c_lanes.log` line 1 `2026-11-07T03:50:10Z start derive_s2`; six `gate G2c_... passes` lines with 253 / 256 / 252 and 210 / 209 / 207 identical,
   `bad [] (0)`; `done smoke: ... 75 steps/s incl. training`; last line `2026-11-07T05:16:34Z shop01c pipeline finished`.
3. `per_seed.csv`: paired `shop01c_sK` minus `shop01b_sK` (greedy) gives +0.083 / +0.117 / +0.197 (1.96 sd / sqrt(300) = 0.108 / 0.104 / 0.137);
   copies-mean +0.132 +/- 0.063; `shop01c3` +0.227 / +0.273 / +0.310, copies-mean +0.270 +/- 0.092; vs `ft01_sK@1M+shopC` copies-means -0.626 / -0.488
   (shop01b -0.758); the only agents without a `+` in their name at 24 blinds are shop01_s2, shop01b_s2, shop01c_s2, shop01c3_s2, all on seed 100281.
4. `runs/shop01c_panel/results.json` arm A rows for seeds 100000-100019 equal `logs/shop01c/tooling_check/shop01c3_s1_20seeds.json` on blinds, steps, ante,
   jokers at end, `sell_rule_changed`, won (20 of 20; 8 of 8 for shop01c_s1); the 20 seeds' blinds minus shop01b_s1 arm A sum to +2 with 8 changed games.
5. `logs/shop01c_smoke.log`: `SellJoker` shares 0.00881, 0.00618, 0.00861, 0.00798, 0.008, 0.00773, 0.00777, 0.00786, 0.00737, 0.00807; `time_elapsed`
   12, 40, 66, 94, 121, 149, 176, 203, 230, 258; `fps` 161, 102, 92, 86, 84, 82, 81, 80, 79, 79.
6. `runs/shop01c_lc_s1/bc_log.json`: 120 epochs, `best_epoch` 72, mean of `epochs[-20:].heldout.by_type.BuyCard.accuracy` 0.8574 (sd 0.0214), `nll` 0.261;
   `runs/shop01b_s1/bc_log.json`: 60 epochs, best 57, 0.8632 (sd 0.0131), 0.218; last-10 BuyCard range 0.842-0.878.
7. Transcript `f6387ca8-ab85-4747-aa9b-2722ab235c05.jsonl`: one `server_tool_use` named `advisor` at 2026-11-07T03:08:19Z; first Bash heredoc writing
   `scripts/shop_head.py` at 03:13:21Z; `Agent` with `model: fable` at 03:35:32Z, 05:17:57Z and 06:28:33Z; `mcp__t3-code__schedule_task` at 03:50:03Z;
   `systemd-run --user --unit=shop01c-lanes --same-dir --property=RuntimeMaxSec=7200 scripts/shop01c_lanes.sh` at 03:50:10Z;
   `mcp__t3-code__delete_scheduled_task` at 05:27:59Z; user records at 06:07:48Z ("what's next over here now") and 06:28:04Z (T3 citation with
   `comment=go+with+the+recommendations`); no `t3_thread_launch`.
8. `grep -c shop01c site/results_dashboard.html` prints 0; `git show 05b1334 --stat` shows `site/results_dashboard.html | 2 +-`.
9. `shop01c_result.md` line "Scratch under `/tmp/shop01c_result/` (`verify.py`, `fail.py`; none kept in the repo)"; `ls logs/shop01c/` shows no
   `result_review/` directory.
10. `data/shop01c/readouts.txt` section 4 has six per-seed lines and the 2x2 appendix, no pooled line; row 103 contains "pooled (my computation, not pre-registered)".
