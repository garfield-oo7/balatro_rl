# Webpage Review (Claude Opus 5.6): `site/v3_jm_silu_ent_floor_explainer.html`

Thread: [Opus 5.6 full review of Neon HTML webpage (v3_jm_silu_ent_floor_expla...](t3-thread://v2/577113d0-e720-42ff-9257-38decc4b23bc/thread:delegated-task:command%3Amcp%3Afdf8120f-dc47-4a6e-8131-3ff803423b7f%3Adelegate-task%3A8414145c-8f59-4b6f-b8e1-3110b55fda46)

**Verdict: `FIX_THEN_SHIP` (all 26 Must-Fix items and all Clarity & Unslop items applied before opening in Safari).**

## Summary of Must-Fix items applied
1. Switched shop sales to strict `phase == 'shop'` counts (`Floor s1/s2/s3`: `4,240 / 3,695 / 1`, pooled `2,645`; `ent100` pooled `4,112`, `s3` `4,292`; `JM 200M s1` `4,390`) in HTML and `readout.md`.
2. Fixed `s3` KPI note to `"1 shop sale; another 242 came mid-blind"` (245 total).
3. Replaced `"dozens of joker moves"` with `"an average of ~16 three-step joker moves (median ~11; up to 55 on Deal 1100768)"`.
4. Fixed the G2 recommendation in HTML and `readout.md`: dropping lost-blind moves alone leaves `>= 6.1` moves/game on `s3`, so a **losing-blind extra-step ceiling** is required.
5. Fixed `.VALID` badge to `"V3_DEV FINAL: .VALID (3,000 GAMES) + 6,000 MILESTONE GAMES"` and separated the 01:00 halt from the 01:02–01:04 milestone evals.
6. Fixed `p = 1.92e-29` -> `1.91e-29` in HTML, `astra_viz.js`, and `readout.md`.
7. Clarified `13.92 pp` is sample SD (`range 26.7 pp`).
8. Fixed L932 (`starting at 0.020`, `after an early burst near 6M`).
9. Fixed move-cap reset wording (`per-decision`, resets after any committing game action).
10. Expanded glossary to 4 cards (2x2 grid) matching the `"Four RL terms"` heading, explaining `PPO`, `V3_DEV`/`V3_CONF`, `H_eff`, `p_M`, `sampled` vs `greedy`, `cap hits`, `substep_share`, `exact SiLU`, `Best Order`, and `Ceremonial Dagger`.
11–17. Fixed all guardrail slips (direction of 646 vs 302 wins, removed `"proves"`, changed `"Root Cause"` eyebrows to `"Primary Failure (Post-Hoc Evidence)"` and `"Separate Late Symptom"`, fixed 141/323 phrasing, replaced hindsight `"already losing"`, fixed 0–20M entropy comparison against 1.95–2.07 historical range, added move cap beside entropy tax, added exact step labels on `s2` recovery).
18–21. Fixed reviewer attribution (Opus: alarm + losing-blind ceiling; Astra: per-phase logging and ranking 0.014 last), dropped `"bit-for-bit"` / `"preserves the entire 0–80M trajectory"`, dropped unsourced `"+2–4 pp"`.
22–26. Aligned all chart captions to Astra's exact controls (`OpenBooster %`, 3 view buttons, default band view, 7th curve `"Alternate 0.030 -> 0.010 by 100M"`, move-count buttons vs sliders, Panel A/B/C labels, `~19.1` = `~18.8` moves + `~0.25` mid-blind sales/consumables, hero 2-button toggle + Wilson intervals).
27. Applied all Clarity & Unslop polish items (reserved `"stalling"` for delaying a loss, removed `"Sharpened Option A"` collision, dropped unsourced `"0 of 51"`, added Deal 1100768 mid-boss sales context, moved gradient formula into collapsible `<details>`, removed AI tells and exclamation marks).
