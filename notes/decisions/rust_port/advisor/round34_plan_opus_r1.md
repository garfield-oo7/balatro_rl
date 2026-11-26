# Round 34 plan council, round 1: Opus seat

Reviewer: Opus 5.5 (claude-opus-5-5, high), 27 Nov 2026. Fresh review of `round34/prereg.md` DRAFT v1 at head
4630146b1 against `round34/plan_brief.md`. I did not write the draft and did not read the Sol seat's note. Read-only;
the scratch scripts and their outputs are in `/tmp/round34_plan_opus/` (`joint.py` with `joint.out`, then the same script with its `cells` line set to the two +1.0 pp cells for
`joint_extra.out`; `ident.py`).

## Checks I ran [run]

1. **Pilot list and parent world.** Ranked 980000-980999 by `sha256("round34-fixed-p1-v1:<deal>")`. The 300-deal list
   hashes to 5135aaba. First deals: 980587, 980334, 980050. On the 900 pilot copy-deals the parents have 31 world wins
   (10 / 7 / 14) and a mean of 15.687 blinds. All of these equal facts 3.
2. **Prices** (by hand from facts 6.1). Fresh at W=12: 9,000 x 103.4 / 12 x 1.10 = 23.7 h. W=10: 28.4 h. W=10 with a
   candidate 10% dearer: 29.86 h. W=11 with the dearer candidate: 27.14 h. W=9: 31.6 h. All equal the draft.
3. **Pass probabilities.** Recomputed in pure Python with 200,000 draws per cell, using the draft's normal model: blinds
   SD 3.1, win SD 0.137, correlation 0.26, cuts at 7.5 and -0.5. I added cells at the low end of the forecast.

   | True effect (blinds, pp) | K-O | K-S | K-S+ | V-B | V-W | K-O then V-B | K-S then V-W | K-S+ then V-B |
   |---|---|---|---|---|---|---|---|---|
   | 0, 0 | 0.189 | 0.145 | 0.096 | 0.019 | 0.025 | 0.004 | 0.004 | 0.002 |
   | +0.10, 0 | 0.306 | 0.146 | 0.123 | 0.152 | 0.025 | **0.046** | 0.004 | 0.019 |
   | +0.10, +0.4 | 0.395 | 0.291 | 0.236 | 0.224 | 0.204 | 0.088 | 0.059 | 0.053 |
   | +0.15, +0.4 | 0.475 | 0.292 | 0.258 | 0.426 | 0.203 | 0.202 | 0.059 | 0.110 |
   | +0.25, 0 | 0.452 | 0.146 | 0.141 | 0.459 | 0.025 | 0.207 | 0.004 | 0.065 |
   | +0.25, +0.8 | 0.704 | 0.482 | 0.459 | 0.868 | 0.617 | **0.611** | **0.297** | 0.398 |
   | +0.25, +1.0 | 0.740 | 0.584 | 0.552 | 0.876 | 0.808 | 0.648 | 0.472 | 0.484 |
   | +0.10, +1.0 | 0.471 | 0.584 | 0.451 | 0.239 | 0.807 | 0.112 | **0.472** | 0.108 |
   | +0.30, +1.0 | 0.800 | 0.583 | 0.566 | 0.961 | 0.806 | 0.769 | 0.470 | 0.544 |

   Every cell the facts give (9.3a) is reproduced to within 0.01. The two +1.0 pp rows are in `joint_extra.out`.
4. **Identity at this head.** I built `rust_shop_panel.identity()` for LHF2RR78AOa4 at HEAD on Linux. Only the
   trained-manifest check and the model bytes were stubbed. I compared it with Round 29's archived
   `shop13c_s1+ov2+shopLHF2RR78AOa4/identity.json`. These fields differ:
   - the engine wheel and its sha256 (Linux wheel against Mac wheel; expected);
   - `model_sha256` (my stub);
   - `obs.v2_digest` (7d6e2895 to c700a58e; the approved transition);
   - `thresholds`, which the archive file carries and `identity()` does not build. The cached line stores them
     separately. At HEAD the arm is not scripted and uses `THRESHOLDS` = buy_bar 0.01, swap_margin 0.3, econ_discount
     0.5, equal to the archived values.

   Every rule block is equal: `ao`, `lh`, `lhf` (including `module_sha256`), `rr`, `rr78`, `recorder`, `flags` and
   `bell_guard`. `native/` at HEAD equals 7db4fe359 (`git diff --quiet`), so the digest rule in
   `tests/closed_round_digest.py` accepts c700a58e. The smoke's identity rule (section 5) can therefore pass at this
   head on configuration. Only play itself is left for the replays to test.
