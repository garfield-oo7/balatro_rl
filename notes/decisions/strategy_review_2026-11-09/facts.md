# Strategy review, facts (9 Nov 2026, about 12:30 SGT)

Gathered by the strategy-review thread (Claude Opus 5.5) from the files named in each line. Read-only: nothing was run
except reads of files, `systemctl --user list-units`, `uptime` and `git show`. Branch `analysis/strategy-review-2026-11-09`
from local `main` at `38087c5`. Numbers are copied from the files; where a number is computed here, it says so.

**Corrections (9 Nov, after the reviews; details in `report.md` section 4).** (1) The win-rate interval in sections 1
and 7 is wrong: Wilson 95% for 3/300 is 0.34-2.90%, 4/300 0.52-3.38%, 5/900 0.24-1.29%; a 300-seed panel detects large
jumps, not small changes near 1%. (2) Section 3 mixes definitions: 68% in reach is the full label; the 84/48/40% bands are
the deterministic definition (62% overall). (3) Section 6 omits the reward's -0.02 per step (`scripts/balatro_wrappers.py:8,161`).
(4) Section 5's plan path exists only on branch `jackdaw-rust-upgrade`. (5) Section 1: the survey gives "skilled human ~70%"
(`02_research_survey.md:131`); makemake's 74.6% is a pylatro number with a full-state oracle. Also missing: only 15 of 300
panel deals have ever been won by any agent.

Conventions: "blinds" = mean blinds beaten per panel game (300 game seeds, 100000-100299); a win = 24 blinds. "± " on a
single row is the 95% CI over the 300 panel games; "copies-mean" is the mean of paired per-game-seed differences over the
3 training seeds with its CI. Rows on jackdaw 42404f6 are in `data/jackdaw_42404f6/eval_summary.csv`; earlier ones in
`data/jackdaw_ca0c061/eval_summary.csv`.

## 1. The goal and the gap

- Aim: win Red Deck, White Stake. Move to Blue Deck at >= 50% panel win rate, twice in a row (AGENTS.md "Goals").
- Today, best agents (computed from `data/jackdaw_42404f6/eval_summary.csv`, `win_rate` column):

| Agent | Shop | Blinds (per copy) | Wins / 300 per copy |
|---|---|---|---|
| shop02_s1/s2/s3 (PPO-trained shop head, hand play frozen from ft01) | own | 13.07 / 13.06 / 13.60 | 2 / 1 / 2 (5 of 900, 4 distinct seeds) |
| ft01_sK@1M + shop C (PPO hand play, scripted shop) | C | 11.06 / 11.24 / 11.29 | 4 / 2 / 4 |
| run07_sK + shop C | C | 11.21 / 11.74 / 11.38 | 3 / 2 / 2 |
| run08_sK + shop C | C | 11.54 / 11.28 / 11.35 | 3 / 3 / 4 |
| lookahead (scripted search hand play) + shop C, ca0c061 | C | 13.09 ± 0.49 | 2 |

- So the best win rate on any copy is 4/300 = 1.3%; own-shop best 0.67%. The goal is 50%: a factor of about 40-100.
- On 300 seeds, a 1% win rate has a 95% CI of roughly 0-2.4% (computed here, Wilson). No experiment so far could have
  detected a change in win rate; every verdict is on blinds. Win counts never differed measurably between any two agents.
- External reference points (`03_github_projects.md:14,33-51,117`; `02_research_survey.md:18-51,136-160`, all
  unverified claims of other projects, different simulators/rules): JackPotts (rules + Monte-Carlo rollouts + scoring
  sim) claims 7% wins on the real game; `makemake/5k-balatro-games` heuristic teacher (pylatro sim, **Blue Deck**/White
  Stake) claims **74.6% wins**; balatro-1v1 analytic expectimax 1.6-3.2% full-run wins; balatro-zero (Gumbel search 16-32
  sims on jackdaw) 0 wins in 47k self-play games; no learned agent anywhere is above about 3%. Good human players win
  most White Stake runs (common knowledge, not measured by the project).

## 2. What has been tried, in order (README.md:42-73; notebook entries 7-42 in `site/lab_notebook.html`)

Hand-play line (L1), each 3 training seeds unless noted:
1. run01: jackdaw reward, stalled (0 blinds). run02-03: own reward (+1 blind, +1 ante, +10 win, -1 loss; `data/runs.csv`),
   idle masked: 0.99 ± 0.73 (1M), 2.90 ± 0.48 (5M) across seeds.
2. run04 full 218-combo table: 3.95 ± 0.23 (2M). run05/05r hand summary: 5.15 ± 0.39 (5M). One simulator-mutation bug
   (entry 19) retracted a result.
3. run06 scored menu (per-combo score features + logit bias): 7.84 ± 0.42; **+2.1 to +3.4 per seed, the biggest
   hand-play gain**. run07 honest observation (no peeking): 7.76 ± 0.12, the baseline since.
