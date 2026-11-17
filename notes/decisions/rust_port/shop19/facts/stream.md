# shop19 facts (a): noise or training-deal stream

Coordinator, 15 Nov 2026. Read-only: manifests on the Mac (`~/jru/shop18_work/run`, `~/jru/shop10_run` ... clones,
grep only), `scripts/train_ppo_baseline.py`, `native/crates/balatro_native/src/env.rs`, and shop18's readout
(`rust_port/shop18/results/out/readout.txt`). No games played for this part.

## 1. How a training deal is named
- The trainer builds env i's prefix as `TRAIN{seed}x{i}` when `--seed-in-prefix` is set
  (`scripts/train_ppo_baseline.py:584,592`); the Rust env plays `f"{prefix}_{episode_count}"` with the counter from 0
  at every process start (`env.rs:199-208`). `--seed` also seeds PPO itself (`train_ppo_baseline.py:672`).
- ~~So one flag sets two things~~ **Correction (Sol plan r1 must-fix 1, checked by the coordinator):** line 672 is the
  new-model branch only. Every lane here warm-starts (`--init-from`), and `load_for_resume` (`:427-435`) passes only
  learning-rate and entropy overrides to `MaskablePPO.load`, which restores the parent's saved attributes (its `seed`
  included) and then calls `_setup_model()` -> `set_random_seed(self.seed)` (SB3 `base_class.py` load, `:737-740`;
  `ppo_mask.py:141-143`). So in a continuation `--seed` changes only the deal prefix; the PPO seed stays the lineage's
  saved one. **shop18d differed from shop18c in its training deals only** (the trajectories then diverge because the
  deals differ). Entry 58 and the shop18 plan section 10 said "seed and stream"; the write-up of shop19 corrects it.
- SB3 also seeds the vector env: each env's first reset plays a numeric seed (counter 0), so prefix-named deals start
  at `_1` (Sol r1; `native_vec_env.py:153-160`, `env.rs:200-208`).

## 2. Every continuation in each lineage used seed K
Manifests (grep of `seed`, `seed_in_prefix`, `init_from`): shop03_sK <- shop02_sK; shop04c_sK <- shop03_sK;
shop10v_sK <- shop04c_sK; shop12c_sK <- shop10v_sK; shop13c_sK <- shop12c_sK; shop18c_sK <- shop13c_sK; all seed K,
all `seed_in_prefix: true`, 5 envs. (shop02's manifest is not on the Mac; not needed for the argument.)
- A +1M continuation at 5 envs plays about 200k steps per env, about 1,800 episodes per env at about 110 steps per
  game. So deals `TRAIN{K}x{i}_1` to about `_1800` (the first reset plays a numeric seed) were trained on in each of at least five continuations before
  shop18c replayed them a sixth time. shop18d_sK trained on `TRAIN{K+10}x{i}_*`, deals its lineage never saw.

## 3. What shop18 can and cannot say (fresh block 920000-921999, AO, 2,000 deals; readout.txt)
| | copy 1 | copy 2 | copy 3 | mean | sd across copies |
|---|---|---|---|---|---|
| shop18d - shop18c (training stream only; PPO seed shared, section 1) | +0.312 | +0.544 | -0.101 | +0.252 | 0.327 |
| shop18t - shop18c (teacher, same seed and stream) | -0.314 | +0.385 | +0.120 | +0.064 | 0.353 |
- Each per-copy difference carries a deal half-width of about +/-0.21 (SE about 0.105). If only deal noise moved the
  copies, their sd would be about 0.105; it is about 0.33-0.35 both times. The rest is training-copy variability:
  var(difference of two continuations) about 0.33^2 - 0.105^2 = 0.098, so about 0.22 per continuation if the two
  continuations were equally variable and independent. **An illustrative planning value only** (Sol r1 should-fix 2):
  shop18 has one c and one d per parent, the contrasts may hold real effects and share the evaluation block, so the
  data do not identify a within-parent continuation sd.
- At the copy level (n = 3, the unit a recipe claim needs) shop18d - shop18c is +0.252 with SE 0.327/sqrt(3) = 0.189,
  t = 1.33 on 2 df: not distinguishable from zero. The deal-paired +0.252 +/- 0.129 treats the three copies as fixed;
  it cannot say the fresh stream helps.
- The same spread sits inside shop18t - shop18c, where the stream and seed were equal: a teacher change alone (or the
  chaos of any change) moves a copy by about the same amount. This points to training noise being large whatever the
  stream does. (Both contrasts share the PPO seed, per the correction in section 1.)

## 4. Pricing a study that separates the two (measured costs, shop18)
- Training: a wave of three +1M lanes takes about 21 min on the Mac (786-821 steps/s per lane); lanes need about 4
  cores each.
- Evaluation: AO games about 4 s at W=12, so 1,000 deals per copy take about 5.6 min, 2,000 deals about 11 min.
- Separating seed from stream needs one small trainer change: a flag that sets the deal prefix seed apart from
  `--seed` (absent = today's behaviour, byte-identical). Then "replayed stream, new PPO seed" (prefix `TRAIN{K}x`,
  seed K+20...) and "fresh stream, new PPO seed" (prefix `TRAIN{seed}x`, the default) can be crossed. shop18c is a
  replayed-stream copy and shop18d a fresh-stream copy already; both can be re-evaluated on the new block.
- Copy-level noise for one copy's mean on 1,000 common deals: about sqrt(0.22^2 + 0.105^2) = 0.245 (training 0.22; the
  deal part relative to other copies on the same deals is about 0.074 at 2,000 deals, so about 0.105 at 1,000). With lineage as a block:

| copies per (lineage, stream) | new lanes | training | eval games (1,000 deals) | eval time W=12 | stream effect half-width (t) |
|---|---|---|---|---|---|
| 3 (18 copies) | 12 | 4 waves, about 84 min | 18,000 | about 1.7 h | about 0.26 |
| 4 (24 copies) | 18 | 6 waves, about 2.1 h | 24,000 | about 2.2 h | about 0.22 |
| 5 (30 copies) | 24 | 8 waves, about 2.8 h | 30,000 | about 2.8 h | about 0.20 |

- What any size reads well: the training-copy sd itself (within-cell spread, 14-26 degrees of freedom), which is the
  number every later recipe test needs. With sd 0.25 per copy, a recipe claim of +0.15 at 80% power needs about
  2 x (1.96 + 0.84)^2 x 0.25^2 / 0.15^2 = 44 copies per arm (independent arms, normal approximation; an illustrative assumption, not measured. Sol's shop18
  "44" was pairs at difference sd 0.352).

## 5. What the facts do not show
- Whether training is bit-reproducible for a fixed seed and stream (no exact rerun exists in this lineage). The design
  does not need it: every new copy has its own PPO seed.
- Whether replay hurts through overfitting the replayed deals or through anything else; the study measures only the
  net effect on fresh evaluation deals.
- A within-parent continuation sd: the 0.22 is an illustrative planning value that these data do not identify; the
  study is what measures a copy-mean spread.
