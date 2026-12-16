# Council Review (Seat A): Arm S (`v3_1S`, `--v31-shop-direct`) at 5M

17 Dec 2026. Independent read-only review of Report 1 (`analyst_1/REPORT.md`) and Report 2 (`analyst_2/REPORT.md`) against raw logs, curve evaluations, manifests, code, and independent CPU probes on 5M and 1M–5M checkpoints.

## 10-Line Summary

1. **5M Gate — FAIL on both bars:** Bar 1 (training ante >= 3.65 in >= 2/3 copies, 4.5–5.0M) fails at **3.46 / 3.54 / 3.54** (mean **3.51**, **0/3**); Bar 2 (Ante 5 Boss >= 30%) fails at **145/600 = 24.2%** (deal-clustered 95% CI **20.3–28.3%**, **0 wins**).
2. **Outcome parity with plain v3.1:** S is indistinguishable from plain v3.1 on paired deals (**-0.2 pts** on Ante 5 Boss) and trails A2 (**-11.2 pts**) and Arm L (**-9.8 pts**); its 2M–5M ante curve flattens with unchanged high `approx_kl` (**0.028**) and `clip_fraction` (**0.14**).
3. **Report checks — both reports are accurate on raw numbers:** Every gate number, behavioural count, and core probe in both reports was verified; the only errors found are minor (Report 1's unnecessary caveat on `global[233]`, and Report 2's `<$15` cash bin dropping negative-dollar Credit Card visits by 0.01).
4. **Why `shop_direct` failed (Report 2's mechanism confirmed and extended):** Direct weights trained cleanly to A2's scale, but S's unnormalized actor latent grew to **4x** A2's dynamic spread, added constructively (`corr +0.49 to +0.55`) to the direct block, and slammed **81–87%** of `shop_head` layer-1 `tanh` units into saturation by 5M.
5. **New finding both missed (#1 — 2M→3M saturation cliff & booster collapse):** Tracking `v3_1S_s1` across 1M–5M checkpoints shows `lat_rms` jumping **1.73 → 2.43** and `sat1` jumping **63% → 75% → 79%** right at 2M–3M when S stalls; simultaneously, S cuts boosters 32% (**3.91/g** vs L **5.60**), driven by a **46% drop in Celestial packs** (**1.34** vs L **2.50**).
6. **New finding both missed (#2 — Arm L's hidden layer-2 shop bottleneck):** While Arm L kept layer-1 saturation low (**34–50%**), two of L's copies (`s1`, `s3`) still developed heavy **layer-2 (`mid`) saturation (35.5%, 19.3%)**, weak cash response (`Δ(RR-NR) +0.14/+0.13`), and ~0 shop sells, whereas unsaturated `L s2` (`0.3%` sat2) sold freely and cleared **44.0%** of Ante 5 Bosses.
7. **What S shows about v3.1's flaw:** Unchecked latent growth (fixed by L) was the primary 2M–5M blocker; direct shop context alone cannot overcome an exploding latent, though S does *not* disprove `shop_direct` when paired with a bounded latent.
8. **Recommendation for tonight — run Arm L alone to 15M (drop S; do NOT run L+S tonight):** S failed both bars and offers zero 5M upside; continuing L alone from its 5M checkpoints honours the pre-registration, saves ~3 hours, and keeps L's 15M verdict clean.
9. **Conditional role for L+S later:** Because Arm L still has 2/3 non-selling, cash-insensitive copies with rising layer-2 saturation, revisit `L+S` *only* after L's 15M readout if L approaches/clears 30/600 wins while lagging A2 in the shop.
10. **Report ranking:** **#1 Report 2** (stronger mechanistic proof, cash-stratified rerolls, spending breakdown, proper deal-clustered CI, verified no-pause run) over **#2 Report 1** (same sound decision and strong direct-path isolation probe, but missed saturation, L's internals, and the spending/reroll-drop pattern).

---

## Plain-Language Terms (First Use)

- **Latent:** The 256-number summary output by the actor trunk (`[256, 256]` layers in v3.1; 128 numbers in A2) that every decision head reads.
- **`approx_kl` / `clip_fraction`:** How far a PPO update moved action probabilities (higher = noisier jolts) and the share of steps where PPO's 20% safety brake engaged.
- **`tanh` saturation (`sat1`, `sat2`):** `shop_head` has two `tanh` hidden layers (`h1 = tanh(inp + ctx)` and `h2 = tanh(mid(h1))`). When `|h| > 0.95`, the neuron sits on the flat edge of `tanh` where input changes (like extra dollars) barely move the score.
- **`dyn_std` / `stat_rms`:** How much a block inside `shop_head["ctx"]` changes from state to state (`dyn_std`, carrying real state information) versus its constant average offset (`stat_rms`, acting like a fixed bias).
- **Deal-clustered 95% CI vs Wilson 95% CI:** Because all 3 copies play the *same* 200 deals, a deal-clustered bootstrap resamples whole deals so shared deal luck does not make the error bar artificially narrow (which a plain Wilson interval assumes).

---

## 1. Claim-by-Claim Verification

Every check below was re-run directly from `/Users/garfield007/personal_projects/balatro_rl/jobs/` (logs, `results.json`, `summary.json`, `manifest.json`, `supervisor.log`, `heartbeats.tsv`, `rss_samples.tsv`), `/Users/garfield007/.t3/worktrees/balatro_rl/v3.1-build-55f8aa3092516fb0/scripts/v31_policy.py`, and an independent CPU probe set (594 shop states & 250 hand states from 24 fresh V3_DEV deals `1100020–1100043`, balanced 8 S / 8 A2 / 8 L, plus 150 shop states from `1100050–1100064` for 1M–5M checkpoints).

### Report 1 (`analyst_1/REPORT.md`)

| Claim | Verdict | Independent Check & Source |
|---|---|---|
| Bar 1: S training ante `(4.5M, 5.0M]` is `3.459 / 3.540 / 3.541` (mean `3.513 ± 0.047`, 0/3 >= 3.65); every-2nd SE `0.020–0.023`; `(4.0M, 4.5M]` `3.47 / 3.60 / 3.52` | **CONFIRMED** | Exact match (`3.4587 / 3.5400 / 3.5413`, `n=61` updates/copy; SE `0.021 / 0.023 / 0.020`; `(4.0M, 4.5M]` `3.465 / 3.601 / 3.520`). Matches `gate_5m_v3_1S.txt`. |
| Bar 2: S Ante 5 Boss `145/600 = 24.2%` (Wilson `20.9–27.7%`; copies `18.0 / 26.5 / 28.0%`; 0 wins); paired S−A2 `-11.2 pts` (`-16.0` to `-6.2`), S−v3.1 `-0.2 pts` (`-4.3` to `+4.0`), S−L `-9.8 pts` (`-14.0` to `-5.8`) | **CONFIRMED** | Exact match (`145/600 = 24.17%`, Wilson `20.9–27.7%`; paired S−A2 `-11.17 pts` `[-16.0, -6.3]`, S−v3.1 `-0.17 pts` `[-4.3, +4.2]`, S−L `-9.83 pts` `[-14.0, -5.7]`). |
| Learning dynamics: 5M `approx_kl` `0.028`, `clip_fraction` `0.14`, 2M–5M ante gain `+0.08/1M` (A2 `+0.27`, L `+0.20`, v3.1 `+0.05`); sampled `SellJoker` at 5M S s1 `0.0115`, v3.1 s1 `0.0101`, A2 s1 `0.0096` | **CONFIRMED** | Exact match for Report 1's 1M bin `(4.0M, 5.0M]`. Note: in the narrower `(4.5M, 5.0M]` gate window, `approx_kl` is `0.0271/0.0290/0.0291` and `SellJoker` is S s1 `0.0110`, v3.1 s1 `0.0096`, A2 s1 `0.0118` — same conclusion. |
| Direct-path engagement: `W_latent·latent` RMS `3.74–4.62` (spread `2.76–3.12`) vs `W_direct·direct` RMS `2.71–3.03` (spread `0.86–0.93`); shuffled direct inputs change greedy choice in `34–39%` of states; direct-only `$8→$65` changes `5–10%`; whole-actor cash TV S `0.114` vs A2 `0.171`, v3.1 `0.071`; latent RMS S `2.53–2.77` vs v3.1 `2.29–2.41`, A2 `1.31–1.51` | **CONFIRMED** | Replicated on our independent balanced probe set: S `lat_rms` `2.68–3.17` (v3.1 `2.39–2.66`, A2 `1.34–1.60`); `W_latent` RMS `4.08–5.32` (spread `2.99–3.33`) vs `W_direct` RMS `2.86–3.18` (spread `0.96–1.00`); direct-only shuffle greedy change `34.4–44.0%`; direct-only cash greedy change `8.0–18.0%`; whole-actor cash TV S `0.119` vs A2 `0.169`, v3.1 `0.081`. |
| "`global[233]` matches neither formula ... so the $8 and $65 values set there may be off" | **WRONG** | On 594 live shop states, `global[233]` (`spendable_above_interest`) equals `log2(max(0, d - min(25, (d // 5) * 5)) + 1)` on **99.0%** of states (the 1.0% exceptions are negative-dollar Credit Card states clamped to 0). At `$8` (floor `$5`, excess `$3` → `log2(4)`) and `$65` (cap `$25`, excess `$40` → `log2(41)`), both analysts plugged in the **exact right values**; Report 1 had tested `d - 25` instead of `d - min(25, (d // 5) * 5)`. |
| Shop, cash, skips, buy mix, Bosses, Needle: A4–6 visits `807/898/940`, sells/v `0.017/0.227/0.286`, packs/v `0.25/0.32/0.39`, entry cash median `$40/$27/$22` (`>= $60` `25/16/11%`), skips `23–29%` (`43–49` 0-skip games), buy-mix TV `0.213` vs A2, mean joker cost `$4.39` vs A2 `$3.88`, A4 Boss loss `25.1%`, Needle all-ante `38/98 = 39%` losses (`0.66` discards) | **CONFIRMED** | Every figure matches our recomputation from `results.json` to reported precision. |
| Trust checks: manifest flags, `schedule_steps=30M`, lr `0.000255`, sha256 match, same 200 deals, 0 dead ends/masked actions; non-shop initial-weight parity left "Not checked" | **CONFIRMED** (and closed) | All verified. For the one item Report 1 left **UNCHECKED**, instantiating `V31Policy(shop_direct=True)` vs `False` at `seed=1` confirms **107 of 107 non-shop parameters start bit-for-bit identical** (only `shop_head.ctx`, `shop_head.mid`, and the new `shop_offer` differ). |

### Report 2 (`analyst_2/REPORT.md`)

| Claim | Verdict | Independent Check & Source |
|---|---|---|
| Bar 1 & Bar 2: `3.46 / 3.54 / 3.54` (mean `3.51 ± 0.05`, 0/3 >= 3.65); `145/600 = 24.2%` (deal-clustered 95% CI `20.3–28.3%`, 0 wins); paired Boss 5 diffs & sign tests; 0.5M ante/KL trajectory; entropy `-2.019`, critic EV `0.767` | **CONFIRMED** | Exact match across all copies and windows (`entropy -2.0191`, `EV 0.7674`). Reference 15M wins (A2 `37/600`, v3.1 `9/600`) also verified from `*_15040512_dev200/summary.json`. |
| Provenance & health: uninterrupted 03:27–06:32 SGT on AC power, `batt=79–80%`, peak RSS `3,679–3,722 MB`, 0 NaNs/dead ends/overflows, `ao_check PASS 6,157/263`, max hand len `15`, `784` decisions `> 8` | **CONFIRMED** | Exact match (`supervisor.log` lines 16–29, `heartbeats.tsv` 37 S rows, `rss_samples.tsv` `3722.5 / 3679.1 / 3705.8 MB`, `curve_v3_1S_5M.log`). Minor clarification: `median 464 steps/s (300–505)` comes from the 37 heartbeat `@` snapshots; full SB3 log `fps` has median `441` (`321–1367`). |
| Mechanistic decomposition: `shop_head["ctx"]` `latent` `dyn_std 2.91` vs A2 `0.72` (4.0x); `global 0.25` (1.0x), dollar cols `0.107` vs `0.105`, `joker 0.50` vs `0.48`, `held_emb 0.56` vs `0.28` (2.0x), `offer_pool 0.24` vs `0.22`; `shop_ctx` std `5.49–6.62` (v3.1 `3.98–4.18`, L `1.66–2.16`, A2 `3.34–3.60`); `shop_head` sat `80.4%` vs v3.1 `69.8%`, A2 `68.3%`, L `39.6%` | **CONFIRMED** | Strongly replicated on our independent probe set: S `latent dyn_std` `2.99–3.33` vs A2 `0.67–0.83` (4.2x), `global` `0.28–0.30` vs `0.28–0.30` (1.0x), `joker` `0.53–0.55` vs `0.48–0.55`, `held_emb` `0.58–0.61` vs `0.27–0.29` (2.1x); layer-1 `sat1`: S `80.7–86.5%` (mean `83.0%`), v3.1 `70.4–76.5%` (`73.4%`), A2 `71.5–71.6%` (`71.5%`), L `33.9–49.9%` (`39.5%`). |
| Counterfactuals: cash `$8→$65` `Δ(RR-NR)` S `+0.32` vs A2 `+1.35`, L `+0.40`, v3.1 `+0.17`; skip-tag `Δ(Poly-Juggle)` A2 `+10.72` vs L `+2.15`, S `+1.35`, v3.1 `+0.76` | **CONFIRMED** | Same ordering and magnitudes on our independent probe set: cash `Δ(RR-NR)` S `+0.20` (`+0.03/+0.32/+0.25`) vs A2 `+1.03`, L `+0.38` (`+0.14/+0.86/+0.13`), v3.1 `+0.13`; skip `Δ` (s1 spot check) A2 `+10.89`, L `+2.04`, S `+1.44`, v3.1 `+0.17`. |
| Joker-key valuation counterfactual (`jGap <= 0`, pair acc `27–53%` across all 4 arms at 5M) | **UNCHECKED** | Did not re-run the 16-joker sweep; qualitatively consistent with all four arms buying the same early flat +Mult jokers (`abstract`, `gros_michel`, `banner`, `misprint`, `raised_fist`). |
| Shop, spending, skips, hand play, bosses: all-ante sells/v `0.131` (s1 `0.008`), A4–6 sells/v `0.184`, mid-blind sells `154` (v3.1 `394`), boosters `3.91/g` (v3.1 `5.79`, L `5.60`, A2 `5.08`), Buy&Use Planets `1.38/g`, A4–6 spend `$5.47/v`, A5+ xMult `0.45` (v3.1 `0.28`), editions `337`, tag entropy `H = 3.16`, A1 Two Pair `27.5–34.0%`, Banner/Summit discards, A4–7 Needle `28/40 = 70%`, Mouth `28/48 = 58%` | **CONFIRMED** | Every figure matches our recomputation (`A2` boosters `5.08/g`, printed as `5.09` from `3.69/5.42/6.15` rounded copy means). |
| Cash-bracket rerolls (`<$15 → $60+`): A2 `0.28→1.02`, L `0.19→0.72`, S `0.27→0.41→0.56→0.55→0.46` | **WRONG (minor, `<$15` bin only)** | `02_behavior_analysis.py` set `CASH_BINS` lower bound to `0`, silently dropping negative-dollar Credit Card visits (`60` in A2, `29` in S, `23` in L, `11` in v3.1). True `<$15` rates are **A2 `0.27`**, **L `0.18`**, **S `0.26`** (off by 0.01). All higher bins (`$15–29` through `$60+`, including S's drop to `0.46` at `$60+` in every copy) are **CONFIRMED** exact. |

---

## 2. Comparison of Report 1 and Report 2

### Where They Agree (one line each)
- Both independently fail S on Bar 1 (`3.46 / 3.54 / 3.54`, 0/3 >= 3.65) and Bar 2 (`145/600 = 24.2%`, 0 wins), matching `gate_5m_v3_1S.txt`.
- Both show S matches plain v3.1 on paired deals (`-0.2 pts` on Ante 5 Boss) and trails A2 (`-11.2 pts`) and Arm L (`-9.8 pts`).
- Both confirm S's training ante stalls after 2M with unchanged high `approx_kl` (`~0.028`), high `clip_fraction` (`~0.14`), and an actor latent slightly larger than v3.1's (`RMS ~2.7` vs `2.4`).
- Both find no implementation bug: `shop_direct` weights trained cleanly, yet shop selling still collapsed in `S s1`, cash hoarding stayed high, and booster opening fell to the lowest of all four arms.
- Both note "0-skip collapse" is absent in S (and L) and that A2 has not yet developed 30M Needle discard discipline at 5M.
- Both confirm the run and evaluation are trustworthy and recommend **dropping S alone**, reserving `L+S` only as a conditional follow-up *after* L's 15M evaluation.

### Where They Disagree (and What the Data Support)
1. **Why `shop_direct` failed inside the network:** Report 1 measured that S's direct path changes 34–39% of greedy choices when shuffled (a genuine strength Report 2 did not run) and stopped at "direct cash response is weak (`5–10%`) and shop habits stayed within copy noise." Report 2 went further, measuring block-level `dyn_std` against A2 and `tanh` saturation, showing that `W_direct` trained to A2's scale but was drowned out by a 4x larger latent and **80.4% `shop_head` saturation**. **Data support Report 2's deeper diagnosis**, which cleanly explains *why* Report 1's direct-path cash sensitivity was so weak (`5–10%`) despite healthy direct weights.
2. **Cash hoarding at Ante 4–6 (`$30` median, `17% >= $60`):** Report 1 dismissed cash level as non-separating because Arm L also holds `$29–32` median (`16% >= $60`) and passed. Report 2 stratified rerolls by cash and summed shop spend, showing L scales rerolls monotonically (`0.18 → 0.72` at `$60+`) and spends `$6.81/visit` (`5.60` boosters/game), whereas **S's rerolls drop at `$60+` in every copy (`0.46/visit`)** and its spend falls to `$5.47/visit` (`3.91` boosters/game). **Data support Report 2**: S's hoarding is tied to passive under-spending, unlike L's.
3. **Bar 2 confidence interval:** Report 1 reported a Wilson 95% CI (`20.9–27.7%`), treating 600 games as independent; Report 2 used a deal-clustered bootstrap (`20.3–28.3%`), accounting for the 3 copies sharing the same 200 deals. **Data/statistics support Report 2's interval** (both stay well below 30%).
4. **The Needle at 5M:** Report 1 reported all-ante encounters (`38/98 = 39%` deaths vs A2 `28/95 = 29%`, within sampling error) and concluded Needle is not a 5M failure sign. Report 2 reported Ante 4–7 (`28/40 = 70%` vs A2 `19/40 = 48%`, L `54%`, v3.1 `59%`) and listed Needle/Mouth deaths as remaining failure signs. **Data support Report 1's cautious reading**: both statistics are accurate, but S actually discards *more* than A2 and L on A4–6 Needle (`1.24` vs `0.51`/`0.57`), so its higher A4–7 Needle and Mouth mortality reflects weaker A4–6 boards (overall A4 Boss loss `25.1%` vs A2/L `15.4%`), not a Needle-specific play flaw.
5. **Run pause:** Report 1 did not verify the brief's pause note; Report 2 checked `supervisor.log` and verified that **Arm L** was the arm that paused 17:57–00:31 SGT while **Arm S ran uninterrupted** 03:27–06:32 SGT. **Data support Report 2.**

---

## 3. What Both Reports Missed

1. **Arm L has a hidden layer-2 (`shop_head["mid"]`) saturation and cash-blindness split across copies.**
   Neither report checked layer 2 of `shop_head` (`h2 = tanh(mid(h1))`), and Report 1 did not probe L's internals. On our independent 250-state shop probe:

   | Arm / Copy | `sat1` (`h1`) | `sat2` (`mid`) | Cash `$8→$65` TV | Cash `Δ(RR-NR)` | A4–6 Shop Sells/v | Ante 5 Boss |
   |---|---:|---:|---:|---:|---:|---:|
   | A2 s1 / s2 / s3 | 71.5 / 71.6 / 71.5% | **0.1 / 0.1 / 0.0%** | 0.154 / 0.213 / 0.141 | +1.09 / +1.02 / +0.97 | 0.160 / 0.429 / 0.251 | 28.5 / 39.0 / 38.5% |
   | v3.1 s1 / s2 / s3 | 70.4 / 73.2 / 76.5% | 8.8 / 2.8 / 6.0% | 0.057 / 0.077 / 0.109 | +0.03 / +0.13 / +0.22 | 0.001 / 0.146 / 0.265 | 26.0 / 28.5 / 18.5% |
   | **L s1** | 34.8% | **35.5%** | **0.044** | **+0.14** | **0.002** | 34.5% |
   | **L s2** | 49.9% | **0.3%** | **0.144** | **+0.86** | **0.530** | **44.0%** |
   | **L s3** | 33.9% | **19.3%** | **0.054** | **+0.13** | **0.001** | 23.5% |
   | S s1 / s2 / s3 | **81.9 / 80.7 / 86.5%** | 1.0 / 2.3 / 0.3% | 0.077 / 0.158 / 0.123 | +0.03 / +0.32 / +0.25 | 0.017 / 0.227 / 0.286 | 18.0 / 26.5 / 28.0% |

   In `v3_1L_s1` across checkpoints (`1M → 2M → 3M → 4M → 5M`), `sat2` climbs steadily (`0.5% → 4.0% → 15.3% → 20.3% → 30.2%`). Arm L solved the trunk latent blow-up and lifted 5M learning to A2's level, **yet 2 of 3 L copies still show a real shop-head weakness** (weak cash sensitivity, ~0 selling, rising layer-2 saturation), while the one copy that avoided it (`L s2`) beat **44.0%** of Ante 5 Bosses—the best of all 12 copies. This is direct evidence *from L itself* to monitor L's shop closely at 15M.

2. **The 2M→3M saturation cliff and constructive latent–direct correlation in S.**
   Neither report inspected S's `1M–5M` checkpoints, nor explained why S's `shop_ctx` std jumped to `6.0–7.5` (well above `sqrt(4.1² + 2.9²) ≈ 5.0`). Both `W_latent·latent` and `W_direct·direct` are **positively correlated (`+0.49 to +0.55` in S; `+0.51 to +0.57` in A2)**—they encode overlapping summaries and add constructively. In `v3_1S_s1`, the blow-up hits right at 2M→3M (the exact point where S stalls and L pulls away):
   - `1M`: `lat_raw 1.61`, `ctx_std 3.03`, `sat1 59.4%`
   - `2M`: `lat_raw 1.73`, `ctx_std 3.58`, `sat1 62.9%`
   - `3M`: `lat_raw 2.43`, `ctx_std 4.76`, `sat1 74.8%`
   - `4M–5M`: `lat_raw 2.55 → 2.81`, `ctx_std 5.52 → 6.15`, `sat1 79.0%` (up to `86.5%` in `s3`).
   In A2, `latent` stays small (`lat_rms 1.1–1.4`), so the same `+0.55` correlation lands at a healthy `ctx_std 3.5–3.9` (`sat1 71%`, `sat2 0.1%`).

3. **Which boosters S stopped opening—and ruling out `key_emb` sharing as a bug.**
   Neither report broke down S's 32% booster drop by pack type (`summary.json` `mechanics_per_game`). Buffoon packs barely changed (`1.77/g` vs A2 `1.70`, L `1.94`), whereas **Celestial packs plunged 46% vs L (`1.34` vs `2.50`, v3.1 `2.23`)** and Arcana/Standard fell ~45% (`0.37/0.35` vs v3.1 `0.68/0.70`), alongside Buy&Use Planets (`1.38` vs `1.83–1.99`). In training logs, S actually opened the *most* boosters at 2M (`actions/OpenBooster = 0.0501` vs L `0.0488`, v3.1 `0.0464`, A2 `0.0412`) before collapsing to `0.0413` at 4M as saturation took hold—starving hand-level scaling by Ante 4 (where S's Boss loss is worst at `25.1%`). Meanwhile, sharing `pi_features_extractor.key_emb` (width 32 vs A2's private width 8) did **not** cause embedding drift: `key_emb` RMS stays flat at `1.006–1.007` across 1M–5M in both S and L.

4. **Scale detail for any future L+S run.**
   Because `V31Policy` uses `KEY_EMB = 32` (4x A2's `8`), S's `held_emb` block has **2x A2's dynamic scale** (`0.58–0.61` vs `0.27–0.29`). That did not break S (the latent was 5x larger still), and under `latent_norm=True` (`L`), `W_latent` (`1.7–2.2`) + `W_direct` (`~2.9`) should stay close to A2's `ctx_std ~3.5–3.9` rather than S's `6.0–7.5`—a useful sanity check if `L+S` is ever built and tested later.

---

## 4. Verdict, Tonight's Decision, and Report Ranking

### 5M Gate Verdict
- **Bar 1 (training ante >= 3.65 in >= 2/3 copies, `(4.5M, 5.0M]`):** **FAIL** — `3.46 / 3.54 / 3.54` (mean `3.51 ± 0.05`; **0 of 3 copies** pass; best copy 0.11 below bar, ~5 SE outside window noise).
- **Bar 2 (Ante 5 Boss beaten >= 30% of 600 curve games):** **FAIL** — `145/600 = 24.2%` (copies `18.0% / 26.5% / 28.0%`; deal-clustered 95% CI `20.3–28.3%`, Wilson `20.9–27.7%`; 0 wins; **-5.8 pts** below bar).
- **Overall Gate:** **FAIL.**

### What Arm S Shows About v3.1's Flaw
Paired with Arm L's clean pass (`3.86` ante, `34.0%` Ante 5 Boss), Arm S rules out "missing direct shop context alone" as the cause of v3.1's 2M–5M stall. **Unchecked actor-latent growth (fixed by Arm L) was the primary 2M–5M blocker.** Adding direct shop context without bounding the latent actually worsened `shop_head` layer-1 saturation (`81–87%`) as the growing latent constructively drowned out the direct cash/shop signals. Crucially, however, S did **not** test `shop_direct` inside a bounded-latent network—so it leaves open whether `shop_direct` helps *once* `latent_norm` is on.

### Recommendation for the Owner Tonight: Arm L Alone to 15M (vs L+S Combined or Other)
**Recommendation: Drop Arm S, and run Arm L alone to 15M tonight. Do NOT run L+S combined tonight.**

Reasons from S's (and L's) data:
1. **Follows the pre-registered plan and keeps the 15M verdict clean.** `hypothesis.md` specifies continuing a passing single-change arm (`L`) to 15M (bar: `>= 30/600` wins; A2 had `37`, v3.1 had `9`). Switching to `L+S` tonight throws away the clean single-change 15M readout for `L` and burns ~3 hours re-running 0–5M from scratch instead of resuming `L` directly from its 5M checkpoints.
2. **S gives zero positive outcome evidence at 5M and shows real downside signals.** S matched plain v3.1 (`-0.2 pts`), opened 32% fewer boosters (46% fewer Celestial packs), had the worst Ante 4 Boss loss rate (`25.1%`), and dropped rerolls at `$60+`. Adding an unvalidated, failing flag to tonight's 15M run risks hurting `L` without even a 5M check that `L+S` passes.
3. **Keep `L+S` in reserve as a targeted *next* test if L earns it at 15M.** Our layer-2 probe shows L's `s1`/`s3` still have weak cash response (`+0.13/+0.14`), ~0 shop sells, and `19–36%` layer-2 saturation, while `L s2` reached `44%` Ante 5 Boss clears. If Arm L clears (or approaches) 30/600 wins at 15M while still showing shop-economy lag vs A2, a 5M `L+S` gate test becomes well-motivated. If L fails far short of 30 wins at 15M, the project can cleanly return its compute budget to A2 without spending another night on v3.1.

### Ranking of the Two Reports' Recommendations
1. **#1 — Report 2:** Same sound recommendation (drop S alone; hold `L+S` as a conditional follow-up only after L's 15M result), supported by a clearly stronger mechanistic diagnosis (`80.4%` saturation, block-wise `dyn_std` against A2, cash-stratified rerolls, spending breakdown, deal-clustered bootstrap CI, and verified uninterrupted AC execution).
2. **#2 — Report 1:** Also reaches the right recommendation (Option A drop S, Option D revisit shop only after L's 15M point) and contributes valuable checks Report 2 omitted (direct-path-only shuffle and cash isolation, buy-mix copy noise floor, disciplined caution on 5M Needle stats). Ranked second because it missed the `tanh` saturation mechanism, omitted L from internal probes, missed S's `$60+` reroll drop and spending gap, used an unclustered Wilson CI on paired deals, and mis-checked `global[233]`.
