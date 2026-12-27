# Pre-launch blocker review: `v3_synergy_compact` (3 × 200M)

**The code is approved; the pre-registration is not.** One stop rule and one gate use limits that both standing record recipes broke while training normally. The fix is text only, with no code change or rerun.

- **Reviewer:** Claude Opus 5.6, read-only, HEAD `78644765`. Only the two notes changed after the code commit `279b63c2`.
- **Safety:** no repo files changed, and I did not touch either `V3_CONF` panel.

## Blocker

**1. The sub-step limits (15% stop rule, 10% H3 training gate) would fail a healthy run (`prereg.md` §1 H3 and §4 rule 2).**

These limits are carried over from `v3_synergy_prior`, which used the two-sided prior and gamma 1.0. Its audit found no 5M mean above 8.8%. The new recipe is meant to move jokers as often as the record runs, which trained with a much higher share.

The table shows joker-move sub-step share in fixed 5M-step bins, parsed from the archived logs:

| Copy | Highest 5M mean | Bins over 10% | Bins over 15% |
| --- | --- | --- | --- |
| `ent100_200m` s1 | 18.4% | 19 of 40 | 2 |
| `ent100_200m` s2 | 13.1% | 9 of 41 | 0 |
| `ent100_200m` s3 | 18.5% | 28 of 40 | 15 |
| `arm_t_200m` s1 | 17.4% | 26 of 40 | 2 |
| `arm_t_200m` s2 | 12.6% | 8 of 41 | 0 |
| `arm_t_200m` s3 | 16.5% | 19 of 40 | 1 |

- **The record runs would have failed.** All 6 copies break the 10% gate, and 4 of 6 trip the 15% stop rule.
- **This recipe is already close.** In the 40M screen run (Lane D), combined share rose from 2.5% at 20M to 8.3–9.6% over 37–40M, with 80% of training left. The design note's "6.40%" hides that rise.
- **The rule doesn't say what to do.** "Abort / pause" doesn't say which action applies, or whether it covers one copy or all three. Stopping between saves can lose up to 50M steps per copy.

**Required fix:** the owner approves new limits before the freeze, and the rule names one action and its scope. `ent100_200m` used `< 25%` as its end-of-run gate and stopped a run at `> 50%` for 3 checks. The panel checks on `lost_blind_extra` and cap hits still catch real stalling.

## Answers to the four questions

### 1. Floor maths and gradients: pass
- PyTorch, the fused Metal path and the unfused Metal path use the same formulas for first entry, repeat brake and anchoring.
- **Gap in the committed test:** its Metal batch has **0 legal joker-move rows out of 192**, so it never tests the joker-move floor on Metal. `design.md` §4 overstates this.
- **I closed that gap** with the trained 40M weights: 106–137 joker-move rows per batch, covering below-floor, above-floor and repeat cases.
  - I used an optimizer setting that exposes gradient size, because a normal first Adam step mostly shows only its sign.
  - All four anchor combinations matched on both KL paths. The worst error was about 1.5 parts per million of the largest gradient, and prior losses agreed to 5 decimals.
- `two_sided` is bit-identical between the old and new Metal builds, in weights and prior loss, for all four anchor combinations.
- NaN handling was checked by reading only: a non-finite loss or gradient stops the run.
- My parity checks ran with Metal 4 NA off. NA evidence is the finite-value test plus the screen runs.

### 2. Struct layout and ABI: pass
- All three host structs match the shader struct: 10 four-byte fields in the same order.
- The `ctypes` types and all three Python call sites match the C signature.

### 3. Retention, flags and evaluation: pass
- **Checkpoints:** simulating the frozen command leaves only the 50M, 100M, 150M and 200M saves plus `final.zip`. The 17 GB problem will not recur.
- **Flags:** the frozen command passes `check_v3_args`. Lane D used the same recipe flags, passed the launch checks, and was scored by `v3_eval.py` as arm `V3`.
- **Panel checks:** `panel_valid.py` fits the 200M `final.zip`, and the AO rule tests pass (20 of 20). I found no scripted play in the diff.
- **Resume:** I did not run a full `--resume`. The saved schedule matches after a reload, and floor mode is restored correctly.
- **Tests:** I ran 27 tests (7 + 20), not the 175 the design note claims.

### 4. Pre-registration: blocked by item 1
Fix these in the same edit; none blocks alone:
- **H2:** say whether the paired or Welch test decides, and give H2b a p-value threshold. H2a had this problem last time.
- **`lost_blind_extra`:** name the script (`gate_hand_moves.py`) and the statistic (mean per lost blind, per copy).
- **Failed panels:** say how the readout treats a panel refused `.VALID` over one forced exit. Lane E had one in 1,000 games.
- **Unpinned checks:** name the scripts for the 100M/150M gate and the `p >= 0.90` probe.

## Before staging (not blockers)
- Push the branch: `origin/v3-synergy-compact` was not found, and job copies must come from a pushed head.
- Copy the pinned native module (`e1001479…`) from this worktree. The main home folder has a different one (`f54126f2…`).
- Note that `FAST_TANH` changes from 1 to 0 compared with `v3_synergy_prior`.

## Verdict: `BLOCK`

1. **Recalibrate the 10% H3 training gate and the 15% stop rule in `prereg.md`, and state one action and its scope.** Once the owner approves that text, I see no remaining blocker, and the code does not need another review.
