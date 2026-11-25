# Where the wall-clock time goes: Round 31, Round 32, shop26 Stages B and C (audit, 25 Nov 2026)

Read-only audit by an Opus 5.5 sub-agent for the ops-audit thread. Question from the owner: "we do a lot of
development and too many smoke tests; the games are a small share of the time." This note measures it.

## Sources and how to read the citations

- **main** = `notes/decisions/jackdaw_rust_upgrade_campaign.tsv` on branch `ops-audit` (7f2d30386). **r32** = the same
  file at `origin/round32` (b560e8037). After row 1177 the two files differ, so every row cite names its file.
- Commit times come from `git log` of the branch named. Mac file times come from `stat` on the Mac (SGT clock).
- Log stamps written by hand are sometimes late. Where a correction row supersedes a stamp, the corrected time is
  used: main:1160 (Round 31 verdict 02:17-02:25Z), main:1163-1164 (Round 31 Stage F), main:1222 (Stage C C2-O start).
- Tables give UTC (log stamps are UTC). SGT = UTC + 8. Prose gives SGT.

**Definitions.**
- *Approval* is the frozen plan with council PASS, or the owner's approval when the owner approved it.
- *First game* is any game played by the stage's code (smoke, shadow, identity). *First counted game* is the first
  game whose result the verdict uses.
- *Games* means training steps or panel games on a machine. Smokes count as games, with their hours listed apart.
- *Build* is time from the build brief to the last code-review PASS. Test runs and code reviews happen inside this
  span, while children code in parallel, so they are counted, not split out as hours, unless a log gives a duration.
- *Idle* is a gap of over 1 h with no commit (any branch), no log row and no job running.

Only shop26 Stage C trains networks. Round 31, Round 32 and shop26 Stage B test scripted shop rules on panels, so
their training cells are 0 by design.

## Per-stage table

| Stage | Window (UTC) | Approval to first game / first counted game | Build h | Tests and smokes (count; logged h) | Review rounds (count; est. h) | Idle h | Training h Mac / Linux | Panel h Mac / Linux | Total h | Games share |
|---|---|---|---|---|---|---|---|---|---|---|
| Round 31 (LD pilot) | 23 Nov 13:24 to 24 Nov 03:15 | 5.2 / 6.9 | 5.0 | 7 suite runs, 1 smoke; Mac tests about 0.1 h, smoke 0.11 h | 15; about 2.4 | 0 | 0 / 0 | 6.07 / 0 | 13.9 | 44% (53% of approval-to-verdict) |
| Round 32 Phase 1 (shop records) | 24 Nov 02:59 to 22:07 | 1.3 (smoke) / 9.95 | 7.1 | about 10 suite runs, 3 smokes, 4 identity runs | 15; about 2.4 | 0 | 0 / 0 | 5.72 / 2.77 | 19.1 | Mac 30%; any machine 41% |
| Round 32 Phase 2 (to scoring launch) | 24 Nov 22:07 to 25 Nov 15:12 | 17.1 / 17.1 | 17.1 (whole window) | about 13 suite runs, 14 red-test children | 27; about 4.4 | 0 | 0 / 0 | 0.02 / 0.03 | 17.1 | about 0% (scoring, forecast 3.64 h, not yet measured) |
| shop26 Stage B (copier value scan) | 19 Nov 06:08 to 20 Nov 01:25 | 6.1 / 6.3 from owner approval (2.5 / 2.8 from freeze) | 3.5 | 2 suite runs (one 0.35 h), 1 smoke 0.12 h | 15; about 4.7 | 0 (2.5 h machine wait) | 0 / 0 | 0 / 9.26 | 19.3 | 48% (59% of approval-to-gate) |
| shop26 Stage C build + run | 24 Nov 15:22 to 25 Nov 14:58 | 6.2 / 6.35 from freeze | 6.2 | 2 suite runs (Mac 0.14 h), 4 Linux W1 smokes, 5 Mac smoke items 0.12 h | 4 (3 code, 1 result); about 1.2 | 0 | 5.32 / 0 | 8.67 / 0.17 | 23.6 | 59% (68% of Mac-available hours) |
| shop26 Stage C planning | 21 Nov 16:00 to 24 Nov 15:18 | n/a | 0 | 0 | 3 (after the owner's answer); about 2.3 | 0 by definition (threads were active); 68 h calendar wait on owner round 2 | 0 / 0 | 0 / 0 | 71.3 (calendar, beside Rounds 29-31) | 0% |

Sources per stage follow. Numbers marked "est." are estimates from the gap between a review's launch row (or the
row before it) and its result row.

