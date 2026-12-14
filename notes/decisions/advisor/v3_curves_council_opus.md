# Council review: v3 learning curves and Ablation A (Claude Opus 5.5)

This was a read-only review of the `wt-night2` worktree at commit 6143dfea. I checked the claims against `data/v3/*`, `paired.json`, the curve `summary.json` files, both raw `results.json` files (loaded one at a time) and the training code at e89087c3. A copy of this answer is at `<scratchpad>/v3_curves_council_opus.md`.

## Verdicts

1. **v3.0 at 30M:** it is still improving on every measure, including the ones skipping cannot distort, right to the end of the learning-rate anneal. It has not converged. I would not spend a night extending v3.0 on its own; give the longer step budget to whichever recipe gets frozen.
2. **Ablation A:** the pre-registered rule is met: 11.6% vs 8.3% pooled, and all 3 copies higher. Judged by copy, the evidence is only moderate: +3.3 points on average, SE 1.4, 95% CI about −2.8 to +9.3. The bundle also holds more than the draft says. The legacy reward pays +1 again for every blind replayed after the Hieroglyph or Petroglyph vouchers, which lower the ante. Ablation A learned to buy Hieroglyph in 30% of its games.
3. **Next pass:** Ablation A2, meaning the v3 reward exactly as decision D3 sets it, with gamma 0.99 and lambda 0.95, run on `main`. It is the only candidate that keeps D3 and actually gets softlock-as-loss, because `main` applies that change only under the v3 reward. Its framing needs a fix: A2 separates the horizon from the whole legacy-reward package, not from skipping alone.
4. **Integrity:** nothing here makes the win-rate reading wrong.
   - Greedy evaluation reproduces exactly on overlapping deals.
   - The code head and model sha256s match.
   - There are 0 dead ends, truncations and forced exits.
   - Two pieces of wording are wrong. "Resumed exactly" means state and deal-counter continuity, not bit-for-bit. The 30M curve point flatters Ablation A by about 2 points.

## Reasoning

### Q1. Is v3.0 still improving at 30M?

These come from the 200-deal curves (`jobs/v3a/run/eval/curves/*/summary.json`, pooled over 600 games). "Ante-6 Boss" is the share of games that beat Ante 6's Boss.

| Steps | v3.0 wins | A wins | v3.0 Ante-6 Boss | A Ante-6 Boss | v3.0 Ante-7 Boss | A Ante-7 Boss | v3.0 skips per game |
|---|---:|---:|---:|---:|---:|---:|---:|
| 5M | 0.0% | 0.0% | .053 | .063 | .015 | .015 | 2.23 |
| 10M | 0.0% | 1.7% | .093 | .180 | .028 | .057 | 3.52 |
| 15M | 1.3% | 4.7% | .207 | .315 | .070 | .128 | 4.49 |
| 20M | 3.2% | 6.8% | .312 | .408 | .135 | .190 | 3.35 |
| 25M | 6.5% | 10.7% | .405 | .482 | .188 | .272 | 3.37 |
| 30M | 8.3% | 13.7% | .490 | .498 | .253 | .293 | 2.75 |

- **Beating each Ante's Boss is the right progress measure here.** A Boss cannot be skipped. A Boss replayed after Hieroglyph is counted once, because `scripts/v3_eval.py:294-296` keeps the antes in a set.
- **v3.0 is still moving.**
  - Its Ante-6 Boss rate rises about +0.09 per 5M, almost in a straight line from 10M to 30M.
  - Its Ante-7 rate rose +0.065 over the last 5M.
  - Its skips per game are still changing: 4.49 at 15M, 2.75 at 30M.
  - All of this happened while the learning rate fell from 7.3e-5 to 3e-5 (`launch_log.tsv` row 7). That is a policy still changing, not a plateau.
- **The training diagnostics match the draft.** From the last update in each `jobs/v3/run/logs/v3_0_s*.resume2.log`:
  - entropy loss −1.02 / −1.15 / −0.98;
  - approx KL 0.0026–0.0042;
  - explained variance 0.76 / 0.75 / 0.83.

  I did not open TensorBoard, so I have no trend for these over training.
