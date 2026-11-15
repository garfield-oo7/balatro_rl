# shop19 plan: noise or training-deal stream (plain continuations from the shop13c finals, obs v2)

Round 20 (`notes/decisions/owner_questions.md`, decided by recommendation). Facts: `rust_port/shop19/facts/stream.md`
(a) and `rust_port/shop19/facts/money.md` (b). Never a reward term: the recipe is shop13c's plain +1M continuation;
only the PPO seed and the training-deal stream vary.

## 1. Question and why it matters for the win rate
shop18's two plain continuations from the same finals differed by +0.252 +/- 0.129 blinds (deal interval), but shop18d
changed the PPO seed and the training deals together (facts (a) section 1), and at the copy level the gap is not
distinguishable from zero (t = 1.33 on 2 df). Two readings lead to different work:
- **Stream:** replaying the lineage's training deals (`TRAIN{K}x{i}_0..~1800`, trained on in at least five
  continuations) costs blinds. Then every continuation should train on fresh deals: a cheap recipe gain.
- **Noise:** one continuation's mean blinds varies by about 0.22 around its recipe's mean (facts (a) section 3). Then a
  trained recipe test at +0.15 needs about 44 copies per arm, so the project should test changes that are fixed at
  evaluation time or large, or pool copies.
The study measures both: the stream effect (primary) and the training-copy sd (secondary, the number every later
recipe test needs).

## 2. Design
- **Trainer flag** `--deal-seed N` (`scripts/train_ppo_baseline.py`): with `--seed-in-prefix`, the deal prefix becomes
  `TRAIN{N}x` instead of `TRAIN{seed}x`; `--seed` still seeds PPO. Absent = today's behaviour, byte-identical
  (argument absent from the manifest). Recorded in the manifest; the resume path refuses a mismatch.