### Round 31 (23 Nov 21:24 SGT to 24 Nov 11:15 SGT)

- Lever council 3 rounds, 13:24-14:01Z (main:1118-1122). Plan council 3 rounds, freeze 14:53Z (main:1128-1130).
- Build 14:54Z (main:1132) to code review r5 PASS 19:54Z (main:1140): 5.0 h. Inside it, 5 Sol code reviews with
  7, 6, 3, 2 and 0 blocking items (main:1134, 1136, 1138, 1139, 1140), and 3 fix rounds (main:1135, 1137, 1138).
- Games, Mac only (Mac logs `jobs/round31/out/*.log`): F6 shadow 467 games 04:03-05:33 SGT (1.50 h), F5 timing
  05:34 SGT (under a minute), F8 smoke 36 games 05:35-05:42 SGT (0.11 h), Stage P pilot 1,305 games 05:47-10:14 SGT
  (4.45 h). Total 6.07 h.
- Verdict council 02:17-02:25Z (main:1160); close-out, trail audit and Sol trail review to 03:15Z (main:1156-1177).
- Review rounds: lever 3, plan 3, code 5, Stage F 1, verdict 1, trail review 1, trail audit 1 = 15.
- The 1.9 h and 2.0 h gaps without commits (21:54-23:48Z, 23:54-01:55Z) fall inside the pilot run, so idle is 0.

### Round 32 Phase 1 (24 Nov 10:59 SGT to 25 Nov 06:07 SGT)

- Lever council 3 rounds, 02:59-03:12Z (main:1168, 1173, 1175). Plan council 3 rounds, freeze 04:57Z (r32:1181-1184).
- Build 04:58Z (r32:1185) to r3 acceptance PASS 12:03Z (r32:1200): 7.1 h. Three Sol code reviews (r32:1187, 1191,
  1198); r2 reopened all 8 r1 items (r32:1191; cause written up in
  `origin/round32:notes/decisions/rust_port/round32/process_note_review_rounds.md`). Amendments A1 (r32:1188) and A2,
  3 rounds (r32:1192-1194).
- Identity games: Linux 12:04-13:26Z (1.37 h, two launches; r32:1201-1203), Mac launch failed 13:27-13:30Z
  (r32:1205), Mac 13:30-14:04Z (0.57 h, r32:1207), Linux rerun 13:30-14:54Z (1.40 h, r32:1208).
- Production: Mac 14:54-20:00Z, 1,655 games, 5.09 h active (r32:1210-1211). Linux was not used: its forecast was
  36.4 h against the Mac's 5.85 h (r32:1208-1209).
- After the games: driver run, Sol result review NOT SOUND (a `set=""` bug), fix F, driver v2, roster freeze
  20:24-22:06Z (r32:1212-1220). No game was replayed: the fix was in the analysis, not in capture.
- Review rounds: lever 3, plan 3, code 3, A1 1, A2 3, Phase 1 result 2 = 15.

### Round 32 Phase 2, to the scoring launch (25 Nov 06:07 SGT to 23:12 SGT)

- Thread start 22:07Z (r32:1222); scoring launched 15:12Z (r32:1296). The cut-off is the launch. The scoring run's
  3.64 h is a forecast (r32:1296) and runs on the Mac until about 06:00 SGT 26 Nov.
- Six amendments, each through a council of two seats: A3/A4 3 rounds (r32:1224-1227), A5 3 (r32:1230-1232), A6 3
  (r32:1240-1243), A7 3 (r32:1256-1259), A8 2 (r32:1266-1267), A9 3 (r32:1276-1281) = 17 rounds, about 2.4 h est.