- **Extend or move on: move on.** `ADVICE.md` §7 says "8–15% win rate and still climbing at 30M" means scaling the frozen recipe to 50–100M in February.
  - If you do extend, run a fresh, longer schedule (60M, say). A warm restart from the 30M weights raises the learning rate again, so it mixes "more steps" with "a second anneal" and has no matched control.
  - **What would change my mind:** v3.1 or A2 levelling off on the Ante-6 and Ante-7 Boss rates by 20–25M, while v3.0 keeps its slope.

### Q2. Ablation A verdict

**Judged by copy.** Wins out of 1,000 V3_DEV deals per copy (`data/v3/v3_dev_eval.csv`):

| Copy | v3.0 | Ablation A | Difference |
|---|---:|---:|---:|
| s1 | 66 | 94 | +2.8 points |
| s2 | 118 | 129 | +1.1 points |
| s3 | 65 | 124 | +5.9 points |

- The paired differences have mean +3.27 and sd 2.43, giving SE 1.40 and t = 2.33 on 2 degrees of freedom. Two-sided p is about 0.15.
- Comparing copies without pairing, 8 of the 9 cross-pairs favour A (exact one-sided p = 0.10).
- The rule is met as written. Only two copies are clearly higher, though: s2's deal-level sign test gives p = 0.44 (`paired.json`).
- The pooled sign test (p = 5.7e-6) ignores the differences between copies, and the draft says so.

**What the legacy reward changes** (e89087c3, `obscompat.rs:88-92, 627-650`). The legacy table has step −0.02, win +10 and no ladder, so every beaten blind pays the +1 blind term. Compared with v3.0, A therefore changes five things at once:

1. the horizon (gamma 0.99, GAE lambda 0.95);
2. a skipped blind loses its +1 for good;
3. **a blind replayed after an ante-lowering voucher pays +1 again**, where the v3 ladder pays nothing until the old maximum is passed (`v3_build_review_astra_r1.md:72-76`);
4. a step cost of −0.02;
5. a win pays +10 instead of +25.

**The agent uses item 3.** From the `events` streams in both `results.json` files:

- Ablation A redeemed Hieroglyph 902 times and Petroglyph 199 times in 3,000 games. v3.0 redeemed neither.
- By copy: 290, 307 and 305 games redeemed Hieroglyph, giving 0.995, 1.034 and 1.080 replayed blinds per game.
- 96, 110 and 122 games show more than 24 blinds beaten; the maximum is 30.
- These two vouchers are 1,101 of A's 3,471 voucher redemptions (32%).
- Hieroglyph costs a hand every round. In all three copies the games that redeemed it won less often (8.3 / 11.4 / 11.8%) than the games that did not (9.9 / 13.6 / 12.7%). Which games reach those shops is not random, so treat that comparison as description only.

**What this does and does not change:**

- **The win-rate result is not a loophole win.** A win still needs the Ante-8 Boss. A's games without Hieroglyph alone (9.9 / 13.6 / 12.7%) beat v3.0's copies (6.6 / 11.8 / 6.5%).
- **A's mean blinds, and its whole curve column, are inflated by replays.** Counting each blind once gives 17.58 / 18.10 / 17.97 per copy, mean 17.88, against the reported 18.92.
- v3.0's mean blinds plus every skip comes to at most 14.72 + 2.72 = 17.44. **On blind slots passed, the two recipes are within about 0.4 of each other.**
- That fits the small gaps in Boss rates at Antes 5–7: +0.8, +1.6 and +2.3 points.
- A's advantage is concentrated at the end. Of the games that beat the Ante-7 Boss, A goes on to win 40% (11.6 / 28.8) and v3.0 31% (8.3 / 26.5).

**The deal data contradict the draft's "the copy pattern leans toward skipping".**

- Within v3.0, games with a skip in Ante 1 won more often than games without one, in all three copies: 8.4% vs 5.0%, 13.0% vs 11.1%, 7.2% vs 6.0%.
- The ordering across copies (more skips, bigger gain) is also what regression to the mean predicts, because v3.0 s2 was its best copy.
- Both comparisons are confounded, so "the gain could come from not skipping" stays possible. Nothing here favours it.

