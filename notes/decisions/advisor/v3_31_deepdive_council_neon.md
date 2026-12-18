# Council Review: Why v3.1 Failed, and What Next (16 Dec 2026)

*Independent review of `OPUS_REPORT.md` (with its `training/`, `behaviour/`, and `code/` tracks) and `neon/REPORT.md` (with its scripts). Every disagreement and key claim was checked directly against the code, logs, `results.json`, and small 2-core checkpoint probes.*

## Verdict

- **Keep A2 (`V3Policy`, 13.6% wins, ~735 steps/s) as the active champion**, per [hypothesis.md:38](/Users/garfield007/.t3/worktrees/balatro_rl/v3.1-build-55f8aa3092516fb0/notes/decisions/v3/v31/hypothesis.md:38). Do **not** extend v3.1.
- **Reject Opus's Option B (LR ×0.33 resume from 5M).** It requires editing the trainer (`train_ppo_baseline.py` rejects LR/schedule changes on `--resume`), tests a broken architecture we would never ship, and is redundant: our probes below already answer Opus's N1, N2, and N3 checks.
- **If the owner wants one clean verdict on entity networks before locking A2 for January, run a trimmed `v3.1b` ONCE (4 verified fixes only — smaller than Neon's 7, plus a discard-menu summary Neon missed) with a hard 1-night 15M gate (~8–9h).** Stop after Night 1 and lock A2 if 15M wins are `< 30/600` (vs A2's `37/600`) or `approx_kl > 0.020`.
- **Defer two-step Tarot targeting.** A2 opens only `0.135` Arcana packs/game and uses/picks targeting Tarots only `0.19`/game; it is not the bottleneck right now.

---

## 1. Agreements, Disagreements, and What the Evidence Supports

### Where both reports agree (all verified)
- **No code or simulator bug:** `hand_refs`, masking, optimizer coverage, actor/critic isolation, and `ao_check` are clean. The critic is healthy (`explained_variance` matches or beats A2 in every phase). Early 0–600k lag (~50–100k steps) and pauses did not cause the loss.
- **Core structural flaws:** v3.1's `approx_kl` runs ~3× A2's from 2M–30M with ~80% of shop KL injected through the shared trunk; v3.1's actor latent grows 4–6× while A2's stays flat; v3.1 deleted A2's 423 direct shop skip features; v3.1's single `LayerNorm(1446)` crushes `global` (dollars, ante, boss) and `v3` (skip tags) by ~3.4×; per-copy habits (s1 selling, s2 skipping) lock in early; skipping alone does not explain the 10.9-point loss.

### Disagreements — resolved against the code and live probes