4. Shop C scripted shop (value joker = score with minus without on sampled hands): run07 + C 11.2-11.7, **+3.3 to
   +4.1 blinds, the biggest gain of the project**; first wins (11 of 3,600 games). Shop stage 2 (longer horizon, economy
   term): worse (-0.97 to -1.29); C2s no difference; reserve D costs about 1 blind; C3 (Arcana/Tarot) no difference.
5. run08 (trained with C in the loop, 5M): no difference from run07 + C. run09m (menu weight start 6): no difference.
   run09 arm A (wider net): single seed, no verdict. run10 (scored discards, 5 seeds): no difference (+0.07 ± 0.23).
6. Lookahead hand play (depth 2, 8 draws) + C, no training: 13.09 ± 0.49, +1.35 to +1.88 over run07 + C. 6.5 s per hand
   decision (README.md:57).
7. Imitating the lookahead: teacher01 BC -1.48 vs run07 + C; slot01 per-slot head -0.87; gapw01 value-gap weighting
   no difference from slot01; ft01 PPO fine-tune of gapw01 + C: +0.46 ± 0.36 over the clone, -0.24 ± 0.32 vs run07 + C.
   **Seven hand-play experiments after run07 (run08, run09m, run10, teacher01, slot01, gapw01, ft01) moved nothing past
   run07 + C; the cloned networks stay about 1.9-2.5 blinds below the lookahead teacher + C.**

Shop line (L2), on ft01_sK@1M hand play (entries 39-42; `notes/decisions/shop01_campaign.tsv`):
8. shop01 (shop head cloned from C, DAgger): own minus C -1.21 ± 0.33. shop01b (head reads offered items): -0.76 ±
   0.29. shop01c/c3 (greedy sell rule): +0.13 / +0.27 over shop01b.
9. **shop02 (PPO on the shop head, 1M steps, hand play frozen): +2.81 ± 0.39 over shop01b, +2.05 ± 0.44 over C**
   (`data/shop02/primary.txt`). Predicted +0.0 to +0.6. Mechanism (`advisor/shop02_result.md`): interest economy
   ($2.4/round vs $0.5), more joker buys Antes 3-5. Limit: hoarding ($50-90 at Ante 5-7 shops, little bought).
   Training curve still rising for seed 1 at 1M (+0.44), not for seeds 2-3 (+0.10 / +0.16).
10. shop03 (unfreeze hand play from shop02, 1M more): planned (`notes/decisions/shop03_plan.md`), **waiting on owner
    round 4** (`notes/decisions/owner_questions.md:61-75`); no shop03 unit running (`systemctl --user list-units
    'shop03*'`: 0 units, 9 Nov 12:12 SGT). Prediction +0.3 to +1.0.

The two big moves were (a) giving the network or the shop **computed scores** (scored menu, shop C's with/without test,
lookahead search), and (b) **learning from outcomes with PPO where the teacher was weak** (shop02). Cloning a teacher
never beat it (teacher01, slot01, gapw01, shop01, shop01b). Fine-tuning hand play with PPO gave small or no gains.

## 3. Where agents fail

- shop02 deaths by ante 1-8 (`data/shop02/readouts.txt` item 2), seed 1: [10, 19, 19, 48, 104, 68, 27, 3]; seed 3:
  [7, 16, 15, 39, 106, 82, 31, 2]. **About a third of games end in Ante 5**, most of the rest in Antes 4 and 6. shop01b
  + C peaks at Ante 4-5 (69-74 / 73-86).
- Failure analysis of ft01_s1@1M + C (`data/jackdaw_ca0c061/failure_analysis/summary_ft01@1M.txt`): of 296 deaths, 68%
  "in reach" (some hand player clears the blind from that position), 29% weak board, 3% strong board. By band: Antes 1-3
  84% in reach, Ante 5 48%, Ante 6+ 40% (52% weak board). xMult jokers at death 0.18 per game on average; at Ante 8
  every death is a weak board (4/4). Boss blinds: 56% of deaths; worst bosses The Wall, The Needle, The Mark (29-34%
  death rate per encounter).
- With the lookahead as hand player (`summary_lookahead.txt`): only 26% of deaths in reach, **67% weak board**, best
  combo played 100% of hands; deaths at A4 19/39/4, A5 27/76/4, A6 10/47/7 (in / weak / strong). With strong hand play,
  board strength (what the shop and deck building bring) is the limiter.
- Shop C's blind spots (`notes/design_ideas.md` "Shop C's horizon"): values a joker on one sampled hand today; buys
  fading jokers most (Popcorn 3,561, Ice Cream 3,432 buys), undervalues growing jokers, never buys Tarots, Spectrals or
  Standard packs, so deck-gated jokers (Lucky Cat, Glass, Steel, Stone) never appear; no deck plan. shop02 opened 2
  Spectral packs in 900 games vs 1,480 Buffoon (handoff.md:288).
