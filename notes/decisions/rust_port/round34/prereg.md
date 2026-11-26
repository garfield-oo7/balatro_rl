# Round 34 pre-registration: DRAFT v1 (27 Nov 2026, about 04:30 SGT)

Drafted by the Round 34 design sub-agent (Opus 5.5, high) for the Sol + Opus plan council. Not frozen.
- **Agreed text:** `round34/lever_decision.md` (lever council passed at r2; S1-S5 and the first step).
- **Facts:** `round34/facts/prereg_facts.md`, cited as "facts 6.2" and so on.
- **Open:** two choices (section 0). Every other value below is either agreed text or a facts number.

## 0. The two open choices

### Choice 1: the pilot kill

| Option | Rule (pass = go to the fresh stage) | Pass at zero effect | Pass at +0.25 blinds, +0.8 pp | Pass at +0.25 blinds, 0 pp |
|---|---|---|---|---|
| **K-S** (Sol r2) | net wins >= 8 (candidate wins >= 39 against the parents' 31) | 0.06-0.19 | 0.46-0.49 | 0.06-0.19 |
| **K-S+** (Sol r2 + Opus r2) | K-S and paired blinds >= 0 | 0.03-0.12 | 0.43-0.46 | 0.06-0.18 |
| **K-O** (Opus r2) | paired blinds >= +0.10 and net wins >= 0 | 0.14-0.19 | 0.67-0.77 | 0.43-0.45 |

Ranges span the normal approximation and the simulation on the real parent outcomes, without spread stops (facts
9.3). With Sol's win spread stop added, K-S keeps only 0.10-0.46 at +0.8 pp, because the pilot's win spread grows with
the candidate's wins in this stack (facts 9.2, 9.3b).

### Choice 2: the fresh verdict's primary

| Option | HELPS when | Power at +0.15 / +0.4 pp | at +0.25 / +0.8 pp | at +0.25 / 0 pp |
|---|---|---|---|---|
| **V-W** (Sol) | the paired 95% interval of the win difference is wholly above zero | 0.15-0.29 | 0.47-0.81 | 0.03 |
| **V-B** (Opus; Rounds 27 and 29) | the paired 95% interval of the blinds difference is wholly above zero **and** the win difference's point estimate is >= 0 | 0.41-0.44 | 0.86-0.88 | 0.46 |

Both report the other measure with its interval. Win spread 0.11-0.165 (central 0.137); blinds spread 3.1 (facts 9).

### Recommendation: K-O with V-B, as a pair

- **The kill and the primary must match.** A wins gate feeding a blinds verdict, or the reverse, loses a third or
  more of the route's power (facts 9.3, joint table: Sol gate into a wins primary 0.30 at +0.25 / +0.8 pp; K-O into
  V-B 0.61; K-S+ into V-B 0.40).
- **Power.** The fresh stage detects about 0.22 blinds at 80% power but only about 1.0 win point (0.8-1.26). The
  forecast is +0.10 to +0.25 blinds and 0 to +1 win point (lever decision; Opus r2 3.1). Under V-W a real gain in this
  range most often ends "unresolved". End to end, K-O with V-B passes a +0.25 / +0.8 pp effect about 61% of the time,
  K-S with V-W about 30%. Both pass a null about 0.4%.
- **Precedent.** The records twice show a plain continuation gaining blinds while wins stay flat (Opus r2 Table 1).
  LHF itself became the baseline on blinds with wins flat (Round 29: +0.153 blinds, wins +0.0003).
- **What a V-B HELPS claims, plainly:** "on fresh deals, swapping in the three P copies beats more blinds, and wins did
  not fall (point estimate)". It does **not** claim the headline win rate rose. The win interval is reported beside it
  and the panel row is published either way. The owner's headline stays the panel win rate.
- **Cost of the recommendation.** K-O passes a null slightly more often (0.14-0.19 against 0.06-0.19), which costs about
  1-2 more expected Mac hours at zero effect (section 11).
- **If the council picks V-W**, take K-S or K-S+ with it, and price the win spread stop's effect (choice 3 in section
  6.3) before the freeze.

## 1. Question

Does the network trained one more million steps by Stage C's plain recipe (P slot 1) improve the headline stack
LHF2RR78AOa4 when it replaces the shop13c parents, everything else unchanged? This is the learned shop's first test
inside the headline stack. Nothing trains.