**The curves.**

- Ablation A is faster early on every measure: its Ante-6 Boss rate is .180 vs .093 at 10M, and .315 vs .207 at 15M.
- On the Ante-6 Boss measure the two curves meet at 30M (.498 vs .490).
  - A's last three 5M gains are +.096, +.074 and +.016.
  - v3.0's are +.105, +.093 and +.085.
- That looks like "the short horizon learns faster early and the long horizon catches up". On 600 games the 95% interval on an Ante-6 rate is about ±0.04, so this is a hint, not a finding.
- **The 30M curve point flatters A.** It uses the first 200 deals, where A won 82/600 (13.7%) against 11.6% on all 1,000. v3.0 is 8.3% on both. So the 30M gap on the curve (5.4 points) overstates the real gap (3.3 points).

### Q3. Next training pass

**Recommendation: Ablation A2.** It uses the v3 reward exactly as D3 sets it (ladder, win +25, step 0) with gamma 0.99 and lambda 0.95, on `main` (softlock-as-loss and skip-tag logging), 3 copies × 30M, evaluated on V3_DEV.

- **Hypothesis:** the shorter horizon causes both the faster early learning and the +3 points.
  - If A2 lands within about 1 point of A, and at least 2–3 points above v3.0 with 2 of 3 copies higher, v3.1 takes gamma 0.99 and lambda 0.95 with the v3 reward.
  - If A2 lands near v3.0, the legacy-reward package as a whole carried the gain (lost skip credit, replay pay, step cost, win size). v3.1 then keeps v3.0's settings until the owner approves a reward ablation.
- **Why not candidate 1 (v3.1 on the legacy reward):**
  - It overrides the owner's D3 and the 13 Dec decision of no reward change for skipping (`decisions.md`).
  - It builds in a reward that pays for Hieroglyph replays.
  - **It would not get softlock-as-loss.** On `origin/main`, `obscompat.rs:678-681` turns a dead end into a loss only under the v3 reward; under legacy it stays truncated with only the step term.
  - It breaks Ablation B (`ADVICE.md` §3 item 3), which compares v3.1 against v3.0 with exactly the same reward.
- **The draft's decision rule for A2 needs correcting.** "If it falls back while still skipping, the skip behaviour is the harm" does not follow, because A2 differs from A in skip pay, replay pay, step cost and win size all at once.
- **Cheap checks that need no training, if the evaluator can mask actions (I did not check this):**
  - evaluate v3.0's finals with SkipBlind masked;
  - evaluate A's finals with Hieroglyph and Petroglyph masked.

  Each takes about 20 minutes on V3_DEV. A policy is not trained to play with those actions removed, so treat the results as suggestive only.
- **Caveat to state:** A2 on `main` also differs from v3.0 in code (the visit-cap crash fix, softlock-as-loss). Dead ends in training were rare (one in v3.0 s3), so the effect is probably small.

### Q4. Integrity

| Check | Result |
|---|---|
| Greedy evaluation is deterministic | The first 200 deals of the 1,000-deal finals reproduce the curve finals exactly: v3.0 11 / 28 / 11 wins, A 22 / 28 / 32. |
| Code head and models | `code` is e89087c3 on every row of `v3_dev_eval.csv`. A's model sha256s (39688fcb, 27850585, c0134cc6) match launch-log row A9. The evaluation flags show the legacy reward, obs v3, 2,304 actions and a visit cap of 30. |
| How games ended | Lost blinds plus wins add up to 1,000 per copy. Dead ends, truncations, forced exits and masked moves are 0 in both finals. One forced exit appears in v3.0's 15M curve point. |
| Skip counts | Skips worked out from the blinds stream match the `SkipBlind` counter in every v3.0 game. A's 0 skips is real: every game has its mechanics record (`mechanics_games` is 1000 per copy). |
| AO1 joker reorder | Firing and reorder counts match the draft (A 56,295 / 3,170; v3.0 43,911 / 4,754). I did not re-run `ao_check.py`. |
| Resumes | A had three restarts, all in the first 2.5% of training: kills that left it at the 393,216 and 491,520 checkpoints, and a deliberate SIGTERM at 737,280 to change ProcessType (rows A4–A8). v3.0 was resumed twice itself, at about 12.8M and 25.2M (`launch_log.tsv`). Long continuations on the Mac are not bit-for-bit reproducible (row B). Not a validity problem, but the wording should change. |
| Deal blocks | Everything is on V3_DEV, as the draft says. The curve deals are a subset of the final deals, not an independent sample. |