1. **Latent growth & `tanh` saturation (Neon #1) vs "heads 6–19× more sensitive / effective step 3×" (Opus T #1) vs "symptom only" (Opus C #3).**
   - *What we probed:* On 60 shop and 60 hand states (`s1`, 1M–30M), we compared **1% relative noise** (Opus T's `drift.py:92`, scaled by `||z||`) against a **fixed absolute nudge (`||Δz|| = 1.0`)**:
     - At 10M shop: v3.1 `||z|| = 59.1` vs A2 `9.9`. Relative 1% KL = `0.00055` vs `0.00002` (**23×**), but **fixed `||Δz|| = 1.0` KL = `0.00149` vs `0.00257`** (v3.1 is **1.7× *less* sensitive**). At 30M shop (`||z|| = 85.9` vs `10.1`), fixed `||Δz|| = 1.0` KL is `0.00216` vs `0.01424` (**6.6× *less* sensitive**). Hand play is the same (`0.00094` vs `0.00250` at 10M).
   - *Who is right:* **Neither report had the exact mechanism, and this resolves Opus's Check N2 immediately.**
     - **Opus T's "heads 6–19× more sensitive" is a measurement artifact** of multiplying noise by `||z||` (when `||z||` is 6× bigger, `(0.01 ||z||)²` is 36× bigger). Saturated `tanh` heads are *less* sensitive per unit `Δz`, exactly as math requires.
     - **Why real updates still cause 3× overall / 5× shop KL:** Removing linear `action_net` from hand play left 85% of steps passing `latent_pi` only through bounded `tanh` heads with **no output `LayerNorm`** on the `[256, 256]` trunk. Without A2's linear logit anchor, `||z||` drifted to `59–107` (vs A2's `10–18`). Under Adam (fixed per-weight step size), larger hidden activations + 2× width + upstream entity MLPs produce ~3.8× larger absolute `||Δz||` per update, and because `shop_head` gets 100% of its context from `latent_pi` (no skip connections), trunk updates hit shop choices 5× harder.
     - **On `tanh` saturation itself:** **Neon overstated gradient starvation** (inferred, unmeasured) — Opus C (`probe_grad.py`) proved total row-weight gradient norm `g_row` stays equal (`5.7–11.9` vs `7.5–13.3`) because `shop_out` weights grew to compensate. **Opus C overstated "no consequence / symptom only"** — equal gradient norm still hides a severe **capacity bottleneck** (only `7–8` of 64 shop units separate items vs `17–24` in A2, `g_ctx/g_row` rises to `5.8–7.3` vs `4.5–5.3`), and Neon's counterfactual (`probe_joker_value_and_lat.py`) caught the functional damage Opus C missed: v3.1's strong-vs-weak joker logit gap is **half A2's** (`+4.9..+9.0` vs `+13.1..+16.8`, ranking accuracy `72.9%` vs `85.9%`).
     - **Bottom line:** Unbounded latent growth + missing shop skip connections are one coupled root that created *both* the 3× effective step (Opus T) *and* the 90% `tanh` capacity collapse (Neon). Normalizing the trunk output fixes both.

2. **Did v3.1 fail at hand play (Opus B/C) or only at shop/economy/skipping (Neon)?**
   - **Evidence supports Opus B/C (with one adjustment from Neon).** Neon checked Ante 1 0-joker play and three synergy jokers (`Banner`, `Green Joker`, `Mystic Summit`) and wrongly marked hand play "Ruled out."
   - **We ran Opus's Check N1** on the saved `dev200` curves: even **A2 at 10M** (weaker overall: top Boss ante `4.39` vs v3.1 30M's `4.64`) already discards **3.4× more before The Needle** (`0.95` vs `0.28`, clearing `78.8%` vs `61.0%`; A4–5 `78.8%` vs `51.6%`). This proves v3.1 has a real **Boss/discard-context blindness** at matched strength, matching Opus C's finding that A2's trunk uses play/discard menus (changing `29–37%` of greedy hand choices, `10–12%` from discard menus alone) while v3.1 has no discard-menu summary and crushes `global`/`v3` ~3×.
   - **Neon's valid adjustment to Opus B:** Opus B stratified Boss boards only by `(n_jokers, uncommon/rare, editions)`, omitting `xMult + Polychrome` jokers (`0.74` vs `1.50`). Re-running standardization with `(n_jokers, editions, xMult+Poly)` raises the board-mix share from ~30% to ~40% (`5.4–7.5` of `16.5` pts at Ante 5; `6.8–8.9` of `20.3` pts at Ante 6), still leaving **~60%** (`9.0–11.1` and `11.4–13.6` pts) for unmeasured board strength and hand play. Both shop/build *and* late-ante Boss hand play hurt v3.1.

3. **Shop churn (Neon "2× worse" vs Opus T "same per step, just larger").**
   - **Opus T's metric is cleaner.** Neon's `net KL(5→30M) / sum of 5M KLs` (`0.46–0.57` vs A2 `0.88–1.13`) uses asymmetric forward KL, which is not a distance metric and inflates above `1.0` when A2's 30M policy sharpens. Using Opus T's bounded TV path/net ratio (`drift.py`), shop churn is only modestly worse (`3.48` vs `3.22`; `gap5/gap1` `1.55` vs `1.82`), while hand-play churn is clearly worse (`revert 0.24` vs `0.15`, `gap5/gap1` `1.50` vs `2.20`). Still, Neon's underlying observation stands: v3.1 spent more total shop KL from 5M→30M (`6.2–9.1` vs `4.7–5.5`) for less net progress.

4. **Dummy `pack_card` rows (Neon 49% energy vs Opus C "no gap").**
   - **Neon is right.** Checking `pack` phase alone under *both* Neon's and Opus C's denominators gives dummy face-down `pack_card` **`48.4%`** (direct) and **`55.2%`** (sum-normalized) of v3.1's first-layer trunk energy (vs `0.9%` in A2). Opus C missed this because `probe_terms.py:207` mixed all 4 phases together.

