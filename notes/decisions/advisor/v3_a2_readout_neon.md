# A2 readout council (steps 4-5): Gemini 4 Neon, thought level high, 15 Dec 2026 about 08:05 SGT

Brief: `notes/decisions/v3/ablation_a2/readout.md` at 65e76a1b, blockers only. Answer as returned (local paths shortened).

---

### Blockers

1. **False per-copy ordering claim for skip tags** (readout.md:65-66):
   The draft states *"Same order in every copy (s3 adds Negative 0.34)."* Only the **top 3** tags (`Polychrome`, `Holographic`, `Foil`) keep the same order across copies; ranks 4-8 differ in every copy in readout.json:501-510, 566-575 and 628-637 (matching `data/v3/v3_0_short_30M_V3_DEV_summary.json`):
   - `s1`: Buffoon 0.298, Investment 0.294, Orbital 0.282, **Meteor 0.261, Skip 0.243**
   - `s2`: **Meteor 0.326** (4th), Buffoon 0.323, Orbital 0.318, Skip 0.305, **Investment 0.304** (8th)
   - `s3`: **Investment 0.400** (4th), Buffoon 0.385, **Skip 0.353**, Negative 0.343, Orbital 0.320 (Meteor is 9th at 0.313)

   Fix: state that the top three (`Polychrome`, `Holographic`, `Foil`) are in the same order in every copy, while ranks 4-8 vary by copy (with `s3` adding `Negative` at 0.34).

### Independent verification summary (no other blockers)

- **Verdict vs. pre-registered rule** (hypothesis.md:31-38): Row 1 matches cleanly: 408/3,000 pooled wins (13.6% >= 318), all 3 copies above their `v3.0` twin (`133 vs 66`, `149 vs 118`, `126 vs 65`), and weakest copy `126 >= 33`. Caveats on 3-copy variance and `A2` vs. `A` being non-decisive match the evidence.
- **Raw evaluation & CSV check**: Direct reads of `jobs/v3a2/run/eval/v3_0_short_30M_dev/results.json`, `v3_eval.json`, `data/v3/v3_dev_eval.csv`, and both twins' raw `results.json` confirm contiguous `V3_DEV` deals `1100000-1100999`, arm `V3AO1`, zero forced exits/truncations/dead ends/masked actions, zero Hieroglyph/Petroglyph games, exact `final.zip` sha256 matches against `artifacts.jsonl`, exact 600/600 game-for-game match between the `final` curve and the first 200 `V3_DEV` deals (`94/600` wins), and exact match for all table numbers, sign tests, paired t-tests (`t=4.76, p=0.0414, 95% CI [+0.51, +10.09]`), and curve checkpoints (`5M-30M`).
- **Twin parity & guard-stop resume** (launch_log.tsv:9-11, `jobs/v3a2/run/logs/supervisor.log`): Manifest diffs across all 3 seeds confirm `ABLATION_A2` differs from `v3.0` only in `gamma=0.99`, `gae_lambda=0.95` (and matching `VecNormalize` gamma), plus the documented native fixes (`b4b9e215`, `bd5fff26`). Across the 01:36-03:00 SGT stop/resume, `40,960` (`s1`), `8,192` (`s2`), and `24,576` (`s3`) steps repeated (all `< 50,000`), training logs replayed those updates smoothly with no `Traceback`/`NaN` and 1 total dead end (`s2`, pre-resume), and `.resume.pkl` confirms exact linear LR (`1.279e-4` at `19.12M` to `3.00e-5`), `ent_coef` (`0.01407` to `0.005`), and monotonic `VecNormalize` `ret_rms.count` (`15.04M -> 19.12M -> 20.00M -> 25.02M -> 30.01M`).

### Score

**9 / 10**: The result is trustworthy and every primary number, statistical check, curve, and verdict matches the raw files; only the per-copy skip-tag ordering sentence at readout.md:66 needs correction.

---

Coordinator's check: confirmed against `readout.json`; applied.
