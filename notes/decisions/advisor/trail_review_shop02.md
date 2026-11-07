# shop02 trail review (fresh Fable sub-agent, 8 Nov 2026, campaign protocol step 7)

**Verdict: HOLDS WITH FIXES.** Every number in notebook entry 42, the README row and the campaign log's verdict
and result rows recomputes from `data/jackdaw_42404f6/per_seed.csv`, `eval_summary.csv`, `data/shop02/*.txt`,
`logs/shop02_lanes.log` and the TensorBoard records. The frozen pre-registration's sha256 matches the freeze row and
the file at commit 450cb95; no code, test or script under `scripts/`, `tests/` or `logs/` changed after the freeze
(only data, logs, notes, site and README). The pilot, the six replays, the thread-cap replay and the readouts running
as frozen are all disclosed in the log, the pre-registration and the entry. The fixes below are wording (two
sentences that overstate a check and a win count), one missing log row for seed 3, one undisclosed deviation from the
pre-registration's Schedule section (no advisor round after seed 3's training), one evidence pointer that does not
show the count it supports, and one lapsed owner question that never reached `owner_questions.md`. None changes the
result or the verdict.

Reviewed read-only: no file under `data/`, `runs/`, `scripts/`, `notes/` (other than this note) or `site/` was changed.
Scratch under `logs/shop02/trail_review/` (`recompute.py`, `zero_jokers.py`, `zero_jokers.txt`, `pass_rates.txt`), at
most one core, no game played, no panel row. The thread's own transcript
(`~/.claude/projects/-home-lostcase-personal-projects-balatro-rl/4f702d12-7e90-46c4-b6d0-6a97e0392267.jsonl`, 06:44Z
to 17:48Z on 7 Nov) was read for the owner-facing replies and the commands run. The advisor tool (Fable) was consulted
once before writing and once on the finished note.

## 1. What was checked and holds