- Nine Sol code reviews: Stage 1 r1, r2 and gate r3 (r32:1234, 1236, 1244), Stage 2a r1-r3 (r32:1254, 1262, 1271),
  Stage 2b r1-r3 (r32:1264, 1275, 1290), plus one two-seat route ruling (r32:1247) = 10 rounds, about 2 h est.
- Test events: about 13 green suite runs (largest: 759 passed at the Stage 2a freeze, r32:1274; 713 at the A9 fix,
  r32:1289) and 14 tests-only children writing red tests first (r32:1228, 1239, 1245, 1246, 1255, 1257, 1260, 1265,
  1268, 1269, 1273, 1279, 1285, 1291). Round 32 now holds 28 test files with 565 test functions and 13,161 lines of
  `scripts/round32*` (counted at `origin/round32`).
- Games in the window: replay gate 2 min on Linux (r32:1250-1251), units step and timing about 1 min on the Mac
  (r32:1284, 1296). The Mac was not idle: shop26 Stage C held it (next section).

### shop26 Stage B (19 Nov 14:08 SGT to 20 Nov 09:25 SGT)

- Plan councils r1 (Sol, by 06:20Z), r2 and r3, 06:08-07:27Z (main:834-844). Owner approved plan v4 at 09:33Z (main:845).
- Freeze council 3 rounds 09:45-11:26Z (main:848-855) and "today's council" 3 rounds 12:00-12:44Z (main:858-863):
  six rounds after the owner's approval, about 2.8 h. Freeze at 13:05Z (main:865).
- Pinned test command twice: 176 passed at 11:03Z (main:854) and 184 passed in 1,250 s at the final code (main:864).
- Wait for a machine 13:05-15:37Z (2.5 h): shop25 Stage B held Linux and the Mac (main:867-871).
- Smoke 15:37-15:44Z (main:872-873). Games, Linux only: scan 15,000 games 15:51-22:40Z (6.82 h), AO2 0.87 h, K
  tranche 0.30 h, K rest 1.15 h (main:878-927; Linux `jobs/shop26/run/logs/` mtimes agree). Total 9.26 h with smoke.
- Amendment M1 (move the K arms to the Mac) went 3 rounds and was not adopted (main:886-892); a fixture run at W=2
  started for it and was stopped.
- Gate council 2 rounds (main:931-933). Review rounds: plan 3, freeze 3, today's 3, M1 3, gate 2, plus the advisor
  tool once (main:835) = 14.

### shop26 Stage C (planning 22 Nov 00:00 SGT; build 24 Nov 23:22 SGT; runs end 25 Nov 22:58 SGT)

- Owner question round 2 asked 22 Nov 00:45 SGT and answered 24 Nov 20:45 SGT, about 68 h
  (`origin/shop26-stageC:notes/decisions/rust_port/shop26/owner_questions.md`, Round 2; main:1010, 1178). The owner
  picked the recommended option A. Until 23 Nov 20:44 SGT a Round 30 hold on `native/` also blocked Stage C
  (main:1105). After that, for 24 h, the only blocker named was R2-1 (main:1105, 1145).
- Council 3 rounds after the answer, freeze 15:18Z 24 Nov (main:1180-1188).
- Build 15:22-21:33Z (main:1190-1199): worker commits 15:39-18:18Z, Sol code reviews r1 (5 blocking), r2 (5), r3 (6)
  (`origin/shop26-stageC-build` commits 08f47bb3f, dab01c61f, e2b3b38b2), fixes merged 21:04Z (69b346c7d).
- Tests: Linux 413 passed at 69b346c7d; Mac clean clone 785 passed, 4 failed in 505.6 s (Mac
  `jobs/shop26c/module/tests.log`, 05:07-05:16 SGT); T8 rerun after a fix, 2 passed (build report). The clean clone
  was within the minimum-test rules, because the stage changed `native/`.
- Smokes: 4 Linux W1 smokes during the build (`w1_smoke_{ao1,ao1b,off,record}`, durations not logged) and 5 Mac items,
  05:23-05:30 SGT (build report, `origin/shop26-stageC-build:notes/decisions/rust_port/shop26/stageC/build/build_report.md`).
