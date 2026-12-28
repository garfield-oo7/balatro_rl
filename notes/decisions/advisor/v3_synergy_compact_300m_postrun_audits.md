# Parallel Independent Read-Only Post-Run Raw-Artifact Audits: `v3_synergy_compact_300m` (`3 × 300M`) — Claude Opus 5.6 (A & B) + GPT-6.3 Astra

- **Reviewers:** Three separate fresh read-only auditors running in parallel:
  - **Auditor A:** Claude Opus 5.6 (`claudeAgent`, `effort: "high"`)
  - **Auditor B:** Claude Opus 5.6 (`claudeAgent`, `effort: "high"`)
  - **Auditor C:** GPT-6.3 Astra (`codex`, `reasoningEffort: "high"`)
- **Audited Commit:** `0db46bbcb460ddc5d19a77eadab9bbc3b428f6ab` (branch `v3-synergy-compact-300m`)
- **Date:** 28 Dec 2026
- **Reconciliation Status:** All three independent audits reproduced 100% of the milestone win rates, Wilson CIs, copy SDs, paired/Welch CIs & p-values, all 600 frozen probe games, all TensorBoard telemetry, all 12 model SHA-256 hashes, `ao_check`, `.VALID` certificates (`150M`/`200M`/`250M` present, `300M` absent), disk sizes, strict `V3_CONF_1`/`V3_CONF_2` isolation, and all H1/H2/H3 outcomes + recommendation against promotion. All factual, disclosure, and wording items identified across the three audits were reconciled in `notes/decisions/v3/synergy_compact_300m/readout.md` before merging to `origin/main`.

---

## Independent Audit A (Claude Opus 5.6)

# Auditor A: post-run raw-artifact audit of `v3_synergy_compact_300m` at `0db46bbc`

## Verdict: `RECONCILE NEEDED` (text of `readout.md` only)

Every win rate, CI, p-value and telemetry figure I recomputed matches, and so does every H1/H2/H3 outcome except the H2c label (item 8). No rerun is needed. The readout has five factual errors, several claims stronger than the evidence, and a few wording or disclosure gaps.

## Items to fix

### Factual errors

| # | Where | Readout says | Raw artifacts say |
|---|---|---|---|
| 1 | §6 Forensic 2 | Deal `1100895` "lost the Ante 8 Boss" (`56,682 / 75,000`) | It lost the Ante 8 **Big Blind** (`bl_big`, `boss: False`). The chip figures are right. |
| 2 | Takeaway | The Ante 8 shop had "`21` rerolls and `12` joker sells" | Those are whole-game totals. The $156 visit, the only Ante 8 visit long enough to hit the cap, had **11 rerolls and 2 joker sells**. §6 words this correctly. |
| 3 | §3 note | `0` Ante-1 boss mismatches across `993` and `988` shared deals | Those counts are the `s4` vs `s1` pairing, which has **4 and 3 mismatches**. In all of them `s4` skipped the Big Blind for a Boss Tag, which rerolls the boss. Without Boss Tag deals it is `0 / 989` and `0 / 985`, so engine parity holds. |
| 4 | §6 Forensic 3 | All three copies had "`0` undos" | Joker-move undos are **1 / 5 / 0** for `s4 / s5 / s6`. |
| 5 | Takeaway and §6 | `SellJoker` is "`84×` lower" | That divides by the rounded `0.05`. The raw value is `0.054`, so it is **73–82× lower** than `3.96–4.40`. |

### Overclaims

6. **Duration-scaling conclusions** (Takeaway lesson 1, §9.4).
   - "Does not break the ~48% ceiling" and "`0 pp` improvement on healthy copies" are stated as findings.
   - They rest on an INVALID panel, dropping `s4` after seeing the result, and 2 copies against 3.
   - The difference is actually **+0.45 pp** (`45.25` vs `44.80`). The full-arm Welch CI is `[-35.4, +22.2]` pp, so neither a gain nor a lack of one is established.
   - Suggested wording: "no detectable gain; inconclusive".

7. **`--jm-substep-gamma 0.997` blamed for the extra reordering** (Takeaway, §6, §9.3).
   - "Increased", "drifted" and "confirming" imply a trend, but `lost_blind_extra` goes up and down: `150M` 1.27 (`s5` 1.12), `200M` 2.88 (`s5` 3.89), `250M` 1.31 (`s5` 1.97), `300M` 3.00 (`s5` 4.41).
   - No other gamma was tested, so `0.995` is a hypothesis.

