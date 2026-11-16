# shop20 plan: LH v2 from Ante 4 against LH2AO (fixed shop13c finals, obs v2, no training)

Round 21 (`notes/decisions/owner_questions.md`, decided by recommendation). Facts: `rust_port/shop20/facts/facts.md`
(A1-A4, B1-B3 by the facts sub-agent; C by the coordinator). Advisor: the built-in advisor tool (Fable). Never a reward
term: nothing is trained.

## 1. Question and why it matters for the win rate
The facts asked whether hand-play search still has headroom above LH v2, or whether board strength is the limiter.
On 150 unseen deals (933000-933149, now spent):
- **Search budget at Ante 5+ is under the bar.** Halving LH's draws changes nothing measurable (+0.067 +/- 0.161).
  A player that peeks at the real future draws adds only +0.167 +/- 0.141 (depth 2) and +0.244 +/- 0.152 (depth 3)
  over LH2AO. In 43-55% of the peek arms' lost blinds no winning line existed within the search: the board is short.
  LH's preview of a clearing play is wrong in only 2-4% of cases (C).
- **Exposure before Ante 5 is the one hand-play lever near +0.3.** LH runs from Ante 5, and Ante 4 Boss is about 12% of
  AO losses. LH at Ante 4 only cleared 20 Ante 4 Bosses that AO lost, against 7 the other way, on the same deals. The
  forecast for LH from Ante 4 through 8 (arm `LH2AOa4`) against LH2AO is **about +0.23 (range +0.13 to +0.33)**
  (facts C, with its bias: a4only was the best of about six variants on that block).
This is the largest change the facts support at fixed checkpoints. It does not reach +0.3 at its point forecast, and the
plan says so. Board strength, the larger limiter, has no tested mechanism yet. Its facts are gathered beside the run
(section 6) for shop21.

## 2. Design
- **Agents:** shop13c_s1-s3 finals (+ov2), sha256 164f0d2c / e0a25f7e / 68de30e4, pinned at launch.
- **Arms:** `LH2AO` (frozen as shop11-18 ran it: LH v2 from Ante 5, draws 8, depth 2, AO shop rule) and `LH2AOa4`
  (identical, except LH also plays Ante 4: `lh_var=(8, 2, 4, False, 8)`, built at cf993c33 by the facts stage). One
  change: the start ante.
- **Block:** never-played deals **951000-951799** (800 deals), greedy, both arms, all three copies: 4,800 games.
  933000-933149 chose the question and stays out of the primary.
- **Cost:** about 156 worker-seconds per deal and copy (LH2AO 71 s, LH2AOa4 85 s, measured); 4,800 games at W=12 is about
  **8.7 h**. The block is sized for the low end of the forecast (section 3).

## 3. Rule (fixed before data)
- **Primary P = LH2AOa4 - LH2AO**, mean blinds beaten, deal-paired: for each deal, the mean over the three copies of
  (a4 - LH2AO); P is the mean over 800 deals; 95% half-width 1.96 x sd / sqrt(800).
- **Verdict:** HELPS = lower end above 0, validity PASS, exposure met, loophole review clean; HURTS = upper end below 0;
  otherwise NO MEASURED READING. Per-copy differences printed beside.
- **Forecast, written before data:** P about +0.23 (range +0.13 to +0.33); half-width about **0.092** (a4only - AO read
  +/-0.268 on 94 deals, the same structure of an Ante 4 change; 0.268 x sqrt(94/800)). Power at the low end (+0.13):
  about 0.79; at the point forecast: 0.998 (corrected per section 9.3; first written as 0.75 / >0.99).
- **Exposure gate:** in every copy, LH changes the network's choice at Ante 4 in at least 100 of 800 games.
- **Scope:** the interval is deal uncertainty for these three fixed copies (test-time change, no training-copy spread).