**Terms.**
- **95% interval:** the range that would contain the true difference in 95 of 100 repeats of the experiment; "wholly
  above zero" means a gain is shown. **80% power:** the chance the design shows an effect of that size when it is real.
  **pp:** percentage points of win rate (3.4% to 4.2% is +0.8 pp).
- **Candidate:** the three fixed copies `shop26c2p1_s{1,2,3}+ov2`. **Parent:** `shop13c_s{1,2,3}+ov2`, the network of
  today's baseline.
- **Lineage k:** candidate copy k is the +1M continuation of parent copy k; they are compared only with each other.
- **Paired deal difference:** on one deal, the mean over the three lineages of (candidate minus parent), for blinds or
  for a win (1 or 0).

## 2. Hypothesis and feasibility

**Hypothesis.** In LHF2RR78AOa4 the candidate beats more blinds than the parents on fresh deals: about +0.10 to +0.25
blinds per game, with wins between 0 and +1 point (Opus r2 3.1, a planning forecast from named measurements).

**Basis** (lever decision, Opus r2 Table 1): the same recipe from the same parents beat them on the panel in the AO arm
by +0.280 blinds (deal SE 0.132); a +2M chain's gain carried into an LH stack in full (difference of differences
-0.040, SE 0.068); slot 1 ranks 2nd, 2nd and 1st of five in its lineages. Unmeasured: how much RR78 and LHF overlap with
what a better network does.

**Feasibility (process note rule 1).** Under the recommended pair, the pilot passes a null 14-19% of the time and a
+0.25 / +0.8 pp effect 67-77%; the whole route passes the latter about 61% and a null about 0.4% (facts 9.3). Under
K-S with V-W the route passes +0.25 / +0.8 pp about 30%. Expected Mac time at zero effect is about 7 h (section 11).

**Claim wording for every result:** "the total effect of swapping these three fixed networks into LHF2RR78AOa4 on these
deals". It is about these copies, not about the recipe: a pass says nothing about another training seed (Opus r2 1).
The candidate also plays hands, so the result cannot be credited to shop learning alone (Sol r2).

## 3. Recipe and arms

- **Baseline:** LHF2RR78AOa4 with the parents (Round 29; LHF, RR78 and AO scopes unchanged).
- **One change:** the network. Candidate arm = LHF2RR78AOa4 with `shop26c2p1_s{1,2,3}+ov2`.
- Greedy, observation v2, the official Rust wheel (Mac sha256 cded1ff5..., Round 29's; facts 2.2).
- **Models**, pinned by `final.zip` and `manifest.json` sha256 (facts 1.3). Copied by explicit copy with sha256 from
  the archive paths; the parents' `manifest.json` must come too (Round 32's first Mac launch failed without them).
- **No new arm.** The arm sets `ao`, so the joker reorder is kept.

## 4. Deals

| Stage | Deals | Games | Control |
|---|---|---|---|
| Smoke | 12 spent copy-deals in 980000-980999 outside the pilot (facts 10): per lineage, the first 2 played-LHF pairs with `exposed` 1 and the first 2 control fills with world blinds >= 9, in hash order ranks 300-999 | 12 parent + 12 candidate | parent replays against Round 29's raw games |
| Pilot | 980000-980999 ranked by ascending `sha256("round34-fixed-p1-v1:<deal>")`, ranks 0-299 (deal list sha256 5135aaba..., facts 3) | 900 candidate | Round 29's stored `world_*` outcomes (31 parent wins) |
| Fresh | 927000-928499 (1,500 deals) | 4,500 candidate + 4,500 parent | the parents, played now |
| Panel | 100000-100299, only after a fresh HELPS | 900 candidate | stored `shop13c_s*+ov2+shopLHF2RR78AOa4` rows (28 wins of 900) |

- Each stage's games come from a committed list file in `round31_list_text` form, pinned by sha256 in code; the route
  admits only listed games (section 13).
- **927000-928499 is unspent and unreserved** (facts 5). The freeze rechecks the ledger and the route reserves the block
  for Round 34's fresh stage. 928500-929999 stays unspent.

## 5. Smoke (24 games, one per launch host)