8. **H2c label** (§1). The frozen prereg says to record `INCONCLUSIVE (INVALID PANEL)`. The readout says "NOT MET (INCONCLUSIVE / INVALID PANEL)". Use the frozen label and add "descriptively below 50%".

9. **"Root cause" of `s4`** (Takeaway, §6, §9.2). This is one copy and a correlation. The timing is also wrong: selling never took off, rather than collapsing after 4–5 joker buys.
   - Training sells per game: `s4` `0.32` (0–1M), `0.11` (3–5M), `0.09` (10–15M), `0.10` (20–30M), `0.08` (95–100M), `0.06` (latest); `s5` `0.37 -> 0.85 -> 2.68 -> 3.52 -> 3.72 -> 4.00`; `s6` `0.43 -> 0.32 -> 2.37 -> 3.53 -> 4.31 -> 4.21`; `200M s1–s3` `0.30–0.47 -> 0.22–0.34 -> 0.80–2.08 -> 3.27–3.68 -> 4.27–4.43 -> 4.01–4.38`.
   - `s4`'s probability of selling with a full shop (`diag/p_sell_full_shop`) fell from `0.026` to `0.0023` by 2M steps. The other five copies recovered by about 15M.
   - The entropy coefficient was still about 92% of its starting value at 10M. That weakens the "longer entropy warmup" proposal in §9.2.
   - At `300M`, `s4` made **0 shop sells in 1,000 games**. All 54 of its sells happened outside the shop.
   - One point supports the "stuck jokers" story: 59% of `s4`'s final jokers date from Antes 1–2, against 34–37% in the other five.

### Minor wording and disclosure

10. **Power** (§8): 3-second battery blip at 01:01:00 IST during training; battery from 04:24 to 10:24 IST while stopped; neither `SIGSTOP` nor its 81% reading is in `launch_log.tsv`.
11. **Precision flags:** eval log headers record `BALATRO_AMX_FAST_SILU`, `BALATRO_AMX_FAST_TANH`, and `--fast-amx` only; `launch_log.tsv` has no AMX flags column (omission vs prereg §3).
12. **H1a and H1b** (§1): footnote that both PASS on the INVALID `300M` panel.

All panels, comparisons, probe (all 600 games replayed), TB telemetry, manifests, hashes, `.VALID` files, disk, and confirmation isolation reproduced.

---

## Independent Audit B (Claude Opus 5.6)

# Auditor B: post-run audit of `v3_synergy_compact_300m` at `0db46bbc`

**Verdict: `RECONCILE NEEDED`.** This is a prose and disclosure fix only. Every H1/H2/H3 verdict stands, and every headline, comparison, probe, telemetry, hash and disk number I recomputed from raw matches.

### Items to fix

1. **Forensic 2 names the wrong blind:** Deal `1100895` lost the Ante 8 **Big Blind** (`bl_big`, 56,682 / 75,000), not Boss.
2. **Takeaway misattributes whole-game counts to one shop:** 21 rerolls and 12 joker sells are game totals; the $156 shop had 11 rerolls and 2 sells.
3. **§3 boss-parity claim:** `s4` vs `s1` has 4 / 993 (compact 200M) and 3 / 988 (`ent100_200m`) Boss Tag rerolls; excluding Boss Tag deals gives 0 / 989 and 0 / 985.
4. **"`0` undos" in Forensic 3 is wrong:** Joker-move undos at 300M are 1 (`s4`), 5 (`s5`), 0 (`s6`).
5. **"84×" is a rounding artefact:** raw `s4` rate is 0.054/g; 5 healthy copies average ~78× that (range 73–82×).
6. **`s4` story needs rewriting:** selling never emerged (0.15/g in first 10M, <= 0.12 after; `s5`/`s6` reached ~3.5 by 20–30M); `s4` filled slots more slowly (2.49 entering Ante 2 vs 3.12–3.26, 4.46 at Ante 4 vs 4.81–5.03); call it leading hypothesis, not root cause; trajectory rose 17.10% -> 24.10%.
7. **"`AC Power` throughout" is false:** `pmset -g log` shows a 3s battery blip at 01:01:00–01:01:03 during active training, plus battery during SIGSTOP pause (04:24–10:18/10:37).
8. **`launch_log.tsv` gaps:** no `SIGSTOP` row; missing `BALATRO_AMX_FAST_*` flags (logged in eval headers only).
9. **`--jm-substep-gamma 0.997` overclaimed:** `ent100_300m` pooled 0.31 at 300M with the same 0.997, and this run oscillated (1.27, 2.88, 1.31, 3.00); call 0.995 a hypothesis.
10. **Duration-scaling overclaimed:** H2b is INCONCLUSIVE (Welch CI ±29 pp), healthy-copy delta is +0.45 pp (paired CI [-1.87, +2.77]), and within-run 200M -> 300M gained +5.5 / +8.2 / +7.2 pp (paired copy t = 8.84, df = 2, p ≈ 0.013, post hoc). Say "no evidence that 300M beats 200M".

