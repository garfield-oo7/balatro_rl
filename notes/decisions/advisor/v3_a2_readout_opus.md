# A2 readout council (steps 4-5): Claude Opus 5.5, effort high, 15 Dec 2026 about 08:15 SGT

Brief: `notes/decisions/v3/ablation_a2/readout.md` at 65e76a1b, blockers only. Answer as returned (local paths shortened).

---

## Verdict: no blockers

The verdict follows the rule in `hypothesis.md`, and every number I checked matches the raw files.

**Rule check (`hypothesis.md:33`).** The first row needs three things, and all three hold:
- Pooled wins are 408, against a bar of 318 or more.
- All 3 copies beat their v3.0 twin, against a bar of 2: 133 vs 66, 149 vs 118, 126 vs 65.
- No copy collapsed: the weakest won 126 games, against a floor of 33.

So "the shorter horizon carries A's gain" with "gamma 0.99 / lambda 0.95 with the v3 reward" is the reading the rule gives. The readout keeps the hypothesis's warnings: the result is directional, it recommends the V3_CONF confirmation run, and the gap to A is not read.

**What I checked against the raw files:**
- **Readout script.** I re-ran `paired.py` from the job copy (with `nice`, writing nothing) and diffed it against the committed `readout.json`: **identical**.
- **Right models evaluated.** The `final.zip` sha256 values (s1 fee9c314..., s2 5c065316..., s3 9f5d5de4...) match `v3_eval.json`, the CSV rows and the launch log row B9. The manifest sha256 values also match.
- **Right deals.** The evaluation played deals 1,100,000-1,100,999, arm V3AO1, 1,000 per copy, which is `deal_first` 1100000 for all three recipes. `paired.py:56` asserts that twins played the same deals, and that assertion passed.
- **Twins.** The training settings in `manifest.json` differ from v3.0's `v3_0_sK` only in `gae_lambda` (0.98 -> 0.95), `gamma` (0.998 -> 0.99) and `run_name`, for all three copies.
- **Resume.** It started from the checkpoints at 19,120,128, 19,021,824 and 19,169,280 steps. Each checkpoint's sha256 is in its copy's `artifacts.jsonl`.
  - The first segments' last logged steps were 19.161M, 19.030M and 19.194M, so the resume repeated about 41k, 8k and 25k steps.
  - The resume bundle holds the reward normalisation with gamma 0.99 and the 30M linear schedules. The learning rate at 19.12M (1.279e-4) matches that schedule.
  - All three copies ended at 30,007,296 steps. The one training dead end (s2, at 1.99M steps) came before the resume.
- **Statistics, recomputed by hand:**
  - A2 vs v3.0: paired t 4.76, p about 0.04, interval +0.5 to +10.1 points.
  - A vs v3.0: t 2.32, p about 0.15.
  - A2 vs A: t 1.90, interval -2.6 to +6.6 points.
  - Share of A's gain: 159 / 98 = 1.62.
  - The Ante table, top Boss ante, skips per game, blinds beaten, tags, vouchers, win rate by skips and the curves all match `readout.json` and the CSV.
- **"30M point matches game for game."** Confirmed: 94 wins on the first 200 deals, 0 mismatches out of 600 games. This also shows the evaluation play is deterministic. The eval log does not print greedy vs sampled, but the evaluator is the same one v3.0 and A used.
- **A's Hieroglyph counts.** 290, 307 and 305, as stated, from `ablation_a/paired.json`.
- **Times.** The training end (06:57 SGT), evaluation (07:10), curves (07:25), guard stop (01:36) and resume (03:00) all match the UTC entries in `supervisor.log`. The Mac's clock is set to IST, so file modification times read 2h30 behind SGT.

## Minor corrections (not blockers)

1. **`readout.md:66` is false.** It says the skip tags are in the "same order in every copy". Only the top three (Polychrome, Holographic, Foil) keep their order:
   - s1 continues Buffoon, Investment, Orbital, Meteor, Skip.
   - s2 continues Meteor, Buffoon, Orbital, Skip, Investment.
   - s3 continues Investment, Buffoon, Skip, Negative, Orbital.
2. **`readout.md:22-24` leaves out a number the hypothesis promised.** `hypothesis.md:46-47` promises the deal-clustered interval of the pooled differences. For A2 vs A, `readout.json` gives +0.2 to +3.9 points and a pooled sign-test p of 0.011, but the readout reports only the copy-level t interval. The same deal-clustered statistic is what the readout uses to call the gain over v3.0 "solid". The verdict does not change, because the rule gives the A2 vs A gap no reading. The readout should still print those two numbers and say they rest on six models, not on the recipe.
3. **The speed figures in `readout.md:103` are loose.** Heartbeats from about 00:00 to 01:30 SGT (16:00-17:30Z) show 480-700 steps/s for about 90 minutes. That is neither "300-450" nor "750-830". In the last 10 minutes before the stop it fell to 236-308. This is a process detail only.

## Score: 9 / 10

The verdict, every result number and the trustworthiness of training and evaluation all hold. Points come off only for the false tag-order sentence and the missing A2 vs A deal-clustered interval.

---

Coordinator's check: all three confirmed against `readout.json` and `logs/heartbeats.tsv`; applied.
