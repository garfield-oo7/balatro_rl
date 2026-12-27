# Post-Run Raw-Artifact Audit: `v3_synergy_stack` (`v3_synergy_stack_v2`) — Claude Opus 5.6

- **Auditor:** Claude Opus 5.6 (`claudeAgent`, `claude-opus-5-6`, `effort: "high"`, strictly read-only)
- **Date:** 27 Dec 2026 (`10:09 SGT`)
- **Thread:** `thread:delegated-task:command%3Amcp%3A403e55a6-c79e-45c8-b337-73da72e08520%3Adelegate-task%3Av3-synergy-stack-opus56-postrun-audit-1`
- **Initial Verdict:** `NEEDS_CORRECTION` — headline win rates, paired deltas, gate verdict, and provenance all verified against raw files; 9 substantive + smaller precision corrections flagged and **all reconciled in `notes/decisions/v3/synergy_stack/readout.md` before merging to `main`**.

---

## Verified Items (Matched Raw Artifacts)
- Per-copy `200M` `V3_DEV` win rates `36.8% / 31.5% / 27.8%`, pooled `32.03%` (sd `4.52 pp`), mean blinds `14.68`.
- Milestones `100M = 22.07%` (`sd 0.68 pp`, blinds `13.93`) and `150M = 26.67%` (`sd 2.90 pp`, blinds `14.18`).
- Paired deal-level deltas vs `ent100_200m` (`-7.87 pp`, SE `1.04`, `[-9.90, -5.83]`), `arm_t_200m` (`-7.73 pp`, SE `1.02`, `[-9.73, -5.74]`), and `v3_hand_moves_fork100m` (`+5.37 pp`, SE `1.01`, `[+3.38, +7.35]`).
- Deal agreement `462 / 245 / 163 / 130`; `4,005` rescues, `243` blinds lost after rescue; Tarot `0.322/g` (`23/40` Death reorders); `0.003` joker moves/g, `0.011` hand moves/g, `0.029` lost-blind extra steps.
- Gate `G0=true`, `G1=true`, `G2=false`, `G3=false`, `FAIL`; `ao_check=0`, `panel_valid=0`, `0` eval dead ends / masked actions / truncations at `200M` (`0` move `ref_overflow`).
- `HEAD=a7c7713f` on `origin/main`, `_native` SHA `0ddf0796d20e...`, AC power logged, finished `09:58:29 SGT` (`1 h 31 min` before `11:30 AM SGT` cutoff), `launchd` unloaded, `0` live processes, `V3_CONF_1`/`V3_CONF_2` untouched.
- Launch 1 stop at `4.16M` (`s2`), `policy_net.1.weight` norm `181.2`, and detached `lse_real` root cause supported by algebra, code diff, and clean Launch 2.

## Corrections Applied to `readout.md`
1. Fixed `ent100_200m` `blinds_lost_after_rescue` baseline from `75` (Antes 6–8 subset) to **`95`** (`35 + 30 + 30`, `2.56×`), dropped "directly accounting for 5.60 pp", and added Ante 8 boss rescue losses (`52` vs `38`, `~0.47 pp`).
2. Removed "High-Confidence" / "zero fidget incentive" from `--jm-ent-move 0.0`, cited commit `4813743b` (`jm_softsign` `2.03%` collapse with `85–92%` move steps under Fix A) and `--jm-ent-move 0.015` (`36.17%`, `3/3` active copies).
3. Cited prior `v3_jm_silu_cap256` run (`26.60%` `FAIL`, `-13.30 pp`, `1/3` active, `ev 0.787` vs `0.780`) and dropped naive MLP widening as a critic fix.
4. Fixed flag wording to "`jm_move_scale = 1.0` (default when `--jm-ent-move` is omitted)".
5. Softened causal claims on `MoveJoker` starvation & shop shield (noted lack of single-variable ablations, `s1 = 36.8%` with `0.000` moves/g, `2/3` starvation in unanchored `jm_silu_200m`/`cap256`, accurate `ent100`/`arm_t` log trajectories, and exact Launch 2 `100M -> 200M` probability timeline).
6. Added Verdant Leaf caveat (`ent100` won `233` times with `10` sales; `arm_t` `1/229`) and cited `design.md` for raw logit checks.
7. Added across-copy Welch 95% CIs & p-values (`[-17.1, +1.4]`, `p=0.075` vs `ent100`; `[-18.5, +3.0]`, `p=0.093` vs `arm_t`; `[-22.3, +33.0]`, `p=0.55` vs `hm_fork100m`).
8. Reconciled smaller figures (`on_best_order` `66.09/64.13/66.84%`, pooled `65.68%`; baselines `75.06/76.59/77.17%`; Arcana `0.054`/`0.505`; `arm_t` last-5 `h_shop 0.145–0.172` & `approx_kl ~ 0.003`; Ante 6–8 boss scope; separated all-winners economy row from Vessel; `du` sizes `2.4 GB` / `19 GB`; `gate_synergy_stack.json` `null` key note; `s3` `111.3M` training dead end; `100M` `s1` forced exit; `_native` build note; `RunAtLoad` plist owner cleanup ask).
