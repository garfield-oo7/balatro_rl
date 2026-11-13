# Balatro RL: research pack

Everything gathered on 2026-10-15 about building a reinforcement-learning agent for Balatro,
plus a from-zero RL primer. Start with this file, then read in order.

| File | What it is | Read when |
|---|---|---|
| [01_rl_primer.md](01_rl_primer.md) · [PDF](01_rl_primer.pdf) · [interactive site](site/rl_primer.html) | RL from zero, every concept mapped onto Balatro, with diagrams and two interactive explorers | First |
| [02_research_survey.md](02_research_survey.md) | Papers, theses, benchmarks and serious write-ups: what they tried, how they trained, what they got, what went wrong | Second |
| [03_github_projects.md](03_github_projects.md) | ~45 repos compared; which to reuse, which to learn from, which to ignore | When choosing tools |
| [04_game_interface_and_platforms.md](04_game_interface_and_platforms.md) | How to connect code to the game; what your Mac / Windows / iOS devices can and cannot do | Before setup |
| [05_recommended_roadmap.md](05_recommended_roadmap.md) | End goal, phased plan with exit criteria, timeline, how to contribute | Before starting |

| [site/project_overview.html](site/project_overview.html) | Visual project map: system diagram, phase ladder with status, decisions, folder map, next steps | To see where things stand |
| [site/training_loop.html](site/training_loop.html) | How a training run works: the command, the rollout/update loop, what the network sees, one episode with its rewards, seeds, the log, the outputs | When you want to see what a run is doing |
| [site/results_dashboard.html](site/results_dashboard.html) | Results page: learning curves, diagnostics, 300-seed evaluation; regenerate with `scripts/build_results_page.py` | After each run |
| [site/step1_simulator.html](site/step1_simulator.html) | The jackdaw simulator explained visually (observations, 21 actions, masks, reward, validation) and the Level-1 experiment step by step | Before writing Phase 1 code |