Not checked:
- the TensorBoard event files;
- `ADVICE.md` §9;
- whether `--norm-reward` uses the run's gamma;
- that the killed v3.0 5M curve point has no duplicate games after its resume. Indirect support: `game_records` would raise on a duplicate, and the count is exactly 200 per copy.

## Disagreements with the coordinator's draft readout

1. **The bundle is missing a difference.** The legacy reward pays again for blinds replayed after Hieroglyph or Petroglyph. A bought Hieroglyph in 902 of 3,000 games and Petroglyph 199 times; v3.0 bought neither. The v3 ladder reward was built to close exactly this loophole, and AGENTS.md goal 2 asks for it to be written up.
2. **The mean-blinds caveat looks only one way.** The draft says v3.0's number is understated by skips, but A's is also inflated by about 1.04 replays per game. Counting distinct blinds, A has 17.88 against v3.0's upper bound of 17.44 with skips added back. The curve note "(Mean blinds again understate v3.0 because of skips)" needs the same addition.
3. **"Buys four times as many vouchers"** is true (1.16 vs 0.29 per game), but 32% of A's vouchers are the two that lower the ante. "Keeps more money" at the Ante-8 shop ($50 vs $23) partly reflects extra rounds of interest from replays, and only games that survive to Ante 8 count.
4. **"The copy pattern leans toward skipping"** has no support. Within v3.0, Ante-1 skips go with higher win rates in all 3 copies, and the pattern across copies is what regression to the mean predicts.
5. **"Learns faster from the start and stays ahead at every point; neither curve is flat"** is half right.
   - A is faster early, but on the Ante-6 Boss measure the curves meet at 30M (.498 vs .490), and A's last 5M gain is only +.016.
   - The 30M curve point overstates A by 2.1 points because of the 200-deal subset.
   - The "±2–3 points" quoted for the 25M-to-30M change is the interval of one rate. The interval of the difference between two rates is about ±3.4 points.
6. **"Killed twice … resumed exactly":** there were three restarts (two kills and a deliberate SIGTERM), and none of the resumes is bit-for-bit exact.
7. **"The gain came from what the network sees and can do"** relies on comparisons with the old learned shops, which were measured on other deal blocks with other recipes. Nothing on V3_DEV supports it, so it should be labelled a reading, not a result.
8. **Candidate 1** would lose softlock-as-loss and override D3. **Candidate 2's** decision rule blames skipping for a fall-back that could equally come from replay pay, the step cost or the win size.
9. **The copy-level uncertainty is missing.** It should report the paired t (p about 0.15, CI −2.8 to +9.3) next to the pooled sign test, and note that s2 on its own is not significant.

**What the draft gets right:** every number in its finals, Boss-rate, shop, curve and diagnostics tables matches the files. The verdict under the pre-registered rule is correct, the V3_DEV-only caveat is there, and preferring A2 to candidate 1 is the right call.

## Score: 6/10

The arithmetic is right throughout. The interpretation misses the Hieroglyph replay incentive and reads mean blinds in one direction only. It also leans on a skip story that the deal data do not support, and its rule for reading A2 blames skipping for more than A2 can show.

**What would raise it to 8–9:**
- add the replay term to the bundle and report distinct blinds;
- drop or soften the lean toward skipping;
- add the copy-level uncertainty and the 200-deal subset bias;
- correct the resume wording;
- note that candidate 1 cannot get softlock-as-loss;
- restate A2 as a test of the horizon against the whole legacy-reward package.