- Training, Mac: C1 three waves of three lanes, 21:39-22:54Z (1.25 h; main:1205-1210; lane logs 05:39 SGT on).
  C2-O 30 lanes, 01:34:57-07:17:09Z (Mac `run/logs/shop26c/c2o_queue.log`), with an owner sleep pause about
  03:27-05:05Z (main:1224, 1226): 4.07 h active.
- Panels, Mac: C1 evaluation in the wrong environment 22:55-23:24Z, thrown away (main:1213); rerun 23:27-01:25Z
  (main:1214, 1216). C2-O 60,000 games 07:19-14:58Z (Mac `out/c2o/*.log` stats), paused 12:40-14:06Z for the owner's
  offline window (main:1234-1236): 6.22 h active. Linux shard played 320 games in 10 min, then moved to the Mac
  (main:1231).

## Mac calendar, 23 Nov 21:24 SGT to 25 Nov 23:12 SGT (49.8 h)

The stage windows overlap, so per-stage shares cannot be added. This calendar shows the Mac as one machine.

| UTC | Mac state | Hours |
|---|---|---|
| 23 Nov 13:24-13:50 | unreachable (main:1120) | 0.4 |
| 23 Nov 13:50-20:03 | **idle**: Round 31 plan, build and 5 code reviews; Stage C waiting on the owner | 6.2 |
| 23 Nov 20:03-24 Nov 02:15 | Round 31 shadow, smoke, pilot | 6.1 |
| 24 Nov 02:15-13:27 | **idle**: Round 31 close-out; Round 32 plan, build and 3 code reviews; Stage C waiting on the owner. Only use: data-csv-gz test runs, 3 x 7 min | 11.2 |
| 24 Nov 13:27-14:04 | Round 32 identity | 0.6 |
| 24 Nov 14:04-14:54 | **idle**: waiting for the Linux identity rerun | 0.8 |
| 24 Nov 14:54-20:00 | Round 32 production | 5.1 |
| 24 Nov 20:00-21:39 | light Round 32 analysis (one core), Stage C module build, tests, smokes | 1.7 |
| 24 Nov 21:39-25 Nov 14:58 | Stage C training and panels (incl. 0.48 h wrong-environment run) | 14.0 |
| 25 Nov 03:27-05:05, 12:40-14:06 | owner's sleep and offline windows (Stage C paused) | 3.1 |
| 25 Nov 14:58-15:12 | Round 32 timing setup | 0.2 |

Games or training: 25.8 h of the 46.3 h the Mac was available (56%). Idle while code was written or reviewed: about
18.2 h (39%). Evidence the Mac was up and on AC in the idle stretches: main:1126 (AC, idle, 14:32Z 23 Nov),
main:1157 (AC, idle, 02:30Z 24 Nov), the data-csv-gz junit runs stamped `hostname="Mac.lan"` (09:54-11:29Z 24 Nov)
and r32:1200 (Mac tests, 12:03Z). The stretch 02:30-09:54Z 24 Nov is assumed available: no row says otherwise. In the same 49.8 h, Linux played games for about 3.0 h (6%): Round 32 identity 2.77 h, the replay gate
and the 320-game Stage C shard. Linux spent the rest on builds, tests and reviews.

## Every smoke and test rerun, with the reason

