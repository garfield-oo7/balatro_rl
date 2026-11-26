# Round 34 pre-registration: v4 FROZEN (27 Nov 2026)

Revised by the Round 34 design sub-agent (Opus 5.5, high) from DRAFT v2 after plan council round 2 (v2 from v1 after
round 1). **v4 = DRAFT v3 plus Sol r3's two blocking replacement texts (findings 3 and 4) and its wording note 5,
applied verbatim by the coordinator.** Plan council round 3 split (Sol DISAGREE on those two narrow items, Opus AGREE
on v3); under AGENTS.md "Autonomy" the more conservative text is taken: Sol's replacements are stricter (a resumed
smoke cannot widen the worker count on incomplete memory readings) and clarify that the build is allowed before the
panel. Opus r3's non-blocking notes are settled in the text (Council r3 changes below). Frozen: sha256 and head in the
campaign log freeze row.
- **Agreed text:** `round34/lever_decision.md` (lever council passed at r2; S1-S5 and the first step).
- **Facts:** `round34/facts/prereg_facts.md`, cited as "facts 6.2" and so on.
- **Council r1:** `advisor/round34_plan_sol_r1.md` (Sol 1-6) and `advisor/round34_plan_opus_r1.md` (Opus B1-B3,
  N1-N6). Both seats voted DISAGREE and both chose K-O with V-B.
- **Council r2:** `advisor/round34_plan_sol_r2.md` (Sol 1-10; DISAGREE on 3 and 10) and
  `advisor/round34_plan_opus_r2.md` (AGREE; R2-N1 to R2-N6).

## Council r3 changes

Round 3: `advisor/round34_plan_sol_r3.md` (DISAGREE on findings 3 and 4, with replacement text) and
`advisor/round34_plan_opus_r3.md` (AGREE on v3; R3-N1, R3-N2). Split; the more conservative text taken (AGENTS.md
"Autonomy").

| Finding | What changed |
|---|---|
| Sol r3 3 (blocking) | Section 13 item 1: the panel uses the reviewed build; the fresh HELPS receipt and its logged hash are launch inputs (Round 29 `verdict_sha256` pattern). Supersedes r2's "no code edit after the freeze", which read as a ban on the build |
| Sol r3 4 (blocking) | Section 13 item 3: a resumed smoke uses the largest peak across its pool segments; RSS authorizes a worker override only with full coverage, else `machine.py`'s count |
| Sol r3 1 (non-blocking, clarifying) | Section 10: every completed Mac stage in the smoke + pilot allocation, a Mac pilot included, is charged at face value; every preceding receipt that contributes to the balance, a Linux pilot receipt included, is bound before the later Mac smoke |
| Sol r3 5 (wording) | Section 0: "reaches fresh HELPS" instead of "promotes" |
| Opus R3-N2 (non-blocking, applied as the conservative reading) | Section 10: a Mac smoke after a Linux pilot launches only at W >= 8; below that it waits for an eligible Mac window (only delays a launch; a capped smoke would close the round) |

**Not applied** (r3): Opus R3-N1 (one per-game seconds basis in the price formula): the current mix only overstates the
price, so leaving it is the conservative side; a change needs a dated amendment.

## Council r2 changes