## 4. What the result decides (fixed before data; amended by section 9 before any build or game)
- **Gates first.** If validity, prefix identity, pins or the loophole review fail, no verdict and no route below is
  issued; the failure is reported and diagnosed. A failed exposure gate is reported explicitly and blocks HELPS / HURTS.
- **HELPS:** LH2AOa4 becomes the reference hand player for the fixed agents, and later hand-play or shop tests measure
  against it.
- **Upper end below +0.15 (valid, exposed, clean comparison):** the mean benefit of **this Ante 4 extension of this LH
  (depth 2, 8 draws) on the three fixed shop13c finals** is bounded below +0.15 at 95%. Further earlier-ante LH work is
  deprioritized, and shop21 moves to board strength as a **resource decision**. This does not show that other
  hand-play mechanisms (wider or deeper search, tie handling, preview repairs, other hand players) are exhausted.
- **Both** (HELPS with upper end below +0.15): LH2AOa4 is adopted as the reference, and further earlier-ante work is
  deprioritized.
- **Otherwise (NO MEASURED READING with the upper end at or above +0.15):** recorded, and not rerun without a new reason.
- Whatever P reads, shop21's direction is chosen from the board-strength facts (section 6) and this result together.

## 5. Controls and validity
- **Prefix identity:** LH2AOa4 equals LH2AO in every blind row before the first Ante 4 decision, on every deal (no LH
  call before Ante 4 in either arm).
- **LH2AO's identity:** config hash equal to shop17's LH2AO identity (`data/shop17_confirm910000/.../identity.json`).
- **Validity:** 800 deals per cell once each, no masked actions, no dead ends, no truncation, LH replacements legal.
- **Loophole review:** blinds counted from blind rows match `runs.csv`; no win below 24 blinds; Mr. Bones noted.
- **Obelisk tracking line** in the readout (standing owner item; no build unless exposure changes).
- **Wins** per arm printed (descriptive).