All panels, comparisons, 600-game probe replay, TB telemetry, manifests, hashes, `.VALID` files, disk, and confirmation isolation reproduced.

---

## Independent Audit C (GPT-6.3 Astra)

# Independent audit of `v3_synergy_compact_300m` (GPT-6.3 Astra, `codex`, `reasoningEffort: "high"`)

**Verdict: `RECONCILE NEEDED`.** The raw results support the hypothesis verdicts and the recommendation against promotion. Every panel statistic, statistical comparison, 600-game probe replay, TB metric, 12 model hashes, `.VALID` file, disk measurement, and confirmation-isolation check reproduced.

### Corrections required

1. **Wrong terminal blind (§6 Forensic 2):** `s6` deal `1100895` lost Ante 8 **Big Blind** (`blind_index=23`, `bl_big`, `boss=False`, 56,682/75,000), after beating Ante 8 Small Blind; first Ante 8 visit entered with $156 and took 30 counted actions.
2. **Six joker-move undos occurred (§6 Forensic 3):** `s4` 1 (`1100689`), `s5` 5 (2 on `1100360`, 3 on `1100649`), `s6` 0; hand-move undos 0.
3. **Boss parity (§3):** `s4` vs `s1` has 4/993 and 3/988 Boss-Tag mismatches (`1100076`, `1100155`, `1100626`, `1100702`); pooling copies and excluding Boss-Tag rerolls gives **0/999 mismatches** against Compact 200M, `ent100_200m`, and `arm_t_200m`, and **0/1,000** vs `ent100_300m`.
4. **Sale ratio & causal claim (Takeaway & §6):** raw `s4` 0.054/g vs 5-copy mean 4.1952/g = **77.69×** (not 84×); low turnover is a diagnostic lead, not proven cause; `s4` accumulated jokers more slowly (21.3% >= 5 jokers at Ante 3 Boss vs 66.4%/51.2%; 60.1% at Ante 4 vs 93.3%/83.8%), and training sales diverged by 0–10M (`s4` 0.181 -> 0.119 vs `s5` 0.652 -> 1.746, `s6` 0.330 -> 1.149).
5. **Duration-scaling & `gamma=0.995` claims (§9):** within-run `s5` gained +8.2 pp and `s6` +7.2 pp from 200M to 300M; different seeds, stretched LR, invalid panel, and wide Welch CI prevent claiming a duration ceiling or "0 pp"; treat `gamma=0.995` as a hypothesis.
6. **Overflow counter count (§7):** name the 3 registered cumulative totals (`balatro/ref_overflow_total`, `balatro/move_ref_overflow_total`, `balatro/hand_move_ref_overflow_total`) explicitly (`shop/ref_overflow` also 0; `balatro/hand_ref_overflow_total` absent by design under `hand_cap=8`).
7. **Precision logging omission (`launch_log.tsv` vs prereg §3):** eval log headers show both AMX flags at 0 and `--fast-amx`; `launch_log.tsv` omits them — disclose the omission.
8. **Forced-exit window disclosure & power (§7–8):** list all nonzero `run/forced_exits` TB window endpoints (`s5`: 17 windows; `s6`: 22 windows) per prereg §1, note `dead_ends.jsonl` actual event steps vs TB log steps, and qualify continuous AC power / absent `SIGSTOP` row in `launch_log.tsv`.
9. **Minor:** `s6` `n_jokers_at_end` is `5.295` -> display as `5.30`; H2c should use exact frozen label **`INCONCLUSIVE (INVALID PANEL)`** with observed rate below 50% noted separately; label within-run Welch rows explicitly descriptive (repeated copies).