---

## 2. Wrong, Unsupported, or Overstated Claims

| Report & location | Claim | Why it is wrong / overstated (checked evidence) |
|---|---|---|
| [OPUS_REPORT.md:45-47, 100](/Users/garfield007/.t3/worktrees/balatro_rl/v3.1-build-55f8aa3092516fb0/notes/decisions/v3/v31/deep_dive/OPUS_REPORT.md:45-47) (`training/README.md:327`) | Heads become "6–19 times as sensitive" to the latent. | **Artifact of `drift.py:92` scaling noise to `1% * ||z||`.** At fixed `||Δz|| = 1.0`, v3.1's heads are **1.7×–6.6× less sensitive** than A2's (10M–30M). |
| [OPUS_REPORT.md:72-75](/Users/garfield007/.t3/worktrees/balatro_rl/v3.1-build-55f8aa3092516fb0/notes/decisions/v3/v31/deep_dive/OPUS_REPORT.md:72-75) (`code/README.md:41-47, 232-242`) | Saturation has "no consequence found / symptom only." | **Overstated.** Equal total `g_row` norm hides collapse to `7–8/64` discriminating units and half A2's joker-ranking contrast (`probe_joker_value_and_lat.py`). |
| [code/README.md:111-113](/Users/garfield007/.t3/worktrees/balatro_rl/v3.1-build-55f8aa3092516fb0/notes/decisions/v3/v31/deep_dive/code/README.md:111-113) | `pack_card` dummy rows are "same for both, no gap." | **Wrong.** Entity MLP + `LayerNorm(64)` + pool inflates dummy `pack_card` to **48–55%** of pack-phase energy in v3.1 vs `0.9%` in A2. |
| [OPUS_REPORT.md:65, 102](/Users/garfield007/.t3/worktrees/balatro_rl/v3.1-build-55f8aa3092516fb0/notes/decisions/v3/v31/deep_dive/OPUS_REPORT.md:65) (`behaviour/README.md:37, 147`) | s1 sells `0.07` jokers/game/ante in Antes 4–6. | **Misleading mix.** `behaviour.py:218, 286` pooled shop `events` with in-blind `hand_events`. In Ante 4–6 *shops*, s1 had **1 sell in 5,300 visits**, while selling **138 jokers mid-blind** (all 3 v3.1 copies sell mid-blind `5×–15×` more than A2: `154–182` vs `10–39`). |
| [OPUS_REPORT.md:164](/Users/garfield007/.t3/worktrees/balatro_rl/v3.1-build-55f8aa3092516fb0/notes/decisions/v3/v31/deep_dive/OPUS_REPORT.md:164) | Option B: resume 5M checkpoints at LR ×0.33 (implies ready to run). | **Blocked by trainer.** [train_ppo_baseline.py:610](/Users/garfield007/.t3/worktrees/balatro_rl/v3.1-build-55f8aa3092516fb0/scripts/train_ppo_baseline.py:610) refuses `--resume-lr` on `--policy v31`, and lines `1015–1016` refuse any schedule change on `--resume`. |
| [neon/REPORT.md:14, 101-111, 231](/Users/garfield007/.t3/worktrees/balatro_rl/v3.1-build-55f8aa3092516fb0/notes/decisions/v3/v31/deep_dive/neon/REPORT.md:14) | "v3.1 did not fail at playing poker hands... Hand play Ruled out." | **Wrong.** Missed Needle (`0.25` vs `1.34` discards, 99% unused at death), Serpent (`2.04` vs `0.92`), Check N1 (A2 10M already `0.95` Needle discards), and ~60% Boss gap remaining even after xMult control. |
| [neon/REPORT.md:148-149](/Users/garfield007/.t3/worktrees/balatro_rl/v3.1-build-55f8aa3092516fb0/notes/decisions/v3/v31/deep_dive/neon/REPORT.md:148-149) | Row-signal gradient starvation (`1 - tanh² ≈ 0`) and 6 unsaturated units "jolting" logits. | **Unmeasured & imprecise.** Total `g_row` norm matches A2 (`probe_grad.py`), and fixed-`Δz` head sensitivity is *lower* in v3.1. The real issues are large `||Δz||` and low active unit count. |
| [neon/REPORT.md:119, 170-172, 231](/Users/garfield007/.t3/worktrees/balatro_rl/v3.1-build-55f8aa3092516fb0/notes/decisions/v3/v31/deep_dive/neon/REPORT.md:119) | `s1` "0.00 sells"; "2× directional efficiency"; `>8`-card `3.67% vs 2.54%`. | **Imprecise.** Exact shop sells = `1/5,300` (and missed 138 mid-blind sells); KL `net/sum` is inflated by non-metricity; `>8`-card differs from `row.hand_size_over_8` (`2.6% vs 2.7%` in 265 games vs `mech.hand_over_8` 327 games). |