## 6. Beside the run: board-strength facts for shop21 (no games)
From existing AO records (shop19's 24,000 AO games on 950000-950999 and the shop20 facts block): what separates
boards that reach Ante 7+ from boards that die at Ante 5-6 at the same ante (jokers by class and count, hand levels if
recorded, money). Read-only, Linux awk or one Mac core, so the run keeps its workers. Output
`rust_port/shop20/board_facts.md`. No recommendation in it; shop21 decides.

## 7. Build and tests (minimum list)
- **Code:** a production guard so `LH2AOa4` / `LH2AO` on 951000-951799 run only through the production script; the
  readout `scripts/shop20_check.py` (P, per copy, exposure, validity, prefix identity, Obelisk, wins), with a short test.
  No `native/` or observation change, so no clean-clone regression.
- **Tests:** the files changed, once, on the Mac at the final code.
- **Smoke:** both arms on 10 non-panel deals (960000-960009 are spent; use 976000-976009) on shop13c_s1, through the
  production script, with timing.
- **Pins:** model sha256 and LH config hash at launch.

## 8. Deals
Spent so far: see `handoff.md`, plus 933000-933149 (shop20 facts) and 976000-976009 (shop20 smoke). The primary block
951000-951799 has never been played.

## 9. Sol plan review r1 (DISAGREE; `advisor/shop20_plan_sol_r1.md`) and the changes taken, before any build or game
1. **Must-fix: the exhaustion verdict is narrowed** (section 4 rewritten; Round 21 Q5 likewise). An upper end below
   +0.15 bounds this Ante 4 extension on these three finals only; moving to board strength is a resource decision.
2. **Forecast labels.** The 4.35 / 3.57 continuation counts and the 5.92 / 5.58 scale *include* the Ante 4 Boss
   (strictly after it: 67 / 18 blinds; 4.92 / 4.58). Either reading gives +0.233. The forecast is a **selected,
   assumption-based heuristic**: outcome-selected subgroups, other Ante 4 changes omitted, later LH benefit assumed to
   transfer to rescued boards. The +0.13 to +0.33 range has no declared coverage (net-flip SE about 5.8 with deals
   clustered across copies). facts.md C is relabelled.
3. **Half-width and power.** 0.092 is a variance proxy from a4only - AO (0.0917 at 800 deals), not a measured
   a4 - LH2AO variance (a4only - LH2AO scales to 0.108). Under the 0.092 proxy, power for HELPS is about 0.79 at +0.13
   and 0.998 at +0.23 (section 3's 0.75 / >0.99 superseded).
4. **Prefix identity, specified.** The checker compares the keyed, complete sequence of blind rows with ante < 4
   (all recorded fields, entry and end boards included, missing or extra rows fail) between the two arms on every
   copy and deal; games that end before Ante 4 need no LH row; the first Ante 4 blind's entry fields are compared
   separately and its end fields are not. The first logged LH row is not taken as the first routed call (step-asides
   are not logged). Later Monte Carlo samples are not promised identical (earlier calls advance LH's call index k).
5. **Exposure gate, specified.** Per copy, the count of distinct games with an LH row at `ante == 4 and changed == 1`
   (pilot: 86 / 80 / 81 of 94); gate >= 100 of 800.
6. **Claims qualified.** "Search budget under the bar" and "board strength the larger limiter" are diagnostic evidence
   motivating the priority, not measurements (d16 has 7 deals; the peek arms are limited search points; no board
   intervention was measured). The 2-4% preview figure covers immediate clearing plays in the peek cells only.

## 10. Result (production 18:43:55Z 15 Nov - 04:31:53Z 16 Nov UTC, 02:43-12:31 SGT; 9.8 h at W=12)
Source: `rust_port/shop20/results/out/readout.txt` and `pipeline_status.txt` (Mac clone `~/jru/shop20_work/run` at
06a89ec7; results.json sha256 50837c226cc075cb); recorded cells `data/shop20_lh4_951000/` (blinds gzipped, raw on the Mac).
- **Gates:** validity, pins, prefix and loophole all PASS. Prefix identity holds on 800 / 800 deals per copy (717 / 724 /
  711 reach Ante 4). Exposure MET: 705 / 700 / 700 of 800 games with an Ante 4 LH change.
- **P = LH2AOa4 - LH2AO = +0.160 +/- 0.077 (95% CI +0.084 to +0.237), sd 1.109 over 800 deals: HELPS.** Per copy:
  +0.140 (CI -0.002 to +0.282), +0.224 (+0.101 to +0.347), +0.117 (-0.006 to +0.241). Recomputed by the coordinator with
  awk from the recorded `runs.csv` (800 games per cell): +0.1604, half-width 0.0769.
- **Route (section 4):** HELPS, upper end +0.237 >= +0.15, so only the HELPS route applies: LH2AOa4 becomes the reference
  hand player for the fixed agents. shop21 is chosen from this result and the board facts together.
- **Against the forecast:** P sits at the low end of the heuristic range (+0.13 to +0.33; point +0.23); the selection
  bias the plan named is consistent with that.
- **Means:** LH2AOa4 14.855 / 15.096 / 15.085; LH2AO 14.715 / 14.873 / 14.967. Wins 42 vs 40 of 2,400 (descriptive).
  Ante 4 Boss cleared 637 / 648 / 631 vs 607 / 616 / 620.
- **Loophole review (coordinator, recorded CSVs):** in every cell, beaten blind rows per game equal `runs.csv` blinds;
  no game above 24; every win has 24; no dead ends, no masked actions. Mr. Bones saves 2-4 per cell.
- **Obelisk tracking line:** 16 games hold Obelisk in each arm (of 2,400); no exposure change; no build.
- **Cost:** LH2AO 72.9-77.2 s per game, LH2AOa4 96.1-100.8 s (worker seconds); 9.8 h wall time against the 8.7 h estimate.