5. **The trace's size.** I read the 30 Round 32 Linux identity lines (`runs/round32_phase1/identity_linux2/off/ckpt`,
   LHF2RR78AOa4 on the shop13c copies). A line averages 143.6 KB, and its `trace` takes 9.0 KB of that. I did not
   measure the trace's time cost; row 1212's 1.087 compares capture on with capture off, not trace on with trace off.
6. **Comparator.** `round31_check.end_to_end_failures` (`:138-156`) compares the stripped games with hand-event steps
   through `compare_games`, plus the LHF fields and the F-activity check for fills. It reads neither `trace` nor
   `reset_hash`.
7. **Ledger.** No plain file under `data/` names a deal in 927000-928499 (`git grep`). The code guards stop at
   `ROUND29_RESERVED` and `ROUND30_RESERVED`. This agrees with facts 5.

## Answers to the brief's questions

### Q1. The two choices: K-O with V-B

I agree with the draft's pair. My reasons:
- **Match the gate to the primary.** A gate on one measure feeding a verdict on the other loses power (check 3).
- **Power where the forecast lies.** Over the forecast box (+0.10 to +0.25 blinds, 0 to +1 point), K-O then V-B
  passes 4.6-65%, and K-S then V-W passes 0.4-47%. Both pass a null 0.4% of the time. K-O then V-B leads in every cell
  except the wins-heavy corner: at +0.10 blinds and +1.0 pp, Sol's pair passes 0.47 against 0.11. I still choose K-O
  with V-B. A full win point with only a tenth of a blind is the least likely corner of the box, because blinds and
  wins move together (per-deal correlation 0.26). The records show the opposite pattern twice: blinds up, wins flat
  (Opus r2 Table 1). A wins primary at 1,500 deals detects only about 1 point. A real gain of +0.15 blinds and +0.4 points would end without a HELPS (killed at the pilot or
  unresolved) about 94% of the time under Sol's pair, against 80% under K-O with V-B.
- **Precedent.** Round 29 made LHF the baseline on +0.153 blinds with wins +0.0003 (`data/round29_lhf_980000/README.md`).

**Is a blinds HELPS an adequate route to swapping the baseline network?** Yes. The swap changes which network sits
in the stack. It changes no claim about the headline. The guard (win point estimate >= 0) is stricter than any useful
non-inferiority margin: the fresh win SE is about 0.35 pp, so a lower-bound rule at -1 pp would admit a point estimate
of -0.3 pp, which this guard refuses. AGENTS.md defines blinds as the progress measure while wins are rare, and at 3.4%
wins are still rare. **What it must disclose** is in finding N2.

### Q2. The win spread stop

**Accept the draft's tie: the spread stop follows the primary.** The agreed text reads "a fresh 80%-power detectable
effect above 1.00 win point (or 0.25 blinds)". The bound that matters is the primary's: 3.46 blinds under V-B. That
equals 0.25 x sqrt(1500) / 2.80, which I rechecked. Under V-B the win measure is a guard on the point estimate, not a
test, so its power does not decide anything. The drafter's finding holds up. In this stack the win spread rises with
the candidate's wins, so under a wins primary the 0.1383 stop would cut real passes. Under V-B the question goes away.
The pilot's win spread and its implied win MDE (minimum detectable effect) should still be reported, as text only
(N5).

### Q3. The 30-hour cap: adopt the 27-hour launch margin and fix the worker count

The draft sizes W from `machine.py`. With Firefox open, `machine.py` printed 9-10 workers (row 1437: 8.5-9.6 GB
available against a 0.75 GB budget per worker). At W=9 the fresh stage prices at 31.6 h, so the draft's own rule waits
in the owner's usual state, though the Mac could run 12 workers. At W=10 it prices at 28.4-29.9 h, which launches with almost no margin. That would put about 30 Mac
hours at risk on a cap that lets nothing resume. The owner allows the Mac with Firefox open, and row 1437 measured
0.34-0.37 GB RSS per worker. Those numbers come from Round 33's arms, not from this stack, so the smoke must measure
RSS for this stack. Replacement text is in **B1**. With it, W=12 with Firefox open prices at 23.7-24.9 h, inside the
margin.

**Why a margin.** The price misses three things:
- the owner's own use of the Mac while Firefox is open, which is unmeasured;
- 12-game ratios for `p` (and for `c` after a Linux pilot);
- per-game time that depends on load (+7% from W=12 to W=15, rows 1429 and 1437).