| When (UTC) | Stage | What ran | Why (source) | Avoidable? |
|---|---|---|---|---|
| 23 Nov 16:04-19:54 | R31 | suites at build and after each fix: 87, 300, 338, 347, 48 focused | code reviews r1-r4 each found new blockers (main:1133-1140) | Partly: reviews went 5 rounds, past the 3-round cap |
| 23 Nov 19:54-20:02 | R31 | Mac minimum tests, rerun after a fix | 9 failures, 5 from manifest.json files missing in the job copy (main:1141, 1163) | Yes: a job-copy setup gap |
| 23 Nov 21:35-21:42 | R31 | F8 smoke, once | plan gate (main:1150) | No |
| 24 Nov 06:13, 07:39, 09:32 | R32 P1 | smokes of 3, 3 and 1 games | rerun at each fix head (r32:1186, 1190, 1197) | Partly: same smoke after each review round |
| 24 Nov 06:13-12:03 | R32 P1 | about 10 suite runs, 389 to 539 passed | after each fix child and merge (r32:1186-1200) | Partly: r2 reopened all 8 r1 items (process note) |
| 24 Nov 12:04-12:59 | R32 P1 | Linux identity, stopped at its own 2 h cap, resumed | self-set `--hard-hours 2` too short (r32:1202) | Yes |
| 24 Nov 13:27-13:30 | R32 P1 | Mac identity, failed at start | missing training manifests; macOS EPERM in `os.killpg` (r32:1205) | Yes: same manifest gap as Round 31 |
| 24 Nov 13:30-14:54 | R32 P1 | Linux identity rerun, 1.40 h; Mac waited 0.8 h | the EPERM fix changed the head, which voids the first certification (r32:1205) | Partly: the fix touched only the Mac path |
| 24 Nov 20:24 | R32 P1 | Phase 1 driver, refused, restarted | capture copy had no notes folder (r32:1212) | Yes |
| 24 Nov 21:39-21:55 | R32 P1 | Phase 1 driver v2 | Sol found the `set=""` bug (r32:1215-1219) | No: a real defect, cheap rerun |
| 24 Nov 23:47-25 Nov 14:39 | R32 P2 | about 13 suite runs and 14 red-test children | 9 code reviews and 6 amendments, each followed by tests then fixes (r32:1228-1292) | Partly: see findings 3 and 4 |
| 25 Nov 15:06 | R32 P2 | timing refused, rerun | Mac host name drifted after the offline window (r32:1294) | Yes |
| 19 Nov 11:03, 13:05 | S26 B | pinned test command twice, the second 1,250 s | code changed after freeze council r3 and today's council (main:854, 864) | Partly |
| 19 Nov 15:37-15:44 | S26 B | smoke, once | prereg section 10 (main:873) | No |
| 19 Nov 18:06-18:19 | S26 B | fixture run at W=2, stopped | for amendment M1, which the council rejected (main:889-892) | Yes |
| 20 Nov 01:09-01:15 | S26 B | rank-order check on KfAO2 | skipped at run time, required by the gate council (main:930-933) | Yes: script followed the smoke, not the prereg |
| 24 Nov 21:07-21:16 | S26 C | Mac clean-clone suite, 505.6 s; T8 rerun | `native/` changed; T8 hashed machine fields (build report) | No (rule allows it); the T8 part yes |
| 24 Nov 15:39-18:18 | S26 C | 4 Linux W1 smokes | worker checks while building W1 (build report) | No |
| 24 Nov 21:23-21:30 | S26 C | 5 smoke items, once | build acceptance (build report) | No |
| 24 Nov 22:55-23:24 | S26 C | C1 evaluation thrown away, rerun 2.0 h | launched with the training venv, not the official one (main:1213-1214) | Yes |
| 25 Nov 07:20-07:30 | S26 C | Linux C2-O shard stopped after 320 games | owner moved it; Linux about 4x slower per worker (main:1231) | Yes |
| 25 Nov 14:06 | S26 C | m4 shard restarted with 7 workers | split was 3 workers on 14,000 games; m3 finished 2.3 h before the others (main:1234-1236) | Yes: now an owner rule (main:1233) |

**data-csv-gz (24 Nov 17:23-19:41 SGT), a pure development pass.** Nine commits in 2.3 h, council 3 rounds in 25 min
(commits 3eaf41c28, a6386c8d8, 388f2dd76). The test set is 91 files: the 51 that read `data/` or recorder output,
plus 40 that import a changed script. Six runs, from the junit files in
`origin/data-csv-gz:notes/decisions/data_csv_gz/trial/`: Linux 654 s (the 51-file subset, old code), 2,324 s and
1,799 s (91 files, plain and gzipped data); Mac 434 s, 428 s and 427 s (91 files, new, old and final code). That is 1.7 h of suite time in a 2.3 h pass. The 10-game smoke ran twice: once at aa6f2a23c, and again after
the review fixes (README "Proof the numbers do not change").

## Findings