- **Parent replays:** each of the 12 must equal its Round 29 raw game stream by stream (`events`, `hand_events` with
  steps, `blinds`, `hands`, `game_end`, `ao_log`, `lh_log`, `rr_log`, `rr_track`, and `lhf_exec` on played LHF games),
  with timing keys dropped, through `round31_check.end_to_end_failures` (facts 2.1). Identity must match the archived
  identity except the obs v2 digest, which may move from 7d6e2895 to c700a58e only while `native/` equals 7db4fe359
  (the `closed_round_digest` rule, now in a script), and the model and engine pins.
- **Candidate games:** start, save, pass validity (no masked action, no dead end, no truncation), and carry the pinned
  model hash, obs v2 and module. They are not evidence.
- **Coverage across the 24 games:** at least one LHF decision, one RR78 swap and one AO changing firing. The parent
  replays meet this by construction (facts 10), so a candidate that never meets an F fight does not fail the smoke.
- Also prices both arms per game on that host (worker-s and bytes).
- **Any parent replay that differs stops the round** (agreed further stop): the archived control cannot be trusted at
  this head. Diagnose and report; no pilot.

## 6. Pilot and kill

### 6.1 Computation

On the 300 pilot deals, for copy k and deal d: `b(k,d)` = candidate blinds minus `world_blinds`, `w(k,d)` = candidate
`won` minus `world_won`, both from `data/round29_lhf_980000/pairs.csv`.
- Paired blinds: `B = (1/300) x sum over d of mean_k b(k,d)`.
- Net wins: `N = sum over k, d of w(k,d)` (900 copy-deals).
- Spreads: the SD over the 300 deals of `mean_k b(k,d)` and of `mean_k w(k,d)`.

### 6.2 Kill (choice 1; recommended K-O)

**K-O:** stop unless `B >= +0.10` and `N >= 0`. (K-S: stop if `N < 8`. K-S+: K-S, or `B < 0`.)

### 6.3 Further stops (agreed; the spread stop follows the primary)