Published copies: the tailnet pages below are the published copies from 24 Oct 2026 (owner's call). The claude.ai copies here were last updated on 20 Oct 2026 and are kept as an archive:
- RL primer: https://claude.ai/artifact/AeNegG3AcgUxvGq4E2E5iA
- Project map: https://claude.ai/artifact/Srch9S8XhU41Qm9qrNv2CE
- First step (simulator): https://claude.ai/artifact/5aUU7ijLe33RNwtnhG39AH
- Lab notebook (follow-along log of every change): https://claude.ai/artifact/GoioZ8Lq6mJttRP5FcbHVx
- Results page (training curves, diagnostics, evaluation on the 300-seed panel): https://claude.ai/artifact/BRBSgGnNmdxBeMDYm3ystj
- The training loop (how a run works, visually): https://claude.ai/artifact/VGnRMZzW6zseoua4rcxjed

Live copies on the tailnet, the published copies (the Linux box serves `site/` as it is on disk, so these show the
latest rebuild without a republish; reachable from any device signed into the Tailscale account):
- Index of all pages: http://lostcase.taile462c1.ts.net:8080/
- Results page: http://lostcase.taile462c1.ts.net:8080/results_dashboard.html
- Lab notebook: http://lostcase.taile462c1.ts.net:8080/lab_notebook.html
- How it is served: a user-level systemd service `balatro-site` runs `python -m http.server 8090`
  bound to localhost on `site/`, and `tailscale serve --bg --http=8080 http://127.0.0.1:8090`
  exposes it to the tailnet only. Both survive reboots (linger is on). Tailscale 1.104's own
  directory handler returned 404 for every file, hence the proxy. To stop:
  `tailscale serve --http=8080 off` and `systemctl --user disable --now balatro-site`.

## Results so far (Red Deck, White Stake, 300 held-out seeds)

Measured on jackdaw e66de78 except run07 and later, which trained and were measured on ca0c061. Every earlier agent was replayed on ca0c061, the version used from 16 Oct 2026 on: every mean moved by −0.18 to +0.15 blinds and no conclusion changed (notebook entry 21, `data/jackdaw_ca0c061/`, the results page's first card). From 31 Oct 2026 the project uses jackdaw 42404f6. Every agent's main rows (own shop, and shop C for run07, run08, gapw01, slot01 and ft01) were replayed on it: from run07 on, every game gave the same blinds except one extra win for gapw01_s2 + C (Amber Acorn, an Ante 8 boss); run01–run06 greedy means moved by at most 0.04 blinds (run02's sampled row +0.20 ± 0.23, one shared random stream); no conclusion changed (notebook entry 37, `data/jackdaw_42404f6/`). The rows above keep their ca0c061 numbers.

**Observation versions (13 Nov 2026).** Every result recorded before shop09 is **obs v1**, the observation as it was
before the shop09 fix. On the shop04c line (shop04c and the passes built on it, shop05 to shop08) obs v1 carried the hidden-information channels L1-L7 and the suspected
S9 that the shop09 audit and build found (`notes/decisions/shop09_plan.md` section 1, entry 49). The audit covered
this model line on jackdaw 0.2.3 only, so which channels older rows (42404f6 and earlier) carried is not established.
shop09 added **obs v2**, which depends only on what a player can see, on both routes. Rows whose agent name carries
`+ov2` are obs v2 evaluations; every other row is obs v1. v2 does not make old models or rows honest after the fact:
the shop04c copies and every model before them trained on v1, and the LH rows (`+shopLH`, shop07) are not
honesty-certified (campaign log, 13 Nov 12:20Z).

**Corrections (13 Nov 2026).** The shop08 row says "legacy observation". That was wrong: the shop04c line uses the
honest observation (no face-down cards in the previews, random effects as bounds), which still leaked through the
channels above. The shop07 row calls LH an "honest view". LH did not see face-down hand cards, but it read the exact
draw pile, the real joker order under Amber Acorn, Stone bases and seeds built from the deal number.

| Agent | Blinds beaten / run | Mean ante | Max | Notes |
|---|---|---|---|---|
| **slot01**, clones s1, s2, s3 (teacher01's amended cloning recipe with a per-slot scoring head: every play and discard slot scored from its own cards, off at hand size above 8; same 29,198 decisions; no PPO; **jackdaw ca0c061**) | with shop C **10.53 / 10.38 / 10.81**; readout 6 (both recorded batches, one copy) 9.76; own shop 2.72–2.82 | 3.98–4.11 (with C) | 24 blinds | pre-registered: **WORSE** than run07 + C on every seed: −0.68 / −1.36 / −0.56 (every interval below zero); copies-mean −0.87 ± 0.38; the head alone (minus the same recipe without it, teacher01bca_s1–3, measured after the result): +0.79 / +0.32 / +0.58, copies-mean **+0.56 ± 0.32**; the pre-registered comparison against the frozen 20-epoch clones +0.61 ± 0.42 mixes in amendment 1's training changes; failure analysis (s1): 53% of deaths with discards in hand, the lookahead clears 71% of those blinds; −2.51 ± 0.48 to the lookahead + C; held-out hand agreement 0.48–0.54; does not learn the teacher's joker-specific plays the menu leaves unscored (1–3% agreement); more data (readout 6) did not help; seed-1 gate between thresholds, continued by the advisor under the owner's standing instruction; entry 34 |
| **gapw01**, clones s1, s2, s3 (slot01's recipe plus one loss term: lambda 45 x the teacher's value gap x -log P(teacher's play-or-discard choice), lambda chosen on the unused second recorded batch; no PPO; **jackdaw ca0c061**) | with shop C **10.97 / 10.75 / 10.49**; own shop 2.90 (s1) | 4.03–4.18 (with C) | 24 blinds | pre-registered: **no measured difference** from slot01 + C: +0.44 / +0.37 / −0.32, copies-mean **+0.16 ± 0.29**; minus run07 + C −0.24 / −0.99 / −0.89, copies-mean −0.70 ± 0.34; −2.35 ± 0.44 to the lookahead + C; the mechanism moved: share of the value gap lost on the play-or-discard choice 0.31 → 0.24 / 0.27 / 0.26 on the second recorded batch (never trained on), seed-1 deaths holding unused discards 53% → 35%; entry 35 |
| **ft01**, seeds 1–3 (PPO fine-tune of the gapw01 clones with shop C making every shop decision, run10's env, 1M agent decisions, **jackdaw ca0c061**) | with shop C **11.06 / 11.24 / 11.29** (@500k 11.25 / 11.22 / 11.45); own shop 3.24 / 3.23 / 3.12 | 4.21–4.30 (with C) | 24 blinds; wins 4 / 2 / 4 of 300 | pre-registered: **IMPROVES** over the clone + C: +0.09 / +0.49 / +0.80, copies-mean **+0.46 ± 0.36** (marginal; under run08's per-seed rule, no measured difference); minus run07 + C −0.15 / −0.50 / −0.08, copies-mean −0.24 ± 0.32 (no seed past the bar); the gain came by 500k and was flat to 1M (−0.11 ± 0.26); exact agreement with the teacher 0.50 → 0.35 on the second recorded batch; −1.89 ± 0.46 to the lookahead + C; win rate about 1%, as every hand-play route with shop C; entry 36 |
| **C3 v1** teacher shop, ft01_s1 @1M hand play (shop C plus Arcana packs: Tarots valued by C's before/after deck test; shop01 stage 1; **jackdaw 42404f6**) | with C3 **11.24** vs with C 11.06 | 4.28 (with C3) | 24 blinds; wins on the same four seeds as C | pre-registered: **no measured difference** from C, +0.18 ± 0.27 (better 53, worse 32, same 215); Arcana packs 0.79 per game, paid for by fewer rerolls, not fewer jokers; enhanced cards at game end 0.73; stage 0 pre-check passed on enhancing Tarots, Standard packs were noise; teacher for shop01 stays C; entry 38 |
| **shop01** own shop: ft01_sK @1M hand play plus a shop head cloned from shop C (3 DAgger rounds, 6,000 label games; **jackdaw 42404f6**) | own shop **9.83 / 9.83 / 10.31** vs with C 11.06 / 11.24 / 11.29 | 3.81 / 3.80 / 3.94 | 24 blinds: **first own-shop win in the corrected simulator** (shop01_s2, seed 100281) | pre-registered: **no measured reading**, own minus C -1.21 ± 0.33 (bar -1.0 inside the interval); agreement with C 92%, hard decisions 79%, selling 0%; buys stall from Ante 3 when slots fill (Ante-4 deaths 124 vs 69); with C in the shop each copy plays ft01 + C exactly (900 of 900); entry 39 |
| **shop01b** own shop: shop01's recipe with the shop head also reading the offered items (same 6,000 label games; **jackdaw 42404f6**) | own shop **10.27 / 10.44 / 10.61** vs with C 11.06 / 11.24 / 11.29 | 3.96 / 4.00 / 4.08 | 24 blinds (shop01b_s2, seed 100281, as shop01_s2) | pre-registered: **no measured reading**, own minus C -0.76 ± 0.29 (CI -1.05 to -0.47; every seed above -1.0); vs shop01 +0.44 / +0.61 / +0.30 (every interval above zero); full-slot sell AUC 0.96 (shop01 0.75), sells 0.39-0.61 per game (C 0.74-0.83, shop01 0.00); Ante-4 deaths 98/97/108 vs C 69/74/72; lost every C-won seed; hand play identical to ft01 + C (900 of 900); entry 40 |
| **shop01c** own shop: shop01b's heads with a greedy sell rule, no training (shop01c: sell when the sell actions together beat every other; shop01c3: sell scores + ln 3; **jackdaw 42404f6**) | shop01c **10.36 / 10.55 / 10.81**; shop01c3 **10.50 / 10.71 / 10.92** vs with C 11.06 / 11.24 / 11.29 | shop01c 3.99 / 4.03 / 4.14; shop01c3 4.03 / 4.08 / 4.16 | 24 blinds (s2, seed 100281, as shop01b_s2) | pre-registered: **helps**, shop01c minus shop01b +0.13 ± 0.06 (CI +0.07 to +0.20); shop01c3 +0.27 ± 0.09; vs C -0.63 / -0.49 (inside the -1.0 margin, CI excludes 0); sells 0.56-0.75 / 0.74-0.96 per game (C 0.74-0.82); about 0.75 blinds per extra sell (pooled, readouts 4b, not pre-registered); learning curve flat; shop02 smoke 75 steps/s; entry 41 |
| **shop02** own shop: PPO on shop01b's shop head for 1M steps, hand play frozen (lr 1e-4; **jackdaw 42404f6**) | **13.07 / 13.06 / 13.60** vs with C 11.06 / 11.24 / 11.29 | 4.85 / 4.86 / 5.04 | 24 blinds (s1 100060, 100236; s2 100236; s3 100078, 100261) | pre-registered: **helps**, shop02 minus shop01b +2.81 ± 0.39 (CI +2.41 to +3.20; predicted +0.0 to +0.6, missed); vs C +2.05 ± 0.44; result review: real play, no loophole; mechanism: interest economy ($2.4/round vs $0.5) and midgame joker buys; limit: late hoarding, 5 wins in 900 games vs C's 10 (4 distinct seeds each); no 2M extension (rule); entry 42 |
| **shop04** own shop: shop03_sK continued 1M steps; **shop04c** = the same recipe (control), **shop04s** = + a training-only Spectral nudge (p 0.25) and two pack rules (Soul always, Black Hole from a Celestial pack) (**jackdaw 0.2.3 Rust**, native route; evaluated on the official release) | **shop04c 13.92 / 14.17 / 14.37; shop04s (rules on) 14.66 / 14.05 / 14.06** vs shop03 13.55 / 13.60 / 14.22 | 5.12 / 5.22 / 5.27; 5.37 / 5.16 / 5.19 | 24 blinds (shop04c s1 100056, 100154, 100236, 100279; s2 100231, 100236, 100279; s3 100138; shop04s s1 100056, 100060, 100236; s2 100124, 100279; s3 100236, 100261, 100279) | pre-registered primary shop04s minus shop04c **no measured reading** +0.10 &plusmn; 0.28 (CI -0.17 to +0.38; predicted -0.2 to +0.4); secondary shop04c minus shop03 **helps** +0.37 &plusmn; 0.32 (CI +0.05 to +0.68; these copies on this panel, no win-rate claim: 8 wins in 900 for each recipe); pack rules fired 0 times in test games (rules on = rules off on all 1,800 games); Spectral packs the agent bought itself in 300 test games 1 / 6 / 0 (shop03 1 / 1 / 0): the Spectral idea did not take; win panel (3,000 deals per copy, Wilson 95%) shop04c 0.97 / 1.20 / 0.87%, shop04s 1.20 / 0.67 / 1.53%, shop03 0.53 / 0.60 / 1.10%; shop04c_s2 crashed once (jackdaw mask offers a tarot target the engine refuses under The Cerulean Bell; state captured and replayed) and resumed from 2,552,432; Sol results review r2 AGREE; entry 44 |
| **shop05 step 1** (no training): the shop04c copies with a test-time shop rule. **AM** blocks leaving the shop in Antes 4-7 while the agent keeps at least $25 after a reroll (at most 5 actions a visit); **AR** swaps "leave" for a reroll under the same test (descriptive) (**jackdaw 0.2.3 Rust**, official release, with the Cerulean Bell crash guard) | **A 13.92 / 14.17 / 14.37; AM 13.89 / 14.23 / 14.44; AR 14.41 / 14.18 / 14.47** | n/a (no training) | 24 blinds (A 8 wins, AM 4: s1 100236; s2 100060, 100231; s3 100069; AR 9) | pre-registered primary AM minus A **no measured reading** +0.03 &plusmn; 0.17 (CI -0.14 to +0.20), so no training step; AM made the agent spend (Ante 5 shop money $63 to $39, Ante 4 joker buys doubled), with no measured change in blinds for these copies on this panel; 20.4% of forced actions were joker sales (review flag fired; every sale examined by script: 86.5% followed by a new joker, no same-visit sell/buy trade made money, 18% sold a joker gained earlier in the same visit: 579 losses, 12 break-even); Sol results r2 AGREE; AR minus A +0.20 &plusmn; 0.17 (CI +0.03 to +0.37) is a secondary readout on the same deals and decides nothing; guarded arm A identical to the recorded shop04c games on all 900; entry 45 |
| **shop06** (no training): the shop04c copies with a test-time ban on buying or picking **Popcorn and Ice Cream in Antes 4-7** (Gros Michel and selling still allowed), plus a passive per-blind recorder (G1) (**jackdaw 0.2.3 Rust**, official release) | **A 13.92 / 14.17 / 14.37; AF 13.64 / 13.85 / 14.10** | n/a (no training) | 24 blinds (wins unchanged: 4 / 3 / 1) | pre-registered primary AF minus A **HURTS** -0.29 &plusmn; 0.10 (CI -0.40 to -0.19), every copy negative; the ban changed 74 / 74 / 84 of 300 games (frozen minimum 30); in 60 / 63 / 72 of those games the first changed decision came right after the agent sold a joker from a full board, consistent with interrupting sell-then-buy swaps (copy 1 next-blind boards 4.24 vs 5.06 jokers): it rejects the restriction, it does not show the two jokers are good buys. G1 (copy 1): every loss on the last hand, Ante 4-7 losing blinds at a median 0.70-0.86 of target with full boards and 0.9-2.4 discards unused; recorder replay identical on all 300; Sol results r1 AGREE; entry 46 |
| **shop07** (no training): the shop04c copies with a test-time **joker-order rule** at shop exit, Antes 3-8 (arm AO: the order with the highest exact Mult score S for a plain hand; no-op with Baseball Card, Ceremonial Dagger, pinned, <2 or >6 jokers), against a recorded arm-A replay G0 (**jackdaw 0.2.3 Rust**, official release) | **A 13.92 / 14.17 / 14.37; AO 14.26 / 14.45 / 14.69** | n/a (no training) | 24 blinds (wins 10 vs 8: AO 5 / 3 / 2, A 4 / 3 / 1) | pre-registered primary AO minus A **HELPS** +0.31 &plusmn; 0.11 (CI +0.21 to +0.42), every copy positive (+0.34 / +0.28 / +0.32); the order changed at 486 of 8,608 shop exits, in 96 / 91 / 98 of 300 games (frozen minimum 30); better / worse deals 42/5, 39/11, 45/9; blind pass rates up 1-2 points at Antes 4-7, compounding (Ante 7 blinds entered 432 vs 349); gain includes the policy's reaction after a swap, not pure scoring; no win-rate claim; G0 identical to the recorded games on all 900; LH (lookahead hand play from Ante 5, honest view; descriptive): LH minus A +0.35 &plusmn; 0.11 (CI +0.23 to +0.46; +0.35 / +0.38 / +0.30), LH minus AO +0.03 &plusmn; 0.15 (CI -0.12 to +0.19, not pre-registered: cannot say which is better), wins 9 vs 8; LH ran on the owner's decision past its timing gate (4.26 h > 4 h) and was paused at 336/900 and resumed per game; Sol LH results r1 AGREE; runs used W=10 where machine.py said 11 (immaterial); Sol results r1 AGREE; entry 47 |
| **shop08** own shop: the shop04c copies continued 1M steps two ways; **shop08r** may swap a joker with its left neighbour in the shop (at most 10 swaps a visit, each swap described to the shop head in a new SWAP column; amendment AM1: one learnable swap-logit offset per copy, set so swaps start at about 2% of the choice); **shop08c** = plain continuation (control); both evaluated with AO on (**jackdaw 0.2.3 Rust**, native route; evaluated on the official release) | **AO on: shop08c 14.58 / 14.40 / 14.92; shop08r 14.99 / 14.04 / 14.74** (AO off: 14.26 / 14.16 / 14.53; 14.60 / 13.80 / 14.46) | 5.34 / 5.29 / 5.45; 5.49 / 5.18 / 5.41 (AO on) | 24 blinds (AO on: shop08r 16 wins in 900, 7 / 4 / 5; shop08c 12, 3 / 4 / 5) | pre-registered primary shop08r minus shop08c (AO on) **no measured reading** -0.04 &plusmn; 0.31 (CI -0.35 to +0.27; +0.41 / -0.35 / -0.18, copies disagree in sign); T, V pass, exposure met (169 / 122 / 45 of 300 games with an agent swap; minimum 30); swaps 1,143 / 495 / 178, of which undos 41% / 33% / 34% (sampled training 20 / 13 / 7%, not matched); cap-hit visits 67 / 22 / 9 hold 59 / 44 / 51% of swaps; for s1 swaps per game rise with the ante among games reaching it (0.10 at Ante 2 of 296 games, 3.33 at Ante 8 of 21), not for s2 or s3; descriptive: AO off -0.03 (CI -0.32 to +0.26), AO adds +0.30 (r) and +0.31 (c), interaction -0.01; vs shop04c + AO +0.13 (r) / +0.17 (c), mixing recipe and 1M steps; whole recipe with AO and the AM1 start, not ordering skill alone; legacy observation; A6 smoke attempt 1 crashed before training (the trainer read SWAP_RULE_VERSION from the package, which does not export it), fixed in Python before the freeze; Sol eval r1 AGREE; entry 48 |
| **shop09** (no training): the shop04c finals re-evaluated under **obs v2**, the observation fixed to show only what a player can see; arms A (`shop04c_sK+ov2`) and AO (`shop04c_sK+ov2+shopAO`); trained on obs v1 (**jackdaw 0.2.3 Rust**, official release) | **AO 13.97 / 14.55 / 14.55** vs recorded v1 AO 14.26 / 14.45 / 14.69; **A 13.78 / 14.15 / 14.19** vs v1 13.92 / 14.17 / 14.37 | AO 5.14 / 5.34 / 5.33; A 5.08 / 5.21 / 5.21 | 24 blinds (AO 9 wins in 900, 2 / 4 / 3, v1 AO 10; A 5, 2 / 2 / 1, v1 A 8) | frozen rule (plan 6b): D = v2 AO minus recorded v1 AO, -0.107 &plusmn; 0.263 (CI -0.369 to +0.156); the lower end is below -0.3, so **ESCALATE_TO_OWNER**; the estimate and the width decide together (at this half-width the rule fires for any estimate below about -0.037); the CI spans zero, so a drop is not resolved, and it does not show equivalence either; per copy -0.293 / +0.107 / -0.133, every CI spans zero; arm A (descriptive, against the plain v1 rows) -0.114 (CI -0.358 to +0.129); validity PASS (6 cells x 300 deals, no masked action, dead end or truncation); exposure (descriptive): a hidden-information condition at about 1 decision in 42, an input difference outside the discard and times-played channels at about 1 in 35, a difference in any key at about 36%; D mixes removed information, withheld public information, a new discard sample and inputs the v1 weights never saw, so it is not a measure of exploitation; owner round 11: Train first (+1M per copy under obs v2), nothing built before the plan is approved; Sol eval r1 AGREE; entry 49 |
| **shop10** own shop: the shop04c copies (trained on obs v1) continued **1M steps on obs v2** (`shop10v_sK`, shop08c's recipe plus `--obs-version v2`), evaluated on v2 with arms A (`shop10v_sK+ov2`) and AO (`shop10v_sK+ov2+shopAO`); comparators played on v2: shop04c (shop09's cells) and shop08c (`shop08c_sK+ov2`, 6 new cells) (**jackdaw 0.2.3 Rust**, native training, official release for evaluation) | **AO 14.30 / 14.09 / 14.48**; A 14.06 / 13.79 / 14.23; on v2 shop08c AO 14.46 / 14.34 / 14.63, A 14.01 / 14.10 / 14.39 | AO 5.25 / 5.19 / 5.30; A 5.18 / 5.08 / 5.22 | 24 blinds (AO 9 wins in 900, 1 / 3 / 5; shop04c on v2 9, shop08c on v2 13; A 7, 1 / 2 / 4; shop04c 5, shop08c 14) | descriptive, no decision rule, no base gate: R1 shop10v minus shop04c on v2 (AO) -0.066 &plusmn; 0.307 (CI -0.373 to +0.242; +0.333 / -0.460 / -0.070, copies disagree in sign), mixes 1M more steps with adaptation to v2; R2 minus shop08c on v2 (AO, equal budget) -0.183 &plusmn; 0.340 (CI -0.523 to +0.157; -0.157 / -0.243 / -0.150), still holds every v2 change and the module difference; R3 on arm A -0.016 (CI -0.311 to +0.280) and -0.143 (CI -0.461 to +0.174); the hypothesis (R1 above zero, R2 near zero) did not show, and nothing is resolved; neither R1 nor R2 estimates reliance on private information alone; AO contrasts compare deployed systems; training 20.6 min, 30 gate checks passed, no recovery, finals START + 1,000,960; validity PASS (12 cells x 300 deals, no masked action, dead end, truncation or Sort/Swap shop action); testing cut to the minimum on the owner's instruction (regression stopped part-way, Sol freeze review in parallel); results not yet independently reviewed; **the shop10v finals are the base for the LH v2 + AO 2x2** (fixed in advance); entry 50 |
| **shop11** (no training): the shop10v copies with **LH v2** (a scripted lookahead plays hands and discards from Ante 5 on an honest view: steps aside when cards are face down or the joker order is hidden, never reads the draw-pile order, its own random numbers) and **AO**, a 2x2 on obs v2; A (`shop10v_sK+ov2`) and AO from shop10, LH2 (`shop10v_sK+ov2+shopLH2`) and LH2AO (`+shopLH2AO`) new (**jackdaw 0.2.3 Rust**, official release) | **LH2AO 14.77 / 14.57 / 14.79**; AO 14.30 / 14.09 / 14.48; LH2 14.45 / 14.24 / 14.43; A 14.06 / 13.79 / 14.23 | LH2AO 5.39 / 5.32 / 5.41; LH2 5.29 / 5.20 / 5.28 | 24 blinds (LH2AO 12 wins in 900, 1 / 5 / 6; AO 9; LH2 11, 4 / 2 / 5; A 7) | owner's rule fixed before the data (round 10 Q1): **HELPS**, P = LH2AO minus AO +0.420 &plusmn; 0.122 (CI +0.298 to +0.542; +0.470 / +0.480 / +0.310, every copy above zero); exposure gate met (LH changed the choice in 229 / 225 / 227 of 300 games, gate 30); loophole review clean; Sol result r1 AGREE; descriptive: LH2 minus A +0.352 &plusmn; 0.108, LH2AO minus LH2 +0.337 &plusmn; 0.118, AO minus A +0.269 &plusmn; 0.091, interaction +0.068 &plusmn; 0.085 (CI -0.017 to +0.153), the gains roughly add; games reaching Ante 7: AO 165, LH2AO 209; copy 1: AO on top of LH raises that tail 53 -> 70 but wins 4 -> 1; validity PASS (6 cells x 300, Antes 1-4 equal to the recorded A / AO games on every deal); LH steps aside 1,178 times against 13,839 decisions on LH2AO; an LH game took about 45-54 s in the smoke against about 2 s; a test-time scripted hand player, not a better network: **the next plan teaches hand play from LH** (a teacher, never a reward term); entry 51 |
| **shop03** own shop: shop02_sK continued 1M steps with hand play unfrozen (lr 1e-4, entropy 0.01; **jackdaw 0.2.3 Rust**, trained on the native route, evaluated on the official release) | **13.55 / 13.60 / 14.22** vs shop02 on Rust 13.08 / 13.08 / 13.59 | 4.99 / 5.02 / 5.22 | 24 blinds (s1 100060, 100236; s2 100236; s3 100060, 100065, 100154, 100230, 100261) | pre-registered: **helps**, shop03 minus shop02 +0.54 ± 0.33 (CI +0.21 to +0.86; predicted +0.3 to +1.0); vs control shop02x **no measured reading** +0.22 ± 0.31 (CI -0.09 to +0.52); 8 wins in 900 games vs 5; vs ft01 + C REACHES C +2.58 ± 0.47; + C hand play +0.25 (CI -0.03 to +0.52); Ante 7 pass 27% vs 13%; money at Ante 5 shop $69 (shop02 $52, C $19); hand-play agreement with shop02 57-66%; Spectral guard not exercised; Sol results review r3 AGREE; entry 43 |
| **shop02x** own shop (control): shop03's recipe with hand play frozen (**jackdaw 0.2.3 Rust**, native route) | **13.48 / 13.12 / 14.11** | 4.99 / 4.87 / 5.19 | 24 blinds (s1 100236, 100279; s2 100236; s3 100236, 100261) | control: +0.32 over shop02 on Rust (descriptive); shop02x_s2 crashed once (engine refused a consumable use it had offered, IllegalActionError at 1,462,272) and restarted from 1,451,472: the restart replayed training deals already seen, effect unknown, final counter 2,001,872; entry 43 |
| **teacher01**, clones s1, s2, s3 + amended s1 (run10's network trained by behaviour cloning on 29,198 decisions of the lookahead + shop C, 20 epochs; amendment 1: lr 3e-3, 70 epochs, best epoch; no PPO, no DAgger; **jackdaw ca0c061**) | with shop C **10.03 / 9.55 / 10.32**, amended s1 9.74; own shop about 2 (never saw a shop) | 3.73–3.96 (with C) | 24 blinds | below run07 + C on every seed: −1.18 / −2.19 / −1.06, amended −1.47 (every interval below zero); copies-mean −1.48 ± 0.38; about 3 below the lookahead + C; loss in Antes 1–3; held-out hand-play agreement 40–48%, below a no-network menu rule; more agreement did not give better play (29% of the teacher's hand-play labels are ties); amendment 1 (owner-approved after readout 1) added a seed-1 gate that stopped it before DAgger, so the pre-registered primary was not measured; entry 33 |
| **run10**, seeds 1, 3, 4, 5, 6 (run07's recipe with scored discards: each Discard action gets a 6-draw estimate of its clear chance; 640-slot action table; 5M, **jackdaw ca0c061**) | with shop C **11.38 / 11.76 / 11.14 / 11.71 / 11.56**; own shop 7.70 / 7.76 / 7.59 / 7.72 / 7.63 | 4.19–4.42 (with C) | 24 blinds | pre-registered: **no measured difference** from run07 + C (+0.17 / +0.38 / −0.07 / −0.03 / +0.19 per panel seed, every interval contains zero); mean of the five copies minus run07's three +0.07 ± 0.23 (recipe-level uncertainty about ±0.4); secondary readouts lean slightly down, none measured; the feature is used and changes which cards are discarded (lookahead keep-sets 50–75% vs 30%), not how often; no gain on run07's 893 fatal blinds (greedy 31.1% → 31.2%), discard metrics and failure bands unchanged; seed 2 stopped at 1M (sold its jokers), reported; entry 32 |
| **run09 arm B (run09m)**, seeds 1–5 (run07's recipe with the menu weight starting at 6, 5M, **jackdaw ca0c061**) | with shop C **11.52 / 11.53 / 11.60 / 11.56 / 11.49**; own shop 8.02 / 7.89 / 7.43 / 7.83 / 7.73 | 4.32–4.35 (with C) | 24 blinds | pre-registered: **no measured difference** from run07 + C (+0.31 / −0.21 / +0.22 / +0.35 / −0.25 per panel seed, every interval contains zero; the sign follows the run07 partner); at 2M close to run07's final level with C (one pair of five below, −0.61 ± 0.39); menu weight 7.8–8.1 at 5M against run07's 6.3, same play: the menu was an early bottleneck, not the ceiling; same hand play on run07's 893 fatal blinds (greedy 31.1% → 30.7%, sampled 23.9% → 23.8%); entry 31 |
| run09 arm A, seed 1 only (256×256 ReLU at lr 1e-4 after a stop rule, amendments 1 and 2) | with shop C 10.42; own shop 7.23 | 3.98 (with C) | 24 blinds | single-seed readout, no verdict: −0.79 / −1.32 / −0.96 against run07_s1–s3 + C; learns like run07 at a third of the pace (menu weight 2.86 at 5M); confounds width with learning rate, says nothing about width; entry 31 |
| **run08**, seeds 1–3 (run07's recipe trained with the scripted shop C making every shop and pack decision, 5M agent decisions, **jackdaw ca0c061**) | with shop C **11.54 / 11.28 / 11.35**; with its own never-trained shop 2.99 / 2.79 / 2.95 | 4.26–4.36 (with C) | 24 blinds | pre-registered: **no measured difference** from run07 + C (+0.33 / −0.46 / −0.03 per panel seed); also none at 3.35M (equal practice) or 2M; on the same fatal blinds from the same position, greedy hand play clears the same share as run07 (31%) and sampled play slightly less; Ante 5+ 47% (48%); 10 wins in 900, verified; entry 27 |
| **lookahead hand play + scripted shop C** (no training; step 0 of the run09 campaign, **jackdaw ca0c061**) | **13.09 ± 0.49**; lookahead alone 3.46; greedy + C 5.41 | 4.89 | 24 blinds | pre-registered rule met: +1.88 / +1.35 / +1.71 per panel seed over run07_sK + C, +1.55 / +1.81 / +1.74 over run08 + C; Ante 5+ 67% (48%); 2 wins; 6.5 s per hand decision; the teacher is worth cloning; entry 30 |
| random | 0.00 ± 0.01 | 1.00 | 1 blind | floor |
| run01 (jackdaw shaped reward, idle actions allowed) | 0.00 | 1.00 | 0 | learned to stall; see notebook entry 7 |
| run02 (idle masked, own reward, 1M steps, seed 0) | 2.06 ± 0.24 | 1.33 | 11 blinds (ante 4) | first honest result, and the best of four training seeds; see entry 12 |
| run02 recipe, seeds 1–3 (1M steps each) | 0.79, 0.66, 0.43 → 0.63 ± 0.18 across these three; 0.99 ± 0.73 across all four 1M seeds | 1.04–1.12 | 10 blinds (ante 4) | the seed-to-seed spread; ± here is the sample sd across training seeds |
| greedy / greedy-discard / lookahead (scripted hand play, no shop) | 1.01 / 2.24 / **3.34** ± 0.11 | 1.07 / 1.36 / 1.78 | 4 / 5 / 6 blinds | Ante 1 cleared on 7% / 36% / **78%** of seeds; the 5M recipe clears it on 35 ± 8% across its four seeds (level with the heuristic, with a shop); 1 of 300 lookahead runs passed Ante 2; entry 15 |
| run07 + scripted shop, **C2s** (stage 2 forward simulation alone: economy term off, stage 1 swap margin; **jackdaw ca0c061**) | 11.42 / 11.71 / 11.45 | – | 24 blinds | pre-registered: **no measured difference from stage 1** (C2s − C +0.21 / −0.03 / +0.07 per panel seed); C2s − C2 +1.18 / +1.26 / +1.21, so the economy term caused stage 2's loss; Ante 5+ 47%; 7 verified wins; ~10× the cost of stage 1; entry 26 |
| run07 + scripted shop, **stage 2** (joker value over the rest of the ante, round-end effects, money jokers by exchange rate; **jackdaw ca0c061**) | C2 10.24 / 10.45 / 10.24; D2 9.51 / 9.68 / 9.64; E2 (reserve from Ante 3) 9.94 / 10.09 / 10.00 | – | 24 blinds | pre-registered: **worse than stage 1** (C2 − C −0.97 / −1.29 / −1.13 per panel seed), a reserve from Ante 3 costs (E2 − C2 −0.29 / −0.36 / −0.24); post-mortem: sequences never discard, so Delayed Gratification was valued like a ×Mult joker and became the most bought; 14 verified wins; entry 25 |
| **run07 + scripted shop** (run07_s1–s3 hand play; rule-based shop that values each joker by score with it minus without it; no training; **jackdaw ca0c061**) | **C (no reserve): 11.21 / 11.74 / 11.38**; D (with a $0→$25 reserve): 10.42 / 10.58 / 10.24; B (run07's shop under money masks): 4.00 / 6.73 / 5.57 | C 4.27–4.42, D 3.94–4.06 | 24 blinds (Ante 8 boss beaten) | per panel seed vs run07 as is: C +3.34 / +4.11 / +3.61, D +2.55 / +2.95 / +2.47; Ante 5+ 8.8% → 48% (C) / 42% (D); pre-registered rule met, **the shop is the limiter**; **first wins in the real game: 11 of 3,600 games** (C 7, D 3, B 1); the reserve costs about 1 blind (D − C); B is run07 off its training distribution; entry 24 |
| **run07**, seeds 1–3 (run06 with an observation limited to what a player can know, 5M, **jackdaw ca0c061**) | **7.87 / 7.63 / 7.77 → 7.76 ± 0.12** against run06 replayed on ca0c061 8.19 / 7.64 / 7.52; per panel seed −0.32, −0.01, +0.25: no measured cost | 3.06–3.15 | 20 blinds | the new baseline; ends twice as often at the four face-down bosses (entry 22) |
| **run06**, seeds 1–3 (run05r + the **scored menu**: per-slot combo scores and a logit-bias head, 5M steps) | **8.32 / 7.67 / 7.53 → 7.84 ± 0.42**; run05r 4.94 / 5.60 / 4.91 → 5.15 ± 0.39 | 3.04–3.33 | 22 blinds (ante 8, boss not reached) | every seed beats its run05r pair by +2.1 to +3.4 per panel seed; best offered combo played 63–65% vs 36–39%; **Ante 1 cleared on 91–92%** (lookahead 78%); pre-registered rule met; entry 20 |
| **run05r**, seeds 1–3 (run05 recipe retrained in the corrected game, 5M) | 4.94 / 5.60 / 4.91 → 5.15 ± 0.39 vs run04 4.68 ± 0.49 | 2.19–2.41 | 17 blinds (ante 6) | +0.83, +0.62, −0.03 per seed: rule not met, the hand summary alone is not a measured gain in blinds; discards while holding a winner 7–12% vs 24–28%; entry 20 |
| **run05 vs run04 at 5M**, corrected (the six 2M models continued to 5M, same seeds; run05 played in the real game) | run05 4.99 / 4.77 / 4.78 → 4.85 ± 0.12; run04 4.12 / 4.98 / 4.95 → 4.68 ± 0.49 | 2.13–2.22 | 17 blinds (ante 6) | one run05 seed of three above its pair (+0.88, −0.20, −0.17 per panel seed): no measured difference in blinds. Discards while holding a winner 24–28% vs 8–11%. Entry 18 published 5.49 ± 0.17 and "every seed positive" from the mutated game; corrected in entry 19 |
| **run05**, seeds 1–3 (run04 + the hand-summary observation, 2M steps), corrected | 4.07 / 4.39 / 2.88 → 3.78 ± 0.80 across seeds, in the real game | 1.60–2.00 | 17 blinds (ante 6) | **trained and first evaluated in a mutated game**: the hand summary wrote into the live game (entry 19). The published 4.21 ± 0.98, five Ante 8 runs and the "first win" do not reproduce in the real game. Discards while holding a winner 6–12%; retrain run05r in progress |
| **run04**, seeds 1–3 (same recipe, **full 218-combo action table**, 2M steps) | **3.96 / 4.18 / 3.72 → 3.95 ± 0.23** across seeds | 1.83–1.96 | 15 blinds (ante 6) | paired legacy-table controls at 2M: 2.65 / 1.54 / 2.55 (2.25 ± 0.61); Ante 1 cleared 48 ± 4% vs 25 ± 8%; discards unchanged; entry 16 |
| **run03** (same recipe, 5M steps, seed 0) | **3.44 ± 0.35** | 1.76 | 13 blinds (ante 5) | best of the four 5M seeds; no trend after ~2M steps (2.0–3.6 in training); crashed once on a simulator dead end and was resumed from 3.15M (entry 12) |
| run03 recipe, seeds 1–3 (5M steps each) | 3.15, 2.43, 2.57 → 2.90 ± 0.48 across all four 5M seeds | 1.46–1.70 | 13 blinds (ante 5) | every 5M seed beats every 1M seed; paired gain per seed +1.91 ± 0.43; seed 2 still climbing slowly at 5M; see entry 13 |

± on a single run is the 95% confidence interval across the 300 evaluation seeds for that one model; the
spread across training seeds is several times larger, so single-copy comparisons at 1M steps mean little.
With four seeds per budget, 5M steps beats 1M for this recipe: 2.90 ± 0.48 against 0.99 ± 0.73 blinds per run
(mean ± sd across seeds, entry 13).
Source data in `data/`; reproduce with the scripts above.

## Scripts

| Script | What it does |
|---|---|
| `scripts/sim_smoke.py [seconds]` | Random agent in jackdaw; prints steps/s and the observation/action spaces |
| `scripts/train_ppo_baseline.py --timesteps N --run-name NAME` | MaskablePPO on jackdaw's env (RunWrapper reward and the full 218-combo table by default; `--hand-features` adds the hand-summary observation; `--legacy-encoding` for runs 01–03's table, `--raw` for jackdaw's reward); logs to `runs/NAME/tb`; `--subproc` for one process per env (twice the steps/s of the default on the Linux box); the learner runs on the CPU on both machines (`--device cpu`, the default) |
| `scripts/evaluate.py --seeds N [--model runs/NAME/final.zip]` | Fixed-seed panel: random vs trained model, with confidence intervals and a dead-end count |
| `scripts/train_ppo_baseline.py ... --resume runs/NAME/ckpt/ppo_K_steps.zip` | Continues a run from a checkpoint up to `--timesteps` total, same folder and TensorBoard log |
| `scripts/export_tb_curves.py NAME [NAME ...]` | Exports a run's TensorBoard scalars into `data/training_curves.csv` (replaces that run's rows) |
| `scripts/build_results_page.py` | Rebuilds `site/results_dashboard.html` from `data/*.csv` |
| `scripts/baselines.py --policy {greedy,greedy-discard,lookahead} --seeds 300 --workers 8` | Scripted hand-play baselines on the panel (no shop); `record_baselines.py` copies them into the data CSVs (entry 15) |
| `scripts/diagnose_shop.py --model runs/NAME/final.zip --seeds 50` | What the policy does between blinds: purchases by card set, rerolls, money kept, jokers held per ante |
| `scripts/diagnose_hand_play.py --model runs/NAME/final.zip --seeds 50` | Scores every playable combo at each PlayHand decision; how often the agent played the best hand it held (notebook entry 14) |
| `scripts/nopeek_check.py runs/NAME/final.zip --scored-menu --out data/nopeek/NAME.csv` | Plays the panel with the observation scored on the game's rng copy (as trained) and on an independent rng; measures how much a model relies on seeing random rolls early (notebook entry 20) |
| `scripts/run_endings.py runs/NAME/final.zip --honest-menu --out CSV` | Which blind each panel run ends on (face-down bosses vs the rest) and which shop/pack actions the model uses (entry 22) |
| `scripts/facedown_play.py runs/NAME/final.zip --honest-menu` | With face-down cards in hand: how often the model plays one, by boss (entry 22) |
| `scripts/scripted_shop.py --arms A B C D --workers 12 --record` | Scripted shop baseline: rule-based shop and pack phases (joker value = score with minus without, on hands dealt from the current deck) with a model's hand play; arms A–D, arm A must reproduce the model's recorded rows; `--pilot` for firing rates on non-panel seeds (entry 24); `--run run08 --versus run07` for other recipes' models and the paired comparison (entry 27) |
| `scripts/failure_analysis.py --run run07 --workers 12` | Why scripted-shop runs end: replays each recorded shop C game and, at the blind it died on, tests other hand players from the same position and the board's ceiling; per-ante-band readouts (entry 27) |
| `scripts/board_matched.py --fatal run07 --players run08 run07 --workers 6` | Board-matched hand play (run08 readout 2b): other models replay the blind each recorded shop C game died on, from its first hand with the same deck order; share cleared greedy and sampled, paired per blind (entry 27) |
| `scripts/lookahead_shop_panel.py --players lookahead greedy --arms A C --out DIR [--record]` | Step 0 of the run09 campaign: a scripted hand player (lookahead, greedy, greedy-discard) with scripted shop C on the panel, paired against the recorded run07/run08 + C rows; greedy + A is the harness check; `--pilot` for timing; `--record-from DIR` writes the rows (entry 30) |
| `scripts/campaign_launch.sh` | The run09/run10 campaign launcher: trains the pre-registered seeds one after the other on the Linux box (arm B, then arm A as amended, then run10; notes/decisions/run09_preregistration.md, run10_preregistration.md, amendments in run09_campaign.tsv) |
| `scripts/reevaluate.py --workers 12` | Replays every recorded agent on the installed jackdaw with its recorded flags; writes `data/jackdaw_<commit>/` (summary, histogram, per-seed blinds) and leaves the old rows alone (entry 21) |
| `scripts/bounds_field_check.py runs/NAME/final.zip --scored-menu --seeds 300` | On a model's own panel games, checks the engine's score for each play against the honest lower/upper bounds (run07, `--honest-menu`); any unexplained play is a bug |
| `scripts/machine.py` | Prints what this machine can run: physical cores, available memory and the `--workers` default the panel scripts use (audit note of 19 Oct 2026) |
| `scripts/sync_machines.sh pull|push user@host [--go]` | Moves the git-ignored artefacts (`runs/`, `logs/`, `runs_*.log`, `.claude/skills/`) between the MacBook and the Linux box; dry run unless `--go`; never the venv |
| `.balatro/bin/python -m pytest tests/` | Wrapper regression tests (dead-end guard) |

TensorBoard: `.balatro/bin/tensorboard --logdir runs` then open http://localhost:6006.

GitHub (private): https://github.com/garfield-oo7/balatro_rl

## Python environment and the two machines

A Python 3.13 virtual environment lives at `.balatro/` (created with uv; every package pinned in
[requirements.txt](requirements.txt), the same versions on both machines).

```bash
source .balatro/bin/activate
```

Re-create from scratch (either machine):

```bash
uv venv .balatro --python 3.13 && uv pip install --python .balatro/bin/python -r requirements.txt
.balatro/bin/python scripts/machine.py            # cores, memory, the --workers default here
```

The project runs on two machines and hands off between them: the MacBook (M5 Pro, 15 cores, 24 GB,
runs 01–08 trained there) and a Linux box (Ryzen 7 5825U, 8 cores / 16 threads, 14 GB usable, an
RTX 3050 that the project does not use). What is the same and what differs, measured on 19 Oct 2026
(`notes/decisions/linux_dev_box_audit.md`):

- **Results are the same.** Models trained on one machine replay identically on the other (900 of 900
  shop C games, entry 27). Everything runs on the CPU on both: the learner's device is `cpu` by default
  (SB3's `auto` would pick the Linux GPU, which measured no faster for this network and would split the
  history between CPU and CUDA numerics); evaluation scripts load models with `device="cpu"`.
- **Code, data and notes travel through git.** Commit on one machine, push, pull on the other. The
  git-ignored artefacts (`runs/`, `logs/`, `runs_*.log`, `.claude/skills/`) travel with
  `scripts/sync_machines.sh` (rsync, dry run by default). The venv never travels: rebuild it.
- **Throughput.** One process per env (`--subproc`) runs run07's recipe at about 1,300 steps/s on the
  Linux box after the action-table cache of 19 Oct (1,050 before; the Mac trained run07 at 1,150 in one
  process); the single-process default (`DummyVecEnv`) runs at about 650 there.
  Two runs side by side each drop to about 475 steps/s on the Linux box (its 8 physical cores are
  already busy with one run's 8 env workers) and three at once to about 160 each, less than one run
  alone, so a seed sweep there runs the seeds one after the other; on the Mac three at once cost about 10%.
- **Memory.** The training script preloads SB3's worker module into the forkserver, so the env workers
  share one copy of torch: a run08-style run peaks at 2.0 GB instead of 3.8 GB, bit-identical model.
  Panel scripts take their `--workers` default from `scripts/machine.py` (8 here, where 12 swapped).
- Linux only: PyPI's torch for Linux is the CUDA build (4.3 GB of unused libraries). The Linux box runs
  the CPU-only build instead (`torch==2.14.1+cpu`, installed 19 Oct 2026, venv 5.4 GB → 0.96 GB, same
  numbers on the CPU); the command is in `requirements.txt`.

## Direct answers to the questions you asked

**What projects exist, and what can we reuse?**
The de-facto game bridge is `coder/balatrobot` (JSON-RPC over HTTP; works on macOS). The
simulator to train on is `TylerFlar/jackdaw-balatro` (Python, bit-exact RNG, all 150 jokers,
Gymnasium env, MaskablePPO script, live-validation bridge). `PrimalMentat15/Gambit` is a
faster Rust alternative with no results yet. `DrLatBC/JackPotts` is the best scripted bot
(claims 7% wins) and a natural teacher. `Khetnen/balatro-zero` is the most principled
learning attempt (search + learned prior). Details and a 45-row comparison table in
[03](03_github_projects.md).

**What has the research looked into?**
There is no peer-reviewed paper whose main contribution is a Balatro RL agent. The academic
items are one arXiv paper using Balatro as an LLM-agent eval (DemoEvolve), one conference
paper on LLM/RAG/heuristic agents (Maharaj & Hosein; 0% wins for all, PPO side experiment
hoarded cash), and two bachelor theses (a Level-1 PPO agent on the real game; an exact
discard-probability calculator). The strongest evidence is from open-source write-ups.
Main concepts studied: action-space design for choosing card subsets (masked flat spaces,
hierarchical intent + per-card scores, pointer/autoregressive heads), reward shaping vs
sparse win reward, curriculum by ante/stake, imitation from heuristic or LLM teachers,
decision-time search with tiny budgets (Gumbel AlphaZero-style), determinization so search
cannot see future draws, and simulator fidelity. [02](02_research_survey.md).

**What are they working on now?**
Search + learned prior (balatro-zero, balatro-1v1, stratosfearwashere's `az/`), demonstration
curricula to escape the zero-win regime, bit-exact simulators with lockstep validation, and
on the LLM side, harnesses with exact scoring tools and cross-run memory.

**What are the main challenges?**
(1) Simulator fidelity: three independent authors had to retract or re-measure results.
(2) Sparse terminal reward over 300–600 decisions: zero wins from scratch in every attempt.
(3) The shop/economy: buys pay off antes later; PPO hoards cash, search doesn't discover
economy play. (4) Combinatorial card-subset actions. (5) Imitation is capped by its teacher
and can hurt. (6) Clairvoyance in seeded search. (7) Fixed-seed memorisation and noisy
evaluation. (8) Live-game speed (2–15 s/step). Full list in [02 §4](02_research_survey.md).

**How did they train?**
Universally: train on a Python/Rust reimplementation at ~1k steps/s, keep the real game
(via balatrobot) for validation and evaluation. PPO with action masking is the default
algorithm; most bootstrap from a heuristic teacher with behaviour cloning or DAgger, then
fine-tune; the newest work replaces or augments PPO with Gumbel search and a learned value
net. Rewards are progress-based (per blind/ante), sometimes with same-seed sibling baselines.

**Which of my devices matter?**
Your Steam licence already covers macOS, so the MacBook is the primary machine (install from
Steam, run balatrobot headless, train in jackdaw). The Windows laptop is an optional second
evaluation box. The iOS app cannot be modded or read and is not usable. [04](04_game_interface_and_platforms.md).

**How long, and what is the end goal?**
~3 months (at ~8–10 h/week) to a correctly measured Level-1/2 result and a working
understanding of RL; ~6 months to reach the public frontier on full runs, which nobody has
solved. The realistic end goal is a validated Balatro RL testbed on the Mac with baselines, an
analysis toolkit that teaches you optimal play, one clean learning result, and reusable pieces
contributed upstream. [05](05_recommended_roadmap.md).

## Verification notes
All three research passes tagged claims as verified-from-primary-source vs. snippet vs.
inference, and I independently re-fetched the nine items the roadmap leans on (jackdaw,
balatrobot, taggarttufte, laya, balatro-zero, DemoEvolve, Gambit, JackPotts, Steam store).
Unverified items are marked in each document; the fruit-fly connectome claim and two
"my sim wins 69–100%" repos are flagged as not independently validated.