- Known defect: ft01_s2's frozen hand player sells its whole board during some bosses (16 shop02_s2 games end with no
  jokers; handoff.md:232); greedy board dumps also in s1/s3 at lower rates (shop01 TSV 2026-11-08T14:03:55Z).

## 4. Cost and where the time goes

- Project age: first commit 15 Oct 2026; 25 days. About 20 pre-registered experiments; 15 decision logs, the largest
  `shop01_campaign.tsv` (157 rows, 1 Nov-8 Nov, four experiments shop01, 01b, 01c, 02). Campaign wall-clock (first to
  last log row, computed here): run06 2.5 h, run07 6 h, run08 1.1 days, run09+run10 4.7 days, teacher01 3.9 days, slot01
  10 h, gapw01 6 h, ft01 2.7 days, jackdaw upgrade 0.8 days, shop01-shop02 7.5 days.
- Training speed (`data/runs.csv`; README.md:140-147): run07 recipe 5M in 72 min at about 1,150 steps/s (hand play only).
  With shop C in the loop: 80 steps/s, run08 5M = 17.4 h per seed. shop02 (own shop, trunk frozen): 90-109 steps/s, 1M =
  2.6-3.1 h per seed (`data/shop02/readouts.txt` item 4). shop03 unfrozen smoke 47-102 steps/s (contaminated; TSV
  2026-11-08T14:22:49Z).
- ft01 profile (`ft01_facts.md` section 6): shop C 79% of time (228k hands scored per 1,024 steps), discard menu 13%,
  network 3%, PPO update 4%. Python engine scoring is the hot path.
- Process overhead (counted from the decision logs and `notes/decisions/advisor/`, 45 advisor notes): each experiment has
  facts, an advisor plan, an owner round, a fresh-reviewer freeze, per-seed advisor rounds, a result review and a trail
  review. shop03 has been in planning since 8 Nov 21:21 SGT (handoff launch) and is still not approved.
- Machines: Linux box 8 cores, one training run fills it; seeds run one after another. MacBook 15 cores, 2.5-2.8x per
  process (Rust thread's speed check, `jackdaw-rust-upgrade:notes/decisions/jackdaw_rust_upgrade_campaign.tsv`
  2026-11-08T20:07:30Z). Runs 01-08 trained on the Mac; every campaign since run09 trained on the Linux box
  (`scripts/campaign_launch.sh`, shop01 TSV); the Mac is currently used for Rust port helper jobs.

## 5. The Rust port (branch `jackdaw-rust-upgrade`)

- Owner decided 8-9 Nov to port to Rust jackdaw 0.2.3 (main log `ef388a4`, `5824140`). Plan v4
  (`notes/decisions/advisor/jackdaw_rust_upgrade_plan.md`): **one-to-one port** of every module (inventory lists ~25
  modules and 40 test files), parity gates per stage, every stage reviewed by Sol + Opus up to three rounds; retrain scope
  option (B) about 30-40 box-hours for the chain run07 -> ... -> shop03, (A) 80-120. Stage 0 passed 9 Nov 03:22 SGT;
  Stage 1 (env layer) in progress (`rust_port/stage1.md`).
- Speed check (random play, one process): Linux 42404f6 2,168 steps/s; Rust through the compatibility env 6,327 (2.9x);
  Rust fast path 43,068 (20x). Mac 5,326 / 17,743 / 122,510.
- Earlier advisor (31 Oct, `advisor/rust_port_decision.md`, `advisor/overall_and_rust_training.md`): the hot path is
  hypothetical-state scoring (shop C, lookahead), which Rust 0.2.2 made slower via snapshots (1.84 ms vs 70 us); a
  from-scratch plain-observation agent on Rust was predicted 3.5-5 blinds, 0 wins (upstream's own 30M-step MaskablePPO
  on Rust: 4.52 blinds, 0 of 1,000 wins). Plan v4 routes hypothetical states through board edits on `from_dict` boards
  (2.5 ms per load per plan section 0; per-hand board costs not yet measured in the port).

## 6. Rules that bound any recommendation

- No reward hacking; strategy ideas never as reward terms (AGENTS.md goal 2, design_ideas.md header). Reward is fixed:
  +1 blind, +1 ante, +10 win, -1 loss.
- Honest panel evaluation: fixed 300 seeds, paired, 3 training seeds, never trained on; pilot seeds 200000-200029.
- One-change pre-registered experiments (campaign_protocol.md step 2).
- Observation must be honest (run07: no peeking at future draws; nopeek checks).

## 7. Open items that bear on direction

- shop03 round 4 (8 questions) unanswered.
- Spectral mismatches M1-M5 (Ectoplasm, Ankh) in jackdaw are loophole candidates if an agent learns Spectrals.
- Dashboard: shop rows added 8 Nov.
- The win rate is not measurable at today's level on one 300-seed panel per copy; 900 games per recipe gives about
  ±0.7 pp at 1%.