1. The smoke's parent replays differ from Round 29 (section 5).
2. Any pilot game missing or invalid: the pilot is unresolved, which stops.
3. **Spread stop, tied to the chosen primary** (lever decision: "a fresh 80%-power detectable effect above 1.00 win
   point (or 0.25 blinds)"): with V-B, stop if the blinds spread exceeds 3.46; with V-W, stop if the win spread exceeds
   0.1383. Finding (facts 9.3b): in this stack the win spread rises with the candidate's wins, so the win stop removes
   about a third (central) to four fifths (high calibration) of K-S's passes at a real +0.8 to +1.0 point lift and
   almost none at zero. The blinds stop fires 1-10% of the time at a true spread of 3.0-3.2 and about 22% at 3.3,
   whatever the effect.
4. The fresh stage prices above 30 active Mac hours (section 10).

The pilot is spent-deal evidence for a go/no-go only. It never promotes anything.

## 7. Fresh verdict (choice 2; recommended V-B)

- **Play:** both arms on all 1,500 deals, 9,000 games, on the Mac only (Linux cannot fit 30 h; facts 6.2).
- **Per deal:** `Db(d) = mean_k (blinds_cand(k,d) - blinds_par(k,d))`, `Dw(d)` the same for `won`. `D = mean_d`, SE =
  sample SD over the 1,500 deals / sqrt(1500), 95% interval `D +- 1.96 SE` (`round28_check.interval`).
- **V-B:** HELPS when the blinds interval is wholly above zero and the win point estimate is >= 0. HURTS when the blinds
  interval is wholly below zero. Otherwise UNRESOLVED.
- **V-W:** HELPS when the win interval is wholly above zero. HURTS when it is wholly below zero. Otherwise UNRESOLVED.
- Computed only on a complete stage: 9,000 listed games, each once and valid, within the cap. Otherwise unresolved.

## 8. Panel (after a fresh HELPS only)

- The candidate arm on 100000-100299 (900 games, about 2.5 Mac h), recorded as `shop26c2p1_s{k}+ov2+shopLHF2RR78AOa4`
  rows. The parent rows are the stored ones (Round 29, e1bb69cf9; the smoke supports that this head plays them the
  same). Published even if it differs from the fresh result. Descriptive: the panel is 300 deals.
- One-line alternative (Sol r2): replay both arms on the panel (about 5 Mac h); it re-checks the stored parent rows
  on 900 games.

## 9. Secondary readouts (descriptive; fresh stage, and the pilot where marked)

- Per lineage: blinds and win differences with intervals (pilot and fresh).
- Wins gained and lost: copy-deals the candidate won and the parent lost, and the reverse (pilot and fresh).
- Mean blinds and win rate per arm; the other primary's interval.
- Where games end: end ante and blind (Small, Big, Boss) per arm; the share lost at each Boss of Antes 4-8.
- Scripted-rule activity per arm: LH changes, LHF decisions, RR78 swaps and rerolls, AO changing firings.
- Cost: worker-s per game per arm; bytes per game.
- The fresh parent arm doubles as a fresh baseline record on 927000-928499 for later rounds.

## 10. Stop rules and caps

| Stage | Time cap | Disk cap |
|---|---|---|
| Smoke + pilot | 4 active Mac h (Linux: converted as in Round 33 section 7) | 0.5 GB |
| Fresh | 30 active Mac h | 4 GB (1.25 x 0.33 MB x 9,000) |
| Panel | 4 active Mac h | 0.5 GB |

- **Active Mac hours** and enforcement through the final write: `round33_watchdog.py` unchanged (facts 7). A capped
  output never resumes.
- **Fresh price before launch:** `(4,500 x c + 4,500 x p) / W x 1.10`, with `c` the pilot's mean candidate worker-s
  per game, `p` the parent rate (103.4 worker-s, facts 6.1, times the smoke's replay-to-archive ratio) and W the worker
  count `machine.py` prints at launch. If it exceeds 30 h at that W, the stage waits for a W that fits; if it exceeds
  30 h even at W=15, the round stops (agreed). At the archive rate it fits at W >= 10 (28.4 h); with a 10% dearer
  candidate W=10 gives 29.85 h, no margin, and W=11 gives 27.1 h (facts 6.2).
- **For the council (non-blocking):** the price check and the cap are both 30 h. Option: launch only at a W whose price
  is at most 27 h (a 10% margin). Without a margin, a cap hit leaves the fresh stage unresolved after about 30 Mac hours.
- **Resume.** Each stage resumes per game (`run_job`'s checkpoint). To stop a run, terminate its watchdog; restart it
  under a new watchdog on the same output, which charges the gap as the watchdog's rules say (Round 33 amendment A1).
- **A stage stops** at its cap, on any identity or validity failure, or on a missing game; its result is unresolved.
- No amendment for a case the frozen allocation cannot reach (process note rule 3).

## 11. Expected cost and disk (measured rates, facts 6)

| Stage | Mac active h (W=12) | Raw disk | After `finalize_panel.py` |
|---|---|---|---|
| Smoke | about 0.1 | under 0.01 GB | |
| Pilot | 2.4-2.6 | about 0.3 GB | about 0.02 GB |
| Fresh | 23.7-24.9 (28.4 at W=10) | about 2.7-3.0 GB | about 0.18 GB |
| Panel | 2.5-2.7 | about 0.3 GB | about 0.02 GB |

- Expected spend at zero effect: about 2.6 + 0.17 x 25, so about 7 Mac h (K-O); about 5-6 h with K-S. At +0.15
  blinds / +0.4 pp: about 2.6 + 0.47 x 25 + 0.2 x 2.6, so about 15 h. At +0.25 / +0.8 pp: about 2.6 + 0.7 x 25 + 0.6
  x 2.6, so about 22 h.
- Disk rates come from Round 29 lines, which have no per-step trace or post-reset hash. If the route records them
  (section 13 item 2), the smoke's bytes per game reprice the disk caps before the pilot.
- Models: 6 x 7.4 MB. Job copies in `jobs/round34/{build,run}` (APFS clones on the Mac).
- Linux: the build, tests, readouts, and (only under the power rule) the smoke and pilot, about 10.5 h at W=8.

## 12. Order, host and monitoring

1. Build on Linux, tests first. Linux setup: `~/.cache/jdvenvs/py-rust023/` (facts 1.4).
2. Code review per section 15. Minimum tests 1, 3, 5 (facts 8).
3. Smoke on the launch host. Pilot. Pilot readout and stops.
4. Fresh stage (Mac only). Verdict. Fresh Sol result review (protocol step 6) and one GLM recompute of the verdict
   numbers (S5).
5. Panel after HELPS. Recording, notebook, results page, README (AGENTS.md "After every training run").

- **Host.** The Mac when idle and on AC (AGENTS.md); the owner approved launching there without asking again once
  preparation and tests are done (campaign row 1461). Power rule before each launch (`pmset` line in the launch row).
  Linux may take the smoke and pilot only when the power rule keeps the Mac out and the converted cap covers them; the
  smoke then runs on Linux too. Host pinned by stable id (facts 1.4); the host name is recorded, never compared.
- **Workers** from `scripts/machine.py` at each launch; a split run gives each process games in proportion to its
  workers (AGENTS.md).
- **Monitoring.** Mac runs under `nohup caffeinate` with an exit file and a Monitor until-loop over `ssh` on it (Round
  33 pattern), under the watchdog. A 2-hourly heartbeat (`schedule_task`, bound to the run thread) reports progress,
  worker-s per game against the price, and disk against the cap. Every result row goes to the campaign log in UTC; the
  owner reads SGT.

## 13. Build list (small; facts 1.2 and 7)

1. `rust_scripted_shop.py`: `ROUND34_ARMS = ("LHF2RR78AOa4",)`, the stage routes and list pins, the admission (Round 32
   pattern: listed (agent, deal) games only, everything else refused while set, refuses beside another round's
   admission), one `or` in `check_deal` before the Round 29 check, `check_round34_deal`, the 927000-928499 reservation,
   and the panel stage bound to the fresh HELPS receipt's sha256.
2. `rust_shop_panel.route_records()`: hand-event steps, trace and post-reset hash under the Round 34 admission.
3. `round34_run.py`: manifest (stage, lists, six model pins, code pins, git trees, host id, W, caps), run through
   `run_job`, `results.json` for `finalize_panel.py`; imports `round33_run` helpers; launched under
   `round33_watchdog.py`.
4. `round34_check.py`: list builder (smoke, pilot, fresh, panel), smoke comparator with the digest rule, validity,
   the pilot gate, the fresh verdict, a pairs export to `data/round34_p_lhf/`, and the panel row export (the Round 34
   admission also lets `--record-from` read the panel output).
5. Tests: admission and refusals, list pins, comparator on archived games, gate and verdict arithmetic on fixtures.

Nothing in `native/` or the observation code: no clean-clone regression.

## 14. Routing

| Outcome | What happens |
|---|---|
| Smoke parent replay differs | Stop. Diagnose the code drift; Round 34 is unresolved until a dated amendment restores identity or the council reroutes. |
| Pilot kill fires, or a further stop | Round 34 closes. The baseline network stays shop13c. Per S4, plain continuation then earns no training round; the next lever council starts with B (`shop_score`) second in both orders, priced first. The owner is told plainly why. |
| Pilot passes, fresh UNRESOLVED | The baseline stays shop13c. Record and publish; next lever council. |
| Fresh HURTS | The baseline stays shop13c. Record and publish. |
| Fresh HELPS | The baseline network becomes `shop26c2p1_s{1,2,3}+ov2` in LHF2RR78AOa4. Panel (section 8), recording and publication. Next round (S4): continue the deployed copies another +1M and judge them the same way. |
| Any stage incomplete or invalid | That stage is unresolved, which stops; diagnosis to the council. |

The Blue Deck bar (50% win rate, twice) is not reachable from this round.

## 15. Review plan (S5)

| Tier | What |
|---|---|
| Full review, a fresh Sol, at most 3 rounds | Route admission and refusals; model, list and host pins; the archived-control identity (smoke comparator and the digest rule); validity and completeness; the gate and interval arithmetic |
| One Sol round | Logging, formatting, input validation of files the code writes |
| Smoke | One real-job smoke per changed launch path (section 5) |
| Gemini | One blind code review of the evidence-admitting code |
| GLM | One recompute of the verdict numbers at the result |
| Fixes | A probe-named fix under 10 lines goes to one child: red test, then fix (process note rule 4) |

## 16. Hard constraints

- **Joker reorder kept:** LHF2RR78AOa4 sets `ao`; `test_ao_rule.py` scans `ROUND34_ARMS`; `ao_check` and
  `finalize_panel` pass on every output.
- **Never a reward term.** Nothing trains.
- **No file removal** without the owner's approval of a path list. Close-out storage step: finalize, `retention.md`,
  second copies, `archive/round34/`.
- Process note rules 1-5 (feasibility in section 2 and facts 9; review weight in section 15; stable host id).
- Seeds, copies and deals are never dropped or swapped quietly; every change after the freeze is a dated amendment.