- **Cells** (lineage K = 1, 2, 3; start `shop13c_sK/final.zip`, +1,000,000 steps, shop13c's recipe and flags, module
  pinned a6471310, lanes as shop18c's):
  - **R (replayed stream):** `--deal-seed K`, PPO seeds K+20, K+30, K+40 -> runs `shop19ra_sK`, `shop19rb_sK`, `shop19rc_sK`.
  - **F (fresh stream):** no `--deal-seed` (prefix `TRAIN{seed}x`), PPO seeds K+50, K+60, K+70 -> runs `shop19fa_sK`,
    `shop19fb_sK`, `shop19fc_sK`.
  18 new lanes, 3 per (lineage, stream); six waves of three, about 2.1 h. Fresh prefixes `TRAIN{K+50|60|70}x` appear
  in no manifest of lineage K's chain (checked at the smoke).
- **Not in the primary:** shop18c_sK (R, seed K) and shop18d_sK (F, seed K+10) selected the question; they are
  re-evaluated on the same block as a labelled descriptive row with an "including them" sensitivity line.
- **Evaluation:** never-played block 950000-950999 (1,000 deals), arm AO, greedy, 24 agents (18 new + shop18c/d x 3):
  24,000 games, about 2.7 h at W=12 (measured 18,000 AO games in 2 h 00 min). Panel 100000-100299 arms A and AO for the
  18 new copies (10,800 games, about 1.4 h; descriptive, AGENTS.md "After every training run").

## 3. Rule (fixed before data)
- **Unit:** the training copy. y = a copy's mean blinds beaten (AO) over 950000-950999 (all copies play the same deals).
- **Primary S = mean(F) - mean(R)**, lineage as a fixed block: S = mean over K of (mean of F_K copies - mean of R_K
  copies); SE from the pooled within-cell variance s^2 (6 cells, 12 residual df): SE = s x sqrt(2/9) (for 3 + 3 per
  lineage); 95% CI with t(12) = 2.179. **FRESH HELPS** if the lower end > 0; **REPLAY HELPS** if the upper end < 0; else
  **NO MEASURED READING**. Loophole check clean is required for any reading (no masked actions, dead ends, truncations).
- **Forecast before data:** s about 0.245 -> half-width about 0.25. NO MEASURED READING is the likely outcome; a true
  +0.25 reads FRESH HELPS about half the time. The +0.252 that raised the question is a selected estimate.
- **Secondary N (training-copy sd):** s with its chi-square 95% CI (12 df), and separately within R (6 df) and within F
  (6 df); F's spread includes stream-to-stream variation, R's shares one stream. The deal part is estimated and
  subtracted: sigma_train^2 = s^2 - mean per-copy deal variance (from the per-deal differences between copies of a cell,
  divided by 1,000), printed beside it. Then the budget line: copies per arm for +0.15 at 80% power, two-sided 5%.
- **Scope:** continuations from these three finals, lineage fixed; not a statement about other starts or budgets.
- **Descriptive:** shop18c/d on the block (the sensitivity line S including them as R/F copies); deal-paired copies-mean
  F - R with its deal-only interval (labelled as fixed-copy); Antes 1-4 vs Ante 5+; wins; per-copy means; panel A/AO;
  the **Obelisk tracking line** (shop16_check's code).

## 4. What the result decides (fixed before data)
- **FRESH HELPS:** fresh training deals become the default for every later continuation (`--deal-seed` set to an unused
  value per pass) and the write-up reads shop18d's gap as at least partly stream. A pooled base is then picked only on
  new deals.
- **REPLAY HELPS:** the replayed stream stays; the write-up says so.
- **NO MEASURED READING:** the stream is not shown to matter; later continuations still use a fresh stream (it removes
  one confound at no cost), stated as a convention, not a finding.
- **Whatever S reads, N routes the next pass:** if the lower end of sigma_train's CI is at or above 0.10, a trained
  recipe test needs the copy counts of the budget line and the next passes test fixed-checkpoint (evaluation-time)
  changes or large effects first; if the upper end is below 0.10, trained 3-copy comparisons on 2,000 deals stand
  and shop18d's gap was mostly stream or deal noise.
- The late money (facts (b)): see section 7.

## 5. Validity and controls (minimum list plus)
- Start models' sha256 = shop13 pins (164f0d2c / e0a25f7e / 68de30e4); module pinned.
- The smoke (one short lane each of R and F at a small budget) prints the first deal names played: R must show
  `TRAIN{K}x{i}_0, _1, ...` with a manifest seed different from K; F's prefix must be absent from lineage K's chain
  manifests; the recovery command carries `--deal-seed`; the manifest records it.
- `--deal-seed` absent: the trainer's argument list and manifest unchanged (unit test).
- Every evaluation cell 1,000 (or 300 panel) deals once each, no masked actions, dead ends or truncations; identities
  as pinned. No `native/` or observation change: no clean-clone regression.

## 6. Stops and recoveries
- A lane gate fires: that copy stops, is reported and never replaced; the primary runs on the copies left (cell sizes
  printed; SE from the actual counts).
- One recovery per copy (as shop18): a recovery restarts the deal counter at 0, so a recovered F copy replays its own
  early deals; such copies are flagged in the readout and the primary is also printed without them.
- Validity failure: INVALID RUN, nothing recorded. A loophole-looking result goes to the owner before any claim.

## 7. The late money (facts (b))
To be filled from `shop19/facts/money.md` after its counts are checked against the raw files. Only if the facts show
a spend that stays useful (no joker slot needed, or a held purchase) does shop19 add a fixed-checkpoint test-time rule
on the shop13c finals, with its own rule and forecast written here before any game.

## 8. Selection after data
Seen and never used to tune: panel 100000-100299, 900000-900499, 910000-910299, 920000-921999, facts 930000-930149,
931000-931049, 932000-932299 (money facts), labels 941000-943599. 950000-950999 is played once, at the evaluation.