---

## 3. Ranked Explanation of the Failure

1. **Unbounded trunk latent + removed shop skip connections (Confidence: 85–90%, Primary).** Removing linear `action_net` from hand play and widening the unnormalized trunk to `[256, 256]` let `||latent_pi||` grow 4–8× (`59–107` vs `10–18`). That simultaneously caused: (a) ~3.8× larger `||Δz||` per Adam update, producing **3× overall and 5× shop KL** (~80% injected from the trunk because `shop_head` lost A2's 423 direct skip features), and (b) `ctx(z)` (`std 12–15`) swamping `inp(x)` (`0.7–0.9`), shrinking `shop_head` to `7–8/64` active units, halving joker-ranking contrast, and causing cash blindness (`+0.14..+3.82` vs A2's `+7.4..+9.6` on `$8→$65`).
2. **Global `LayerNorm(1446)` over unscaled entity sums + dummy `pack_card` flood (Confidence: 80%, Co-Primary from step 0).** Entity sums inflate pre-LN std `3.4–4.5×`, shrinking `global` (`12.3%` vs `36.4%` in shop) and `v3` skip tags (`0.1%` vs `0.6%` in blind select) from step 0 — explaining why v3.1 already trailed A2 on Ante 5 clears (`24.3%` vs `35.3%`) at 5M before saturation peaked. Dummy face-down `pack_card` consumes `48–55%` of pack-phase first-layer energy.
3. **Missing menu context (especially discard menus) + weak Boss/hands-left reading in hand play (Confidence: 70%, Contributing).** A2's trunk uses play/discard menus (`29–37%` of greedy choices); v3.1 has no discard-menu summary and reads `global`/`v3` 2.6–3× weakly. Confirmed by Check N1: even weaker A2 10M already discards 3.4× more before The Needle (`0.95` vs `0.28`), and ~60% of the Ante 5–6 Boss gap holds at matched `(jokers, editions, xMult+Poly)`.
4. **Early per-copy habit lock-in (Confidence: 60%, Amplifier/Symptom of #1–#3).** s1 collapsed to `1` shop sell in 5,300 Ante 4–6 visits (while selling 154 mid-blind), s2 never skipped, s3 under-rerolled. Explains copy spread (`13 / 36 / 31`), not the recipe collapse.
5. **Shared 32-dim `key_emb` and slow step-0 hand-head init (Confidence: 30%, Minor).** Freezing `key_emb` did not reduce KL; step-0 lag closed by ~700k.

---

## 4. What Next (MacBook Costs, Stop Rule, Fighting Scope Creep)

### Evaluation of the options
- **Opus Option B (5M resume at LR ×0.33):** **Drop.** Needs a trainer code change + review, tests a broken network we won't ship, and a null result is confounded by habits set before 5M. N1–N3 are already done.
- **Staying on A2 (`V3Policy`, 13.6%):** **Strong default.** Nearly 2× faster (`~735` vs `~360–390` steps/s → **~1.3 nights** for 3×30M, **~1 night** for +20M), still rising at 30M (`84→94/600` wins from 25M→30M), and follows `hypothesis.md`.
- **Two-step Tarot targeting:** **Defer.** Our Check N3 on A2's 3,000 games found only `405` Arcana packs opened (`0.135`/game) and `560` targeting Tarots picked/used (`0.19`/game; `228` sold). Build/test it only *after* the base architecture and late-ante economy are stronger, on whichever base wins.
- **Neon's `v3.1b` (retry entity net once):** Worth **one** lean shot *only* if trimmed from Neon's 7 changes to the **4 verified glue fixes** (dropping speculative `tanh → LN+SiLU` head rewrites and separate `shop_key_emb`, while **adding** the discard-menu summary Neon missed).

### Recommendation (owner chooses between two clean paths)

- **Recommended — One lean, strictly gated `v3.1b` retry (1 night gate, max 2 nights), keeping A2 as champion:**
  - *Exact 4 changes to `V31Policy` (bundling justified only because all 4 are verified glue bugs; testing 1-by-1 would cost 4–8 nights):*
    1. **Trunk `[128, 128]` + output `LayerNorm(128)`** on `policy_net` and `value_net` (stops latent explosion & 3× KL, matches A2 speed; keep existing `tanh` heads).
    2. **Direct shop skip connections** into `shop_head`: `[latent, raw global, pooled_joker, pooled_consumable, pooled_shop_item]`.
    3. **Per-block input `LayerNorm`** (normalize `[global, v3, hand_summary, entity_counts]` separately from entity sets; change `sum` to `mean` in pooling; drop dummy `pack_card` from trunk).
    4. **Pooled menu summary** (~10 scalars: max & mean of the 5 menu channels over legal play/discard slots) appended to flat trunk input, plus the behavior-neutral `encode("hand_card")` reuse speedup.
  - *Cost & gates (1 MacBook, ~480–550 steps/s est. at `[128, 128]`):*
    - **Daytime pre-flight (~25 min, 1 copy × 1M steps, after 1-round review):** must show `approx_kl` in `0.010–0.018`, `lat_rms ≈ 1.0`, `shop` saturation `< 70%`, and `global`/`v3` energy shares near A2. Abort before Night 1 if `approx_kl > 0.022`.
    - **Night 1 (3 copies × 15M steps, ~8–9h = 1 night) + 200-deal dev curve (~2 min):** **HARD STOP** if wins `< 30/600` (`5.0%`, vs A2's `37/600` at 15M), OR mean `approx_kl > 0.020` (5–15M), OR any copy collapses (`< 5/200` wins, `0` skips, or `< 0.05` shop sells/visit). If stopped, **lock A2 for January** and move to A2 scaling / Week 5 late-ante starts.
    - **Night 2 (to 30M, 2 nights total)** only if Night 1 passes; promote over A2 only under `hypothesis.md` (`≥ 498/3,000` wins and ≥ 2/3 copies above A2).
- **Fast alternative (zero code risk):** Skip `v3.1b`, lock A2 immediately per `hypothesis.md`, and spend the next 1–2 nights pushing A2 directly (50M extension or Week 5 late-ante starts). This is the better choice if the owner prioritizes reaching 20–30% quickly over testing whether entity networks can beat A2.

---

## 5. What Could Mislead the Owner in the Deep Dive

1. **The "blinds beaten" illusion:** v3.1 `s2` has the *highest* mean blinds beaten of all 6 models (`15.48`) while winning a quarter as often (`36` vs `126–149`), because skipped blinds aren't counted as beaten. Always judge runs with different skip rates by **wins** and **top Boss ante** (adopt Opus Section 6's rule: run 5M/10M/15M curve checks *during* multi-night runs so a 4–5M stall is caught in time). Also note launch log row B15 swapped A2 s1/s3 (`files: s1 133, s2 149, s3 126`).
2. **"Heads 6–19× more sensitive" (Opus):** Reads as if `tanh` amplified noise; in reality `||z||` grew and inflated a relative-noise probe.
3. **"Hand play ruled out" (Neon):** Would lead to shipping a `v3.1b` that still lacks discard-menu context and still dies to The Needle.
4. **"s1 sells 0.07/game" (Opus) vs "0.00 sells/visit" (Neon):** Looks contradictory only because Opus merged shop and mid-blind sells (`1` shop sell in 5,300 Ante 4–6 visits vs `138` mid-blind sells).
5. **"Still improving at 30M" (Opus B):** True descriptively, but must not tempt extending broken v3.1 — at `lr = 3e-5` with 90%-saturated heads and locked-in habits, more steps will waste nights.