1. **Games take about half the time inside a stage.** Round 31 played games for 44% of its 13.9 h, Stage B for 48%
   and Stage C build and run for 59%. Round 32 is the exception: games were 30% of Phase 1 on the Mac and about 0%
   of Phase 2's 17.1 h. So the owner is right about Round 32, and only partly right about the others.

2. **The bigger loss is the Mac standing idle between stages.** From 23 Nov 21:24 SGT to 25 Nov 23:12 SGT the Mac
   played games for 56% of the hours it was available. It was idle for 18 h. Two stretches make up most of that:
   6.2 h while Round 31 was built and reviewed, and 11.2 h while Round 32 was built and Stage C waited on the owner.
   No stage had game work ready to fill those hours.

3. **Code review rounds cost more than the tests themselves.** Round 31 needed 5 code reviews and Round 32 Phase 1
   needed 3; Round 32 r2 reopened all 8 items of r1. Each round adds a fix child, a test run and often a smoke.
   From approval to first counted game, Round 31 took 6.9 h and Round 32 Phase 1 took 9.95 h. Build plus review
   was 5.0 h and 7.1 h of those. The tests themselves are short: Stage B's suite took 21 min and Stage C's Mac suite 8.4 min.

4. **Round 32 Phase 2 is all development.** Six amendments (17 council rounds), 9 code reviews, about 27 test
   events and no counted game in 17.1 h. It ran beside Stage C, so it did not keep the Mac idle. It did hold Round
   32's own result back by most of a day.

5. **Smokes are cheap; launch-time setup failures cost more.** Every smoke with a logged time took 7.5 min or less
   (fix C's was 448.6 s); two Round 32 smokes and the 4 Stage C W1 smokes have no logged time. The avoidable time
   came from setup problems found only at launch. Missing `manifest.json` files in job copies broke Round 31's Mac
   tests and Round 32's first Mac identity launch. Stage C ran the C1 evaluation in the wrong environment (0.5 h of
   Mac games thrown away). A host-name drift stopped the Round 32 timing. A standing pre-launch check (manifests
   present, official venv, host name) would likely have caught these three. It would not have caught the macOS
   EPERM bug, whose fix changed the head and forced the 1.4 h Linux identity rerun and the 0.8 h Mac wait (r32:1205).

6. **Waiting on owner round 2 held Stage C back by about a day, and it could have filled the Mac's longest idle
   stretch.** The 68 h wait is calendar time in a planning thread, not machine time. From 23 Nov 20:44 SGT (the
   `native/` hold lifted, main:1105) to the answer, R2-1 was the only named blocker, and the owner then picked the
   recommended option. With about 2.5 h of council and 6.2 h of build after an answer, Stage C could have started
   games around 24 Nov 05:30 SGT. Round 31 held the Mac until 10:15 SGT, so the upper bound on Mac hours lost is the
   11.2 h idle stretch of 24 Nov 10:15-21:27 SGT. Whether a council could have answered R2-1 is a question for the
   parent: the owner approved Stage C as planning-only with runs after a reviewed plan (main:1004) and set its arms
   (main:1009); `notes/campaign_protocol.md` step 2 says the owner approves a pre-registration, while AGENTS.md
   "Autonomy" (19 Nov) gives plan approval to the council.

7. **Linux plays few games.** Linux played games for about 6% of 23-25 Nov. It is about 4x slower per worker
   (main:1231), and Round 32's Linux forecast was 36 h against 5.85 h on the Mac (r32:1209). Stage B ran on Linux
   only because shop25 held the Mac.

8. **A side-by-side panel split by deals, not by workers, left the Mac part-idle.** The C2-O split gave 3 workers
   14,000 games, so that shard needed a restart (main:1234-1236). The owner's proportional-split rule (main:1233)
   now covers this.

## Limits of this audit

- Review hours are estimates from launch-to-result rows. Not every launch has its own row.
- Build hours include time children spent waiting for reviews. The logs do not separate coding from waiting.
- The Mac calendar assumes the Mac was available whenever no row says otherwise. The Mac's `pmset -g log` has no
  Sleep or Wake events even for the two known offline windows of 25 Nov, so it cannot confirm availability.
- Round 32's scoring run and close-out were still running at the cut-off (15:12Z 25 Nov), so its totals will grow.
