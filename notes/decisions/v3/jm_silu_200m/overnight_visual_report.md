# Overnight Visual Report: `v3_jm_silu_disc` (100M) & `v3_jm_silu_200m` (200M)

**Written by:** Gemini 4 Neon · **Visualizations & Animations by:** GPT-6.3-Astra · **Window:** 21 Dec 23:16 SGT → 22 Dec 08:29 SGT

- **Interactive Safari Report:** [overnight_safari_report.html](visuals/overnight_safari_report.html)
- **Interactive Compact Dashboard:** [overnight_visual_story.html](visuals/overnight_visual_story.html)
- **Generator Script (verified against raw JSON & logs):** [generate_visuals.py](visuals/generate_visuals.py)

## Overnight Figures & Animations

1. **Scoreboard (all recipes & seeds vs 50% Blue Deck bar):** `visuals/fig1_overnight_scoreboard.png`
2. **Ante 1–8 Survival Funnel & Joker-Order Mechanism Proof:** `visuals/fig2_ante_survival_and_joker_order.png`
3. **200M Entropy Starvation Root Cause & Option A Fix:** `visuals/fig3_entropy_starvation_and_next_steps.png`
4. **Animated 0 → 200M Learning-Curve & Move-Share Race (96 frames, 15 fps):** `visuals/anim1_learning_curve_race.gif`
5. **Animated Balatro Joker-Reordering Explainer (`γ=1.0` Fidget vs `γ=0.997` Clean Swap):** `visuals/anim2_joker_discount_explainer.gif`

## Key Findings (Plain Language)

1. **Sub-step discounting (`γ = 0.997, λ = 0.95`) solved joker-move fidgeting:** `canary_jm_silu` passed all gates on all 3 seeds (`substep_share` 0.0013–0.0317 vs `< 0.15`), eliminating the `s1` runaway (`0.390`) seen in `canary_jm_tanh`.
2. **`jm_silu_100m` jumped to 31.67% V3_DEV (+8.30 pp over 100M `noao_silu`, `p = 0.0089`):** Every seed learned joker moves cleanly (`s1` 33.9%, `s2` 29.5%, `s3` 31.6%), raising `on_best_order_share` from `66.8%` → `75.0%` and cutting blinds lost to bad joker order by **43%** (`75.2/1k → 43.0/1k`).
3. **`jm_silu_200m` pooled 35.93% (`s1` 46.3%, `s2` 31.1%, `s3` 30.4%) and uncovered early move starvation:**
   - **What is move starvation?** An action's probability (`P(MoveJoker)`) gets pushed down near `0.01%` early in training so the policy stops trying moves altogether.
   - **How did it happen?** Stretching `ent_coef` over 200M kept `H_eff`'s downward penalty on moves high for twice as long during 0–40M before late-game synergies existed, starving `s2` and `s3` to `0.02` moves/game by 25M.
   - **What did it do to the model?** It didn't break play (`s2`/`s3` still beat 200M `tanh` by +3.8 pp!), but it silently capped them as fixed-order models (~30.8%), 15.5 pp behind `s1` (`46.3%`, 0 cap hits, 4.20 moves/game, only 2 jokers eaten by Ceremonial Dagger).
4. **Next step (Option A, Recommended):** Decouple entropy decay (`--ent-schedule-steps 100000000`) from learning-rate decay (`200M` or `300M`) to keep all 3 seeds out of starvation and test whether the 3-seed mean moves into the 45%+ range toward the 50% Blue Deck bar.