| claim | where | check |
|---|---|---|
| Primary: s1 +2.800 +/- 0.539, s2 +2.627 +/- 0.523, s3 +2.990 +/- 0.559; copies-mean +2.806 +/- 0.392 (CI +2.413 to +3.198); better/worse/same 189/49/62, 188/45/67, 196/51/53; HELPS | row 132, `primary.txt`, entry 42, README | recomputed from `per_seed.csv` to the third decimal (`trail_review/recompute.py`) |
| vs C: +2.01 / +1.83 / +2.31; copies-mean +2.05 +/- 0.44 (CI +1.61 to +2.49); REACHES C | row 133, `vs_C.txt`, entry 42, README | recomputed exactly; the `ft01_sK@1M+shopC` rows equal the `shop01b_sK+shopC` rows (11.06 / 11.24 / 11.29) |
| Wins: shop02 s1 [100060, 100236], s2 [100236], s3 [100078, 100261]; shop01b only s2 100281; C 4 / 2 / 4 | rows 132-133, entry, README | recomputed from `per_seed.csv` |
| Sell-rule rows: shop02c +0.051 +/- 0.065, shop02c3 -0.006 +/- 0.119 | row 133, readouts 5, entry | recomputed exactly |
| Means 13.07 / 13.06 / 13.60; mean antes 4.85 / 4.86 / 5.04; max 24 | README row, entry | `eval_summary.csv` rows `shop02_sK` |
| Mode moved from 11 blinds to 14 | entry | histograms from `per_seed.csv`: shop01b modes 11 (74 / 70 / 64 games), shop02 modes 14 (64 / 60 / 64) |
| "Share of games that beat an ante, once there" table (Antes 4, 5, 7, all nine columns) | entry 42 | recomputed from `readouts.txt` section 2 deaths-by-ante plus wins; every cell and every n matches (`trail_review/pass_rates.txt`) |
| Deaths by ante, decisions per game (sells 2.64 / 3.44 / 3.07, BuyCard 7.0-8.8, Reroll 5.7-7.3, UseConsumable 1.64 / 0.11 / 1.78), Ante-4 deaths 48 / 50 / 39 | row 133 | `readouts.txt` sections 1-2 |
| Drift at 1M: agreement 0.675 / 0.681 / 0.663, NLL 1.011 / 1.008 / 1.106, hard 0.767 / 0.771 / 0.797, sell AUC 0.913 / 0.896 / 0.892; "mostly on rerolls" | rows 126, 129, 133; entry | `data/shop02/drift_sK_1000000.json`; Reroll agreement 0.96 to 0.32 / 0.32 / 0.22 on about 4,700 of 15,800 held-out decisions |
| Heartbeat 125: s1 agreement 0.685 / 0.691 / 0.711, SellJoker 0.489 / 0.515 / 0.552, BuyCard 0.830 / 0.849 / 0.762, SkipPack 0.457 at 750k (n 94); training blinds 10.65 / 11.23 / 11.84 | row 125 | `drift_s1_{250000,500000,750000}.json`; `readouts.txt` section 3 |
| Training curves: s1 10.26 / 10.98 / 11.60 / 12.04 (ref 9.59), s2 10.09 / 10.90 / 11.08 / 11.18 (ref 9.62); s2 UseConsumable 250k windows 0.007 / 0.007 / 0.002 / 0.004 | rows 126, 129, 130 | `logs/shop02/advisor_s2/tb_windows.py` on `runs/shop02_s2/tb` and `runs/shop02_s3/tb` (read-only), matches to the third decimal |
| Extension rule: rises +0.443 / +0.099 / +0.159, 1 seed, no extension; written before any panel row | rows 133, entry | `extend.json`; lanes log: `done extend` 15:50:45Z, `start plain_s1` 15:50:45Z |
| Training times 163.4 min at 102 steps/s (s1), 186.1 at 90 (s2) | rows 126, 129 | `logs/shop02_lanes.log` |
| Stop rules passed at 250k / 500k / 750k / 1M, trunk gate 4 of 4 per seed | rows 125-133, entry | `checks.jsonl`: 12 `stop` records with `fired: []`, 12 `trunk` records; lanes log `passes` at every checkpoint and on every `final.zip` |
| Pilot (row 127): sells 2.8 vs 0.47, rerolls 7.2 vs 8.1 per game | row 127 | `advisor_s1/pilot.log`: 2.80 vs 0.47 sells; 0.5205 x 13.83 = 7.2 and 0.7739 x 10.47 = 8.1 |
| Second smoke 113 / 108 / 117 steps/s | row 119, pre-registration | `smoke2a.log`, `smoke2b.log`, `smoke2c_resume.log` |
| Drift readout reproduces the BC held-out exactly (0.92635 / 0.20308) | row 117, pre-registration | `logs/shop02/drift_check_shop01b_s1.json` |
| Thread-cap replay 60 / 60 rows identical | row 118, pre-registration | `logs/shop02/threadcap_replay.log`: VERDICT PASS, arms A and C and the plain path IDENTICAL |
| sha256 58a59f01... of the frozen pre-registration | row 122 | `sha256sum` on the working file and on `git show 450cb95:...` both give 58a59f014b127ffadf2a1c17e723ea5dc5cead15a2b567ef064c83e2998e5398 |
| No code change after the freeze | (2) | `git diff --stat 450cb95..HEAD` outside `logs/ data/ notes/ site/ README.md` is empty; `logs/shop01_primary.py`, `logs/shop01c_primary.py`, `logs/shop02/readouts.py`, `logs/shop02/drift_readout.py` unchanged; working tree clean |
| Full suite green before the launch | row 121, review condition | `full_suite.log` ends 220 passed at 07:22:56Z; the unit started 07:27:07Z |
| Lane command equals the frozen recipe | pre-registration | `scripts/shop02_lanes.sh` `TRAIN` flags, `--workers 1 --worker-threads 1` plain rows, `--chunks 5 --workers 5 --worker-threads 1` arm A, as frozen |
| No checkpoint or 2M panel row was played | pre-registration readout 6 | `eval_summary.csv` has no `shop02_sK@...` row |
| 16 shop02_s2 games end at Ante 4 or later with no joker, 14 at a boss; shop01b_s2 6; seeds 1 and 3 0 to 2 | row 136, entry, `shop02_result.md` section 5 | recounted from `runs/shop02_sK_panel/results.json` and `runs/shop01b_sK_panel/results.json` rows (`n_jokers_at_end`, boss = blinds mod 3 == 2): 16 (14 at bosses), 6 (5), s1 1, s3 0 (`trail_review/zero_jokers.txt`) |
| Economy figures in the entry (interest $2.4 vs $0.5 per round; 1.2 joker buys per game at Ante 4 vs C's 0.4; $50-90 at shops from Ante 5; $100-170 on 100279) | entry 42 | `logs/shop02/result_review/mech.txt` (interest/round 2.44 / 2.37 / 2.61 vs 0.52 / 0.50 / 0.64 and 0.58-0.61) and `shop02_result.md` sections 4 and 6 |
| Published URLs given to the owner | AGENTS.md step 2 | the 17:48Z reply links the tailnet notebook and results page, which README line 27 names as the published copies |

Row hygiene (check 3): all 25 rows from "thread picks up shop02" (row 114) to the end (row 138) have six non-empty
fields; every evidence pointer I followed resolves to a file that shows what the row claims (the exceptions are flags
4 and 5 below); no in-range row quotes the owner directly, and the pre-registration's one owner quote ("go with the
recommendations") matches `owner_questions.md` round 2 word for word.

Disclosures present and correct: the thread-cap replay of 20 recorded panel seeds (row 118 and the pre-registration);
the seed-1 advisor's 30-game non-panel pilot with blinds hidden (row 128 and `shop02_seed1.md`); the result reviewer's
six replays of recorded panel games (row 135 and `shop02_result.md`); the readouts running as frozen because the
optional economy readout was never approved (row 133 and the entry's Disclosures paragraph). The verdict row names the
frozen rule and its sha256 and states the missed prediction. The entry states the miss, the wrong premise, the
survivorship caveat (as "its extra survivors die at Ante 7"), the sampled-training caveat, the seed-2 hand-player
finding as a post-mortem item that depresses the result, and the limit (late hoarding).

## 2. Flags

1. **`site/lab_notebook.html` entry 42 ("Not a loophole" paragraph) and the 17:48Z owner reply: "interest never passed
   the $5 cap" is false as written.** `logs/shop02/result_review/mech.txt` has `interest_gt5` 1 for shop02_s2 (max 8),
   12 for shop02_s3 (max 10) and 2 for shop01b_s2 (max 8); `mech2.txt` lists the four games (shop02_s2 100239,
   shop02_s3 100239 and 100293, shop01b_s2 100120), every one holding To the Moon, the joker that adds $1 interest per
   $5 held, as in the real game. The result review says this correctly ("above $5 only in 4 games, all holding To the
   Moon"); the entry and the reply flattened it. Row 134's "interest capped at 5 ... interest_gt5 0" cites shop02_s1
   only. Fix: entry wording "interest went above $5 only in four games holding To the Moon, which raises it in the real
   game too", and a superseding log row for row 134's clause. This is a wording error, not a loophole.
2. **`README.md` line 51, entry 42 ("Its limit" paragraph) and the owner reply: "5 seeds won vs C's 10".** These are
   games across three copies (5 of 900 against 10 of 900). Distinct panel seeds are 4 and 4 (100060, 100236, 100078,
   100261 against 100079, 100230, 100276, 100279). Fix: "5 wins in 900 games against C's 10".
3. **Entry 42 "Settings" paragraph: "2.7-3.1 h per seed".** The lanes log gives 153.3 / 163.4 / 186.1 min, so 2.6-3.1 h.
4. **`notes/decisions/shop01_campaign.tsv`: seed 3's training has no result row and no advisor round.** Seeds 1 and 2
   have rows 126 and 129 (time, steps/s, curve, drift, extension vote); seed 3's completion (153.3 min, 109 steps/s,
   windows 10.52 / 11.31 / 12.06 / 12.22 against a 9.98 reference, drift 0.663, UseConsumable share 0.012-0.015 so it
   found the Planet lever like seed 1) appears only in `logs/shop02_lanes.log` and `readouts.txt`. The frozen
   pre-registration's Schedule section says "After each seed's training, an advisor round (protocol step 6)"; seed 3 got
   none, because the frozen lane goes from `done train shop02_s3` (15:50:33Z) to `start plain_s1` (15:50:45Z) twelve
   seconds later, so no round could sit between them. The result review (17:46Z) covered seed 3 with the panels. This is an
   undisclosed deviation from the frozen document; it changes nothing (checks 4 of 4, no rule fired) but must be said.
   Fix: one `facts` row with seed 3's training numbers and one `process` row stating the Schedule sentence could not be
   met for seed 3 and what covered it.
5. **Row 136's evidence pointer does not show its count.** `logs/shop02/result_review/replay_zero_jokers_s2.txt` holds
   four replays (100132, 100159, 100221, 100071) and `replay_100079_s2.txt` a fifth; no committed output counts 16 against
   6. The count is right (recounted here from the arm A `results.json` rows: 16 with 14 at bosses; 6 with 5;
   `logs/shop02/trail_review/zero_jokers.txt`). Fix: a row pointing at the recount, or commit the reviewer's counting
   script if it exists.
6. **Entry 42 lacks the headline-metric sentence.** The result review's item 6 asked the write-up to say that own-shop
   wins went from 1 to 5 in 900 games, so the panel win rate is about 0.6%, and 300 seeds cannot measure that change.
   The entry gives "5 against 10" and the ante shift but never names the win rate, the project's headline number
   (AGENTS.md Goals, Goal 2). Fix: one sentence under "What this does and does not mean".
7. **`notes/decisions/owner_questions.md`: the optional economy-readout question never reached the file.** The
   transcript shows it asked under "Decision needed" in four heartbeat replies (11:48Z, 13:27Z, 13:32Z, 15:27Z), each
   with options and a recommendation and the deadline; it was never answered and lapsed when the readouts ran at
   16:23Z. The global rule keeps every open question in the file. Fix: record it as a closed item (asked, lapsed,
   readouts ran as frozen, the economy numbers came from the result review instead).
8. Cosmetic: rows 117, 118 and 119 share one timestamp (07:09:55Z) although the thread-cap replay ran at 06:54Z and
   the smokes earlier; the `ts` column is the logging time, not the event time. No fix needed; worth knowing when
   reading the log.

Round 3 (check 5): all seven questions carry options and a recommendation, are numbered with the blocking ones first,
and the 17:48Z reply opened with them under "Decision needed" with the reasons underneath, as AGENTS.md Goal 1 asks.
Q1 is self-contained except that "+ C rows played, not reused" is explained only in entry 42 (the hand player would
no longer be ft01's, so the recorded `ft01_sK@1M+shopC` rows stop applying); one clause would fix it. Q5 is the right
place for the critic question (see Attention). Q3 leans on the seed-2 finding that the entry explains.

## 3. Attention (for the owner)

- **You sent no message during this thread.** From pick-up (06:44Z 7 Nov) to close-out (17:48Z) the only inputs were
  the heartbeats. The freeze, the launch, the "no amendment" calls and the readouts running as frozen all ran under
  round 2's one-line approval ("go with the recommendations") and the standing instructions. That is what the flow
  allows; it is still a whole experiment decided without you, and round 3 is where you catch up.
- **Round 2 Q3's recorded rule says "only the shop head trains"; the critic (value network) trained too.** The
  pre-registration cites the approved recommendation (`shop01c_result.md` section 6, "shop head and value head
  trainable") and round 3 Q5 asks you to confirm. The technical reason is sound (the critic cannot move hand play; the
  trunk gate proves hand play is bit for bit ft01's), but the one-line rule in `owner_questions.md` and what ran differ,
  and the file should be corrected when you answer Q5.
- **The prediction missed by about five times in the favourable direction** (+0.0 to +0.6 predicted, +2.81 measured;
  vs C -0.7 to -0.2 predicted, +2.05 measured). The entry says so and names the wrong premise. The seed-1 advisor round
  flagged it at 11:48Z from the training curve, four hours before the first panel row: the trail caught it where it
  should.
- **Flag 1 is a wording slip, not a retraction.** The four games with interest above $5 all held To the Moon, which
  raises interest in the real game; the result review had it right.
- **The seed-2 hand player sells its board at some boss blinds** (16 of 300 shop02_s2 games end with no joker, 14 at
  a boss). It has been in every seed-2 row since ft01 and was never recorded. It lowers seed 2's numbers. Round 3 Q3
  decides what to do about it; shop03's design should treat it as a known hand-play fault.
- **The results dashboard still shows no shop recipe** (shop01 to shop02). Fourth carry; round 3 Q6.
- **The optional economy readout lapsed** (flag 7). Nothing was lost: the arm A events were recorded, and the result
  review computed the economy numbers from them after the freeze, which the entry discloses.
- **Recorded panel games were replayed twice, by different hands.** The thread itself replayed 20 recorded panel
  seeds of shop01b_s1 through three paths (plain row, own shop, + C: 60 rows) at 06:54Z for the thread-cap check you
  asked for in round 2 Q7; the result reviewer replayed six recorded games to inspect them. The seed-1 advisor also
  played a 30-game non-panel pilot with blinds hidden. Each is disclosed, each replay reproduced its recorded row, and
  nothing was chosen from them.

## 4. Recommendations

1. Apply flags 1-3 and 6 to entry 42 and the README row (wording only), rebuild the page, and tell the owner in the
   next reply that the interest sentence was corrected and why.
2. Add the log rows for flags 1, 4 and 5 (superseding row 134's clause; seed 3's training numbers and the Schedule
   deviation; the empty-board recount pointer).
3. Record the lapsed readout question in `owner_questions.md` (flag 7) and, when Q5 is answered, correct round 2 Q3's
   "Rule taken" to "trunk frozen; shop head and critic train".
4. Then write the handoff (protocol step 8). Nothing here blocks closing shop02.