The 1.10 tail factor comes from a 900-game panel and probably overstates a 9,000-game stage a little. Round 32 shows
the same direction: forecast 5.85 h, actual 5.09 h (rows 1212 and 1227), though that forecast used a 1.265 factor. A
10% margin covers the unmeasured load and costs nothing at W >= 12.

### Q4. The smoke's 12 parent replays

**They are enough, because the verdict does not rest on the archive.**
- The fresh stage plays both arms at this head. Drift the smoke misses can reach only the pilot gate (spent deals,
  go/no-go only) and the stored parent panel rows (descriptive).
- Configuration is unchanged since Round 29 (check 4, run). Round 32 replayed 1,655 of 1,655 LHF2RR78AOa4 games equal
  at cb467126a (facts 2.2, read). Play code has moved since then: Stage C's native step, AO1's scope parameter, and R's
  split into decide plus execute. Facts 2.2 cites T8's legacy replays (one LH2RR78AOa4 game, no LHF game) and I0 (a
  different arm). I did not run T8 at this head. So, as the facts conclude, **no LHF game has been replayed at this
  head**, and the 12 replays are the only direct check. They reach LHF decisions, RR78 swaps, AO firings and two wins
  (facts 10). That is enough here because of the first point: a miss can bias only spent-deal or descriptive
  numbers.

**A mismatch stops the round, as agreed.** The diagnosis should name the first differing stream, key and step (N3).

**Mac manifests.** Row 1210 names the Mac source of the parent `manifest.json`:
`archive/jru/shop19_work/aov/runs/.../shop13c_s*/`. Round 32 copied them from there on 24 Nov, and its `final.zip`
sha256 equalled the pins. The build's sha256 check catches any later loss.

**Sol's both-arms panel** (+2.5 Mac h, only after HELPS): not worth it. Skip it and record the reason (N4).

### Q5. Feasibility

The arithmetic is right (checks 2-3). Two gaps:
- **B2.** Section 12 lets the pilot run on Linux, and the power rule can force that. Section 10's `c` is then a Linux
  rate, about 2.6 times the Mac rate (facts 6.1). The fresh stage would price near 60 h and the round would stop for a
  reason that has nothing to do with the candidate.
- **N1.** Section 2 quotes the route's pass rate only at +0.25 / +0.8 pp. At the low end of the forecast (+0.10, 0) it
  passes 4.6%. The owner should read the whole range.

### Q6. Build list and review plan

The review plan (section 15) matches S5 and puts effort on code quality. That part is right. One build item fails
the "no reachable case needs it" test: **B3**. Build item 2 records the per-step trace and the post-reset hash. No
Round 34 check reads either one (check 6). The post-reset hash also brings Round 32's `round32` block and its
`round32_line_failures` resume check into every Round 34 line (`rust_shop_panel.py:454-479`, `549-576`). Section 11
then tells the run to "reprice the disk caps" from the smoke, with no formula. That is a cap chosen after the freeze.
Everything else in section 13 serves a reachable step.

## Findings

### B1 (blocking): worker count and launch margin (sections 10 and 12)

The draft stalls or launches with no margin in the likely case: Firefox open, so `machine.py` prints 9-10 (Q3).

**Replace** section 10's bullet "Fresh price before launch: ..." and the "For the council (non-blocking)" bullet with:

> - **Workers.** At each launch, W = the count `scripts/machine.py` prints. Linux launches always use that count. On
>   the Mac only: if it prints fewer than 12, the run uses W = 12 when the available memory it reports is at least
>   1.5 GB + 12 x 1.25 x m. Here m is the largest per-worker RSS read during the smoke on the Mac (`ps -o rss` on the worker processes, read once at least 5 minutes in, logged
>   in the smoke's row). The owner allows the Mac with Firefox open (27 Nov). The launch row logs machine.py's line,
>   m and the W used.
> - **Fresh price before launch:** `P = (4,500 x c + 4,500 x p) / W x 1.10`, with `c` and `p` as below. The fresh stage
>   launches only when P <= 27 active Mac hours, a 10% margin under the 30 h cap. If P > 27 h at the W above, the stage
>   waits (intended: no time limit, because only the owner can free the Mac), and each heartbeat tells the owner the W
>   that would fit (for example, close Firefox for W = 15). If P > 30 h even at W = 15, the round stops (agreed). At the archive rate W = 12 prices 23.7 h, or 24.9 h with a candidate 10%
>   dearer.

**And in section 12, Workers:** replace "Workers from `scripts/machine.py` at each launch" with "Workers as in section
10 (machine.py, or 12 under the memory rule)".

### B2 (blocking): the fresh price after a Linux pilot (section 10)

`c` is defined only for a Mac pilot. A Linux pilot can happen. Section 10 admits it "converted as in Round 33 section
7": Linux cap = Mac cap x (Mac games/s / Linux games/s), so Linux may run the pilot whenever the Mac price fits 4 h.
The Mac price is 2.4-3.2 h at W=9-12 (facts 6.2), and the power rule sends the pilot to Linux when the Mac is on
battery with no answer from the owner. After a Linux pilot the price is wrong by about 2.6 times and stops the round
(Q5).

**Insert** after the price bullet in section 10:

> - `c`: the pilot's mean candidate worker-s per game when the pilot ran on the Mac. When it ran on Linux, `c` = (Linux
>   pilot mean) x (sum of worker-s of the 12 candidate smoke games on the Mac) / (sum of worker-s of the same 12
>   copy-deals in the Linux smoke). `p` = 103.4 x (sum of worker-s of the 12 parent replays in the Mac smoke) / (sum of
>   the same 12 games' archived worker-s). The fresh stage's Mac launch therefore needs a Mac smoke (section 5) first,
>   whatever host ran the pilot.

### B3 (blocking): record only what Round 34 reads (sections 11 and 13)

**Replace** section 13 item 2 with:

> 2. `rust_shop_panel.route_records()`: hand-event steps under the Round 34 admission, which is what
>    `round31_check.end_to_end_failures` compares against the Round 29 archive. No per-step trace and no post-reset
>    hash. No Round 34 check reads them, and the post-reset hash would bring Round 32's `round32` block and resume check
>    into every line.

**Replace** in section 11 "Disk rates come from Round 29 lines, which have no per-step trace or post-reset hash. If
the route records them (section 13 item 2), the smoke's bytes per game reprice the disk caps before the pilot." with:

> Disk rates come from Round 29 lines, which record the same streams as the Round 34 route. The caps in section 10 are
> fixed at the freeze.

(If the council would rather keep the trace for later replays, that is acceptable: it adds about 9 KB per game, about
0.08 GB over the fresh stage, inside the 4 GB cap. Keep the deletion of the repricing sentence either way, and still
drop the post-reset hash.)

### N1 (non-blocking): state feasibility over the whole forecast (section 2)

Add after "the whole route passes the latter about 61% and a null about 0.4% (facts 9.3)":

> Across the forecast the route passes about 5% at +0.10 blinds / 0 pp, 20% at +0.15 / +0.4 pp, 21% at +0.25 / 0 pp
> and 61% at +0.25 / +0.8 pp, but only about 11% at +0.10 / +1.0 pp, the wins-heavy corner where a wins primary
> would do better (normal model; plan council Opus r1 check 3). At the low end of the forecast the round most likely
> closes without a verdict.

### N2 (non-blocking): the disclosure for a V-B HELPS (sections 0 and 14)

On the HELPS row of section 14, add:

> Every surface that reports it (the campaign row, the notebook entry, the results page, the README table) says
> "baseline network swapped on blinds: +X blinds [95% CI]; win difference +Y pp [95% CI]". When the win interval
> includes zero, add "wins not shown to rise". It also gives the panel win rate of both arms. The swap is never
> described as a rise in the headline win rate unless the win interval is wholly above zero.

### N3 (non-blocking): the smoke-mismatch report (section 5)

Add: "The stop report names, for each differing replay, the first differing stream, key and step, and says whether
the difference is in play or only in identity." (Check 4 makes a difference only in identity unlikely.)

### N4 (non-blocking): close the panel option (section 8)

Delete the "One-line alternative (Sol r2)" bullet and add: "The parent rows are not replayed: the fresh parent arm is
the same-head baseline, and the panel comparison is descriptive." Also close section 0, 6.2, 6.3(3) and 7 on the
chosen K-O and V-B; keep the win interval and K-S's net-wins count as reported numbers only.

### N5 (non-blocking): pilot readout (section 9)

Add to the pilot readout: the pilot's win spread and the fresh win MDE it implies (text only, never a stop under V-B).

### N6 (non-blocking): heartbeat (section 12)

Each 2-hourly heartbeat adds:
- the `pmset -g batt` line;
- a projected finish in active Mac hours, from the games done.

If the projection passes 29 h and `machine.py` allows a larger W, stop and restart under a new watchdog at that W
(section 10, Resume).

VERDICT: DISAGREE
CHOICES: K-O, V-B