| Finding | What changed |
|---|---|
| Sol 3 (blocking) | Sol's replacement text for the shared smoke + pilot time (14,400 Mac-equivalent s, balances across hosts and OUTs, receipts bound to the next manifest), the Linux fallback (conversion factors, 900 s Mac smoke reserve) and disk (decimal bytes, shared 500,000,000-byte charge across OUTs and hosts); caps table restated in those units (section 10) |
| Sol 10 (blocking) | Sol's text added to section 13 item 3: at most one game per smoke chunk, chunking pinned, one approved OUT and manifest per stage (per host for smokes), resume only on the same OUT, certification of the last successful watchdog segment, receipt bindings |
| Opus R2-N1 + Sol 8 | Peak worker RSS defined once (section 13 item 3): sampled from pool start through worker exit, in `machine.py`'s GB (2^30 bytes); sections 5 and 10 point to it. Section 10 states the per-worker limits at 8.5 GB available: 0.47 GB for W=12, 0.51 GB for W=11 |
| Opus R2-N2 | Panel admitted only against the committed, certified fresh HELPS receipt, sha256 checked at launch (section 13 item 1; r2's "no code edit after the freeze" superseded by Sol r3 3) |
| Sol 4 | The training-manifest sha256 goes in the stage manifest (section 13 item 3) |
| Sol 5 | Section 0's sentence after the table replaced with Sol's wording; route figures labelled as chances of a fresh HELPS (sections 0, 2) |
| Sol 7 | Factual correction, not a change to the 27 h rule: "W=10 never launches" deleted (a faster candidate or parent can fit at W=10); a W=15 price noted as a projection; the +27.8 / +8.8 / +84.7% limits now reproduced by both seats (section 10) |
| Sol 1 | HELPS row: panel win rates and paired intervals once the panel is valid; fresh estimates and panel status while deployment is pending (section 14) |
| Sol 2 | Pilot null and pass rates labelled as planning estimates from different calibrations (section 2) |
| Opus R2-N6 (first half) | Fresh disk cap arithmetic: 3.7 GB, rounded up to 4 GB (section 10) |

**Not applied** (r2):
- Opus R2-N3 (like-for-like Linux rates): superseded by Sol 3's text, which uses candidate rates on both hosts.
- Opus R2-N4 (name the fill comparison keys): a wrong pinned key list would stop the smoke; left to the build and the
  section 15 full review, as Opus suggested.
- Opus R2-N5 (rerun a pending panel into a new output): conflicts with Sol 10's single approved OUT per stage; a
  rerun would need its own dated amendment.
- Opus R2-N6 (second half, facts 6.3 note): outside this file; add the "superseded by prereg section 10" line to the
  facts file at the freeze.
- Sol 9 ("only a later certified HELPS with a valid, published panel opens another plain continuation"): would edit
  a routing row both seats accepted; not added.

## Council r1 changes

| Finding | What changed |
|---|---|
| Both seats, CHOICES | Kill fixed as K-O, verdict as V-B; open-choice framing removed (section 0) |
| Sol 1 (blocking) + Opus N2 | HELPS claim and disclosure rewritten; the swap takes effect only after the panel is valid, recorded and published (sections 0, 8, 14) |
| Sol 1 (blocking) | Kill stated as integer sums: blinds sum >= 90 over 900 copy-deals, net wins >= 0 (section 6.2) |
| Sol 2 + Opus Q2, N5 | Spread stop on blinds only (3.46); the win spread is a reported readout with its implied MDE; "almost none at zero" dropped (sections 6.3, 9) |
| Sol 3 + Opus B1 (blocking) | Mac worker rule merged: Opus's 1.25 headroom on Sol's peak RSS, `machine.py`'s `RESERVE_GB`, 0.37 GB reference for sizing the smoke; 27 h launch margin (section 10) |
| Sol 3 vs Opus B1, difference | Opus allowed W = 12 or nothing; Sol allowed "up to 12". Taken Sol's: the largest W <= 12 that fits memory, so W = 11 stays reachable |
| Sol 3 vs Opus B1, **conflict** | Opus stopped only above 30 h at W=15, which leaves a 27-30 h price waiting forever. Taken Sol's stricter text: close unresolved if the price cannot fit 27 h at W=15. This tightens the lever decision's agreed "above 30 h" stop |
| Sol 3 vs Opus B1, **conflict** | Opus read RSS once "at least 5 minutes in"; the Mac smoke may last only 5-10 min (facts 6.2). Taken Sol's peak RSS |
| Sol 3 + Opus B2 (blocking) | Price formula in hours with 103.449; `c` after a Linux pilot transferred by the 12-game Mac/Linux smoke ratio; a Mac smoke always runs before fresh; Linux pilot cap by the Round 33 conversion; smoke and pilot share one time allocation (section 10) |
| Sol 3 + Opus B3 (blocking) | Disk caps fixed at the freeze; smoke and pilot bytes only check them. **Drafter's fill** (neither seat said what a failed check does): a stage whose projected bytes exceed its cap does not launch and is unresolved |
| Drafter's fill (routing) | New section 14 row: when fresh cannot launch (price or disk), Round 34 closes unresolved and goes to the next lever council, without the kill row's S4 consequence |
| Sol 4 (blocking) | Smoke identity: which archived reference, which identity each live game must equal, fill handling, per-host wheel pin, manifest checks (sections 3, 5) |
| Sol 6 + Opus B3 (blocking) | Record hand-event steps only, no trace and no post-reset hash; list-output certification, resume refusals and a certified panel exporter through `record_results`; generic CLI gates unchanged; minimum test 6 around the export (sections 11-13, 15) |
| Sol 5 + Opus N1 | Route pass rates stated over the whole forecast and labelled as planning figures; general cross-pair claim dropped; Linux figures recomputed (sections 0, 2, 11) |
| Opus N3 | Smoke-mismatch report names the first differing stream, key and step (section 5) |
| Opus N4 + Sol 5 | One-arm panel kept; the both-arms bullet deleted (section 8) |
| Opus N6 (part) | Heartbeat adds the `pmset` line and a projected finish (section 12) |

**Not applied** (for council r2):
- Opus N6, second half: stop and restart at a larger W when the projected finish passes 29 h. Single-seat, and a new
  mid-run decision rule.
- Sol r2's both-arms panel (about 5 Mac h): Sol r1 item 5 and Opus N4 both now keep the one-arm panel.

## 0. Why K-O with V-B

**Pilot kill K-O:** stop unless paired blinds >= +0.10 and net wins >= 0. **Fresh verdict V-B:** HELPS when the paired
95% blinds interval is wholly above zero and the win point estimate is >= 0. Both seats chose this pair in r1.

The forecast is +0.10 to +0.25 blinds and 0 to +1 win point (lever decision; Opus r2 3.1). The fresh stage detects
about 0.22 blinds at 80% power but only about 1.0 win point (0.8-1.26; facts 9). Planning figures for the whole route,
as chances of a fresh HELPS; deployment also needs a valid panel (normal model, independent deals given the fixed
networks, spread and cap stops not modelled; Opus r1 check 3, Sol r1 item 5):

| True effect (blinds, pp) | K-O then V-B | Sol r2's pair: >= 8 net wins, then a wins-primary verdict |
|---|---|---|
| 0, 0 | 0.004 | 0.004 |
| +0.10, 0 | 0.05 | 0.004 |
| +0.15, +0.4 | 0.20 | 0.06 |
| +0.25, 0 | 0.21 | 0.004 |
| +0.25, +0.8 | 0.61 | 0.30 |
| +0.10, +1.0 | 0.11 | 0.47 |

K-O with V-B reaches HELPS more often in the listed blinds-progress scenarios. The wins-primary pair reaches HELPS
more often at +0.10 blinds and +1.0 pp. The records twice show a continuation gaining blinds with wins flat,
and Round 29 made LHF the baseline on +0.153 blinds with wins +0.0003 (Opus r2 Table 1). Round 29 used this decision
rule.

**What a HELPS claims (Sol 1).** "These three fixed copies beat more blinds on the fresh deals. The estimated win-rate
change was [change in percentage points], with a paired 95% interval of [lower, upper]." The report says whether that
interval includes a win-rate loss. A HELPS is a blinds result with a nonnegative observed win-rate difference; it is
never described as a rise in the headline win rate unless the win interval is wholly above zero. The cost of the
choice: at a true +0.25 blinds with zero win effect, the route reaches fresh HELPS about 21% of the time, and a win estimate >= 0
can still come with an interval that includes a meaningful loss. The owner's headline stays the panel win rate.

## 1. Question

Does the network trained one more million steps by Stage C's plain recipe (P slot 1) improve the headline stack
LHF2RR78AOa4 when it replaces the shop13c parents, everything else unchanged? This is the learned shop's first test
inside the headline stack. Nothing trains.

**Terms.**
- **95% interval:** the range that would contain the true difference in 95 of 100 repeats of the experiment; "wholly
  above zero" means a gain is shown. **80% power:** the chance the design shows an effect of that size when it is real.
  **pp:** percentage points of win rate (3.4% to 4.2% is +0.8 pp). **MDE:** minimum detectable effect at 80% power.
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

**Feasibility (process note rule 1).** The pilot passes a null 14-19% of the time and a +0.25 / +0.8 pp effect 67-77%
(facts 9.3; planning estimates from different calibrations, as the real spread of these networks in this stack is
unknown). Across the forecast the chance of a fresh HELPS is about 5% at +0.10 blinds / 0 pp, 20% at +0.15 /
+0.4 pp, 21% at +0.25 / 0 pp and 61% at +0.25 / +0.8 pp, but only about 11% at +0.10 / +1.0 pp; a null reaches it
about 0.4% (section 0 table; planning figures). At the low end of the forecast the round most likely closes without a verdict. Expected Mac
time at zero effect is about 7 h (section 11).

**Claim wording for every result:** "the total effect of swapping these three fixed networks into LHF2RR78AOa4 on these
deals". It is about these copies, not about the recipe: a pass says nothing about another training seed (Opus r2 1).
The candidate also plays hands, so the result cannot be credited to shop learning alone (Sol r2).

## 3. Recipe and arms

- **Baseline:** LHF2RR78AOa4 with the parents (Round 29; LHF, RR78 and AO scopes unchanged).
- **One change:** the network. Candidate arm = LHF2RR78AOa4 with `shop26c2p1_s{1,2,3}+ov2`.
- Greedy, observation v2, the launch host's official jackdaw 0.2.3 wheel as pinned in `shop22_check.PLATFORM_ENGINES`
  (Mac sha256 cded1ff5..., Round 29's; Linux manylinux 07d093d1...).
- **Models**, pinned by `final.zip` and `manifest.json` sha256 (facts 1.3). Copied by explicit copy with sha256 from
  the archive paths. Before spawning workers, verify all six `final.zip` and `manifest.json` pairs and the host wheel.
  If the Mac archive lacks the parent manifests, use the verified Linux copies (facts 1.3) as the source. A missing
  manifest blocks launch (Round 32's first Mac launch failed without them).
- **No new arm.** The arm sets `ao`, so the joker reorder is kept.

## 4. Deals

| Stage | Deals | Games | Control |
|---|---|---|---|
| Smoke | 12 spent copy-deals in 980000-980999 outside the pilot (facts 10): per lineage, the first 2 played-LHF pairs with `exposed` 1 and the first 2 control fills with world blinds >= 9, in hash order ranks 300-999 | 12 parent + 12 candidate per launch host | parent replays against Round 29's raw games |
| Pilot | 980000-980999 ranked by ascending `sha256("round34-fixed-p1-v1:<deal>")`, ranks 0-299 (deal list sha256 5135aaba..., facts 3) | 900 candidate | Round 29's stored `world_*` outcomes (31 parent wins) |
| Fresh | 927000-928499 (1,500 deals) | 4,500 candidate + 4,500 parent | the parents, played now |
| Panel | 100000-100299, only after a certified fresh HELPS | 900 candidate | stored `shop13c_s*+ov2+shopLHF2RR78AOa4` rows (28 wins of 900) |

- Each stage's games come from a committed list file in `round31_list_text` form, pinned by sha256 in code; the route
  admits only listed games (section 13).
- **927000-928499 is unspent and unreserved** (facts 5). The freeze rechecks the ledger and the route reserves the block
  for Round 34's fresh stage. 928500-929999 stays unspent.
- Smoke games are excluded from the pilot and the fresh verdict.

## 5. Smoke (24 games per launch host)

The smoke runs on every launch host. **A Mac smoke always runs before the fresh stage**, whatever host ran the pilot
(section 10).

- **Archived reference.** Select each smoke game's reference through the pinned `pairs.csv` source and the sha256 of
  the corresponding Round 29 checkpoint file: the LHF treatment for played games, the LH control for fills. Check the
  archive's thresholds, copy, deal, identity and outcomes against their pins.
- **Live identity.** Check each live game on its own against its full LHF2RR78AOa4 identity: thresholds, model and
  manifest pins, greedy obs v2, and the launch host's wheel in `PLATFORM_ENGINES`. Apply the `closed_round_digest`
  rule (obs v2 digest c700a58e accepted only while `native/` equals 7db4fe359) from a script. For a fill, compare the
  archived control's common gameplay configuration with the live configuration and require the full live LHF block to
  equal its route pin.
- **Parent replays.** Compare rows and streams through `round31_check.end_to_end_failures` with the fill flag, timing
  keys dropped; require exact hand-event steps and zero LHF activity on fills.
- **Candidate games:** load through this route, write records with the expected identity, and pass validity (no masked
  action, no dead end, no truncation). They are not evidence. If both hosts smoke, the candidate games must also agree
  across hosts on the same stream and outcome checks.
- **Coverage across the 24 games:** at least one LHF decision, one RR78 swap and one AO changing firing. The parent
  replays meet this by construction (facts 10: 23 LHF decisions, 10 RR swaps, 11 AO changing firings, two wins; Sol r1
  4), so a candidate that never meets an F fight does not fail the smoke.
- **Measured on that host:** worker-s per game for both arms, bytes per game, available memory, peak worker RSS
  (m, as defined in section 13 item 3) and swap (sections 10 and 11).
- **Any smoke comparison failure stops the round** (agreed further stop) and blocks pilot and fresh evidence until the
  council resolves the cause. The stop report names, for each differing replay, the first differing stream, key and
  step, and says whether the difference is in play or only in identity.

## 6. Pilot and kill

### 6.1 Computation

On the 300 pilot deals, for copy k and deal d: `b(k,d)` = candidate blinds minus `world_blinds`, `w(k,d)` = candidate
`won` minus `world_won`, both from `data/round29_lhf_980000/pairs.csv`.
- Blinds sum: `S = sum over k, d of b(k,d)` (900 copy-deals; paired blinds `B = S / 900`).
- Net wins: `N = sum over k, d of w(k,d)`.
- Spreads: the sample SD over the 300 deals of `mean_k b(k,d)` and of `mean_k w(k,d)`.

### 6.2 Kill (K-O)

The pilot passes if `S >= 90` (paired blinds >= +0.10) and `N >= 0`. Otherwise Round 34 closes.

### 6.3 Further stops

1. A smoke comparison fails (section 5).
2. Any pilot game missing or invalid: the pilot is unresolved, which stops.
3. **Blinds spread stop:** stop if the blinds spread exceeds 3.46, the spread at which the fresh 80%-power MDE reaches
   0.25 blinds (`(1.96 + 0.842) x 3.46 / sqrt(1500) = 0.250`; lever decision). It fires 1-10% of the time at a true
   spread of 3.0-3.2 and about 22% at 3.3, whatever the effect (facts 9.3b). No win spread stop: under V-B the win
   measure is a guard on the point estimate, not a test, and in this stack the win spread rises with the candidate's
   wins (facts 9.3b).
4. The fresh stage cannot launch within section 10's price or disk rules.

The pilot is spent-deal evidence for a go/no-go only. It never promotes anything.

## 7. Fresh verdict (V-B)

- **Play:** both arms on all 1,500 deals, 9,000 games, on the Mac only (Linux cannot fit; section 11).
- **Per deal:** `Db(d) = mean_k (blinds_cand(k,d) - blinds_par(k,d))`, `Dw(d)` the same for `won`. `D = mean_d`, SE =
  sample SD over the 1,500 deals / sqrt(1500), 95% interval `D +- 1.96 SE` (`round28_check.interval`).
- **HELPS** when the blinds interval is wholly above zero and the win point estimate is >= 0. **HURTS** when the
  blinds interval is wholly below zero. Otherwise **UNRESOLVED**. The win interval is always reported.
- Computed only on a complete, certified stage: 9,000 listed games, each once and valid, within both caps (section 13).
  Otherwise unresolved.

## 8. Panel (after a certified fresh HELPS only)

- The candidate arm on 100000-100299 (900 games, about 2.5 Mac h), recorded as `shop26c2p1_s{k}+ov2+shopLHF2RR78AOa4`
  rows. The parent rows are the stored ones (Round 29, e1bb69cf9). They are not replayed: the fresh parent arm is the
  same-head baseline, and the panel comparison is descriptive.
- Published even if its difference has the opposite sign to the fresh result. The panel point estimate has no decision
  threshold. Report the panel win rates of both arms and the paired differences with their intervals.

## 9. Secondary readouts (descriptive; fresh stage, and the pilot where marked)

- Per lineage: blinds and win differences with intervals (pilot and fresh).
- Pilot: the win spread and the fresh win MDE it implies (`2.80 x spread / sqrt(1500)`), text only, never a stop.
- Wins gained and lost: copy-deals the candidate won and the parent lost, and the reverse (pilot and fresh).
- Mean blinds and win rate per arm; the win difference's interval.
- Where games end: end ante and blind (Small, Big, Boss) per arm; the share lost at each Boss of Antes 4-8.
- Scripted-rule activity per arm: LH changes, LHF decisions, RR78 swaps and rerolls, AO changing firings.
- Cost: worker-s per game per arm; bytes per game.
- The fresh parent arm doubles as a fresh baseline record on 927000-928499 for later rounds.

## 10. Stop rules, caps and launch rules

| Stage | Time cap | Disk cap (fixed at the freeze) |
|---|---|---|
| Smoke + pilot (one allocation) | 14,400 Mac-equivalent s, 4 active Mac h (Linux: converted, below) | 500,000,000 bytes |
| Fresh | 30 active Mac h | 4,000,000,000 bytes (1.25 x 0.33 MB x 9,000 = 3.7 GB, rounded up to 4 GB) |
| Panel | 4 active Mac h | 500,000,000 bytes |

Disk caps are decimal bytes. Memory figures (available memory, `RESERVE_GB`, m) are in `machine.py`'s GB of 2^30
bytes.

- **Active Mac hours** and enforcement through the final write: `round33_watchdog.py` unchanged (facts 7). A capped
  output never resumes and is unresolved.
- **Workers.** Before each launch print `scripts/machine.py` and use its count. Linux always uses it. On the Mac only,
  when it prints fewer than 12 (Firefox open; leave Firefox open), use the largest W <= 12 with available memory >=
  `RESERVE_GB` (1.5) + W x 1.25 x m GB, if that beats `machine.py`'s count, where m is the peak per-worker RSS
  measured in the Mac smoke (section 13 item 3); for sizing the smoke itself, m = 0.37 GB (Round 33's upper
  reference, Stage C arms). With Firefox open at 8.5 GB available, W=12 needs m <= 0.47 GB and W=11 needs
  m <= 0.51 GB; above that the rule gives W <= 10, which launches only if the price fits the margin below (at 9.6 GB,
  W=12 needs m <= 0.54 GB). The launch row logs `machine.py`'s line, available memory,
  m, swap and the W used. A split run gives each process games in proportion to its workers (AGENTS.md).
- **Fresh price** in active Mac hours: `P = 1.10 x 4,500 x (c + p) / (3,600 x W)`.
  - `p` = 103.449 x (sum of the Mac smoke's 12 parent-replay worker-s) / (sum of the same 12 games' archived worker-s).
  - `c` = the pilot's mean candidate worker-s per game when the pilot ran on the Mac. After a Linux pilot, `c` =
    (Linux pilot mean) x (sum of the 12 candidate worker-s in the Mac smoke) / (sum of the same 12 copy-deals' worker-s
    in the Linux smoke). Log the transfer and its inputs.
- **Launch margin.** Keep the 30 h watchdog cap. Fresh launches only when P <= 27 h at the W above. If not, the stage
  waits for an eligible Mac window, and each heartbeat names the W that would fit (for example, Firefox closed for
  W = 15). If P > 27 h even at W = 15, the round closes unresolved without launching.
  - At the archive rate (c = p): 23.71 h at W=12, 25.86 h at W=11, 28.45 h at W=10. At equal archive rates W=10
    misses the margin; a sufficiently faster candidate or parent can fit at W=10.
  - The candidate may cost up to +27.8% more per game than the parent at W=12, +8.8% at W=11, +84.7% at W=15 (from
    the formula at p = 103.449; reproduced by both r2 seats). A W=15 price is a projection from rates measured at
    other loads (per-game time rises about 7% at W=15).
- **Linux host.** Linux takes the smoke and pilot only when the power rule keeps the Mac out.
- **Shared smoke and pilot time.** Start with 14,400 Mac-equivalent seconds. Deduct the audited watchdog seconds of
  each completed Mac stage in this allocation (smoke or pilot) at face value. For a Linux launch, divide its watchdog seconds by the conversion factor
  pinned at that launch. Use the remaining balance to set the next watchdog cap. Bind every preceding smoke and pilot
  receipt that contributes to the balance (a Linux pilot receipt included, before a later Mac smoke), the conversion
  inputs, and the balances to the next launch manifest. For certification, reconcile the audited exits with
  those same factors and the shared cap.
- **Linux fallback.** For the Linux smoke, set the conversion factor to `(12 / 103.449) / (W_Linux / 258.6)` using the
  measured reference rates. For the Linux pilot, use `R_Mac / R_Linux`, where `R_Linux` is the pilot's launch W
  divided by the Linux smoke's mean candidate worker-seconds. Use the corresponding Mac smoke candidate rate and smoke
  W when a Mac smoke has passed. Otherwise use `R_Mac = 12 / 103.449`. When a Mac smoke has yet to pass, reserve 900
  Mac seconds for it before setting either Linux cap. Floor the converted Linux cap to whole seconds. The later Mac
  smoke uses the lesser of 900 seconds and the audited balance, and launches only at W >= 8; below that it waits for an
  eligible Mac window. A same-host smoke must pass before its pilot launches.
  Before fresh, require the Mac smoke and its cross-host candidate comparison when the pilot ran on Linux. The stage
  is unresolved if its required smoke is capped or the balance is exhausted.
- **Disk.** Freeze the caps in decimal bytes. Before launch, project checkpoint plus merged result bytes using the
  available measurements. Use the archive for the first smoke, the same-host smoke for the pilot, and the pilot
  candidate bytes and Mac smoke parent bytes for fresh. Use the pilot candidate bytes for the panel. For the shared
  500,000,000-byte allocation, subtract the previous smoke and pilot outputs' audited peak bytes from the next
  watchdog's disk cap, including outputs on the other host. Compression leaves that charge in place. A stage whose
  projected bytes exceed its available cap is unresolved and does not launch. These fixed caps supersede facts 6.3's
  last bullet (the smoke repricing the caps).
- **Resume.** Each stage resumes per game (`run_job`'s checkpoint), after the resume checks in section 13. To stop a
  run, terminate its watchdog; restart it under a new watchdog on the same output, which charges the gap as the
  watchdog's rules say (Round 33 amendment A1).
- **A stage stops** at its cap, on any identity or validity failure, or on a missing game; its result is unresolved.
- No amendment for a case the frozen allocation cannot reach (process note rule 3).

## 11. Expected cost and disk (measured rates, facts 6)

| Stage | Mac active h (W=12) | Raw disk | After `finalize_panel.py` |
|---|---|---|---|
| Smoke | about 0.1 per host | under 0.01 GB | |
| Pilot | 2.4-2.6 | about 0.3 GB | about 0.02 GB |
| Fresh | 23.7-24.9 | about 2.7-3.0 GB | about 0.18 GB |
| Panel | 2.48 (108.365 worker-s per game, Sol r1 5) | about 0.3 GB | about 0.02 GB |

- Expected spend at zero effect: about 2.6 + 0.17 x 25, so about 7 Mac h. At +0.15 blinds / +0.4 pp: about 2.6 +
  0.47 x 25 + 0.2 x 2.5, so about 15 h. At +0.25 / +0.8 pp: about 2.6 + 0.7 x 25 + 0.6 x 2.5, so about 22 h.
- Disk rates come from Round 29 lines, which record the same streams as the Round 34 route (section 13).
- Linux at 258.6 worker-s per game and W=8 with the 1.10 factor: about 8.9 h for the 900-game pilot and 88.9 h for the
  fresh stage (Sol r1 5); facts 6.2's 10.5 h and 94 h are conservative figures. The fresh stage cannot run on Linux.
- Models: 6 x 7.4 MB. Job copies in `jobs/round34/{build,run}` (APFS clones on the Mac).

## 12. Order, host and monitoring

1. Build on Linux, tests first. Linux setup: `~/.cache/jdvenvs/py-rust023/` (facts 1.4).
2. Code review per section 15. Minimum tests 1, 3, 5 (facts 8).
3. Smoke on the launch host. Pilot. Pilot readout and stops. If the pilot ran on Linux, the Mac smoke before step 4.
4. Fresh stage (Mac only). Verdict. Fresh Sol result review (protocol step 6) and one GLM recompute of the verdict
   numbers (S5).
5. After a certified HELPS: panel; minimum test 6 before and after the panel export. Recording, notebook, results page,
   README (AGENTS.md "After every training run").

- **Host.** The Mac when idle and on AC (AGENTS.md); the owner approved launching there without asking again once
  preparation and tests are done (campaign row 1461). Power rule before each launch (`pmset` line in the launch row).
  Host pinned by stable id (facts 1.4); the host name is recorded, never compared.
- **Workers and price** as in section 10.
- **Monitoring.** Mac runs under `nohup caffeinate` with an exit file and a Monitor until-loop over `ssh` on it (Round
  33 pattern), under the watchdog. A 2-hourly heartbeat (`schedule_task`, bound to the run thread) reports progress,
  the `pmset -g batt` line, worker-s per game against the price, a projected finish in active Mac hours from the games
  done, and disk against the cap. Every result row goes to the campaign log in UTC; the owner reads SGT.

## 13. Build list (small; facts 1.2 and 7)

1. `rust_scripted_shop.py`: `ROUND34_ARMS = ("LHF2RR78AOa4",)`, the stage routes and list pins, the admission (Round 32
   pattern: listed (agent, deal) games only, everything else refused while set, refuses beside another round's
   admission), one `or` in `check_deal` before the Round 29 check, `check_round34_deal`, the 927000-928499 reservation,
   and the panel admission check. The panel uses the reviewed build and committed panel list. At launch, verify the
   committed, certified fresh HELPS receipt against its logged SHA-256 and the pinned fresh evidence. Supply the
   receipt and its logged hash as launch inputs, following the Round 29 `verdict_sha256` pattern.
2. `rust_shop_panel.route_records()`: hand-event steps under the Round 34 admission, which is what
   `round31_check.end_to_end_failures` compares against the Round 29 archive. No per-step trace and no post-reset hash:
   no Round 34 check reads them, and enabling `reset_hash` in `run_job` also enables Round 32's checkpoint handling.
   The existing game streams serve the smoke, validity, verdict and exports.
3. `round34_run.py`: writes each stage with the Round 33 list-output manifest and results format (stage, list hashes,
   six model pins, the training-manifest sha256s, code pins, git trees, host id, W, caps), with exact agreement between the committed list,
   checkpoint keys and result keys. Runs through `run_job` under `round33_watchdog.py` and its audit; imports
   `round33_run` helpers. Before resuming, refuses torn, duplicate, extra or mismatched checkpoint lines. Before
   accepting a result, requires the watchdog's successful exit within both caps and binds the approved manifest,
   checkpoint set and results bytes. Fresh launch requires a certified pilot pass and the required smokes; panel
   launch requires a certified fresh HELPS on the pinned list.
   Use at most one game per chunk for the 24-game smoke. Pin the chunking in the manifest, and require enough chunks
   for the logged W on every stage. Record one approved OUT and manifest SHA-256 per stage, keyed by host for the two
   possible smokes. Resume only the same OUT, manifest, host, and caps. Certify only the producing watchdog segment
   whose successful exit is the ledger's last row. Require the audited checkpoint line count to equal the complete
   certified game count. Bind the applicable smoke and pilot receipts before fresh, and bind the certified fresh HELPS
   receipt before panel. Use those same bindings at export.
   **Peak worker RSS (m)** for sections 5 and 10: sampled from the moment the smoke's pool starts through each
   worker's exit, the larger of (a) the maximum of `ps -o rss=` (KB on both hosts) over the worker PIDs every 10 s and
   (b) `resource.getrusage(RUSAGE_CHILDREN).ru_maxrss` after the pool joins (bytes on macOS, KB on Linux), converted to
   `machine.py`'s GB (2^30 bytes). The smoke's row records m, both readings, and swap in use.
   For a resumed smoke, use the largest peak across its pool segments. A smoke can pass its game checks with
   incomplete RSS coverage, but its RSS can authorize a worker override only if the recorded readings cover every
   pool segment through worker exit. If coverage is incomplete, use the `machine.py` recommendation and apply the
   existing price rule at that worker count. Use the unrounded values in the worker formula in section 10.
4. `round34_check.py`: list builder (smoke, pilot, fresh, panel), smoke comparator with the digest rule and fill
   handling (section 5), validity, the pilot gate, the fresh verdict, a pairs export to `data/round34_p_lhf/`, and the
   certified panel exporter: it validates the exact 3 x 300 panel keys, then calls the existing `record_results`. The
   generic CLI gates (`rust_shop_panel.py`, including `--record-from`) stay unchanged. The same evidence checks run
   before every export.
5. Finalize completed list outputs with their committed lists (`finalize_panel.py`) once retention approval covers
   removal of the verified uncompressed originals.
6. Tests: admission and refusals, list pins, resume refusals (torn, duplicate, extra, mismatched lines), certification,
   the exporter's key check, the comparator on archived games, gate and verdict arithmetic on fixtures.

Nothing in `native/` or the observation code: no clean-clone regression.

## 14. Routing

| Outcome | What happens |
|---|---|
| Smoke comparison fails | Stop. Diagnose (section 5 report); Round 34 is unresolved until a dated amendment restores identity or the council reroutes. |
| Pilot kill fires, or the blinds spread stop | Round 34 closes. The baseline network stays shop13c. Per S4, plain continuation then earns no training round; the next lever council starts with B (`shop_score`) second in both orders, priced first. The owner is told plainly why. |
| Fresh cannot launch (price over 27 h at W=15, or disk projection over its cap) | Round 34 closes unresolved. The baseline stays shop13c. Next lever council, with the cost finding. |
| Pilot passes, fresh UNRESOLVED | The baseline stays shop13c. Record and publish; next lever council. |
| Fresh HURTS | The baseline stays shop13c. Record and publish. |
| Fresh HELPS | A certified HELPS selects the candidate for deployment and opens the candidate-only panel (section 8). The baseline network becomes `shop26c2p1_s{1,2,3}+ov2` in LHF2RR78AOa4, and the next +1M continuation route (S4) opens, only after the panel is valid, recorded and published. If the panel is incomplete or invalid, report fresh HELPS and a pending deployment. Every surface that reports it (campaign row, notebook entry, results page, README table) says "candidate selected on blinds, deployment pending: +X blinds [95% CI]; win difference +Y pp [95% CI]" until the panel is valid, recorded and published, and "baseline network swapped on blinds" with the same numbers after; it adds "wins not shown to rise" when the win interval includes zero, says whether it includes a loss, and once the panel is valid gives the panel win rates of both arms and their paired intervals; while deployment is pending it gives the fresh estimates and the panel's status. |
| Any stage incomplete or invalid | That stage is unresolved, which stops; diagnosis to the council. |

The Blue Deck bar (50% win rate, twice) is not reachable from this round.

## 15. Review plan (S5)

| Tier | What |
|---|---|
| Full review, a fresh Sol, at most 3 rounds | Route admission and refusals; model, list and host pins; the archived-control identity (smoke comparator, fill handling, digest rule); validity and completeness; resume and completion checks; certification; the panel receipt and exporter; the gate and interval arithmetic |
| One Sol round | Logging, formatting, input validation of files the code writes |
| Smoke | One scheduled real-job smoke per launch host (section 5) |
| Gemini | One blind code review of the evidence-admitting code, including resume, certification and the exporter |
| GLM | One recompute of the verdict numbers at the result |
| Fixes | A probe-named fix under 10 lines goes to one child: red test, then fix (process note rule 4) |

No new timing spike.

## 16. Hard constraints

- **Joker reorder kept:** LHF2RR78AOa4 sets `ao`; `test_ao_rule.py` scans `ROUND34_ARMS`; `ao_check` and
  `finalize_panel` pass on every output.
- **Never a reward term.** Nothing trains.
- **No file removal** without the owner's approval of a path list. Close-out storage step: finalize, `retention.md`,
  second copies, `archive/round34/`.
- Process note rules 1-5 (feasibility in sections 0 and 2 and facts 9; review weight in section 15; stable host id).
- Seeds, copies and deals are never dropped or swapped quietly; every change after the freeze is a dated amendment.
