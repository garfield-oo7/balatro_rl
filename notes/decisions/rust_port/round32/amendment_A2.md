# Round 32 amendment A2 v1 (24 Nov 2026): crash rule, capture mask reads, Phase 1 estimate definitions

Source: the fresh Sol code review r2 (`advisor/round32_code_review_sol_r2.md`), which ruled AMENDMENT NEEDED on five
points where the frozen plan v4 (sha256 3945a7c15515f20f...) is silent or ambiguous. Each point could change an
admitted prefix, a gate or a reported exposure. Fix A point 5 got a FIX ruling, with a fallback exception text "if the
implementation must retain a new call". The coordinator checked that it must (item 2), so that text is included here.
The texts below are Sol's, verbatim, and replace or extend the named plan clauses. Everything else in the plan and in
A1 v2 stands.

Items are named by subject. The review brief numbered fix B's open points one higher than the checked-in
`fix_report_B.md`; the subjects below are unambiguous.

## 1. A worker crash (fix A open point 3; plan section 10, first bullet, added after its first sentence)

The build treats a crashed or refused worker like an archive mismatch: the game fails and the whole pass is invalid.
The plan names only identity mismatches as invalidating.

> A worker crash before a checked result leaves that game unaccepted. Stop submissions, terminate in-flight work,
> charge elapsed active time and record an interrupted launch. Resume the same bound output if the remaining cap
> permits. If the cap prevents resume, use only the checked prefix under section 3.1. A pinned-input refusal, capture
> isolation assertion, archive mismatch or on/off mismatch invalidates the pass.

## 2. Mask reads at the scripted boundaries (fix A open point 5; plan section 3.2, added after "...the network mask `m`)")

Plan 3.2 says the recorder takes "the masks the loop and the helpers already hold". The coordinator checked the
code at `t3/round32-fixes` ad3b532b2:
- At kind (b) rows (each RR78 helper step, `scripts/rust_scripted_shop.py:2155-2160`), the on-step callback receives
  the state and the action only.
- No base or wrapper mask is passed out of `fire_rr`, and `replacement_rule.py` is a rule module the build may not
  change.
- At kind (c) (`:2258-2262`) the loop computes `env.action_masks()` only when AO swapped.

Held masks therefore do not exist at most kind (b) and (c) points, and the literal text would leave those rows'
mask classes not applicable by construction. The capture currently re-reads `rw.env.action_masks` and
`env.action_masks` through loop-supplied functions inside the isolation assert. On/off identity held on 3 real games
(fix A smoke).

> The recorder may copy the pure engine table-prefix mask at a capture boundary through the loop-supplied read,
> inside the isolation assertion. It receives the wrapper and policy masks only when the loop has already computed
> them. A mask unavailable at a scripted boundary is marked not applicable.

## 3. Blocked non-arrival games and the prefix (fix B, "blocked games past the prefix"; plan 3.1 "Capped stop", appended)

> For a rule, form the intersection of its required coverage fields and use the longest complete-deal prefix after
> the full field-checked census. Use weight 1 for arrivals and 1,000/k for non-arrivals in that prefix. Report
> coverage-blocked non-arrivals outside the prefix, with their original design weight, in a separate coverage ledger.
> Do not add those weights on top of the prefix extrapolation. If no usable prefix or complete census exists,
> withhold the combined gate.

## 4. The bootstrap (fix B, "bootstrap"; plan 3.1 "Weights", replaces "Intervals resample deals with their copies (and any repeated target observations) together (2,000 bootstrap draws, seed 32)" for Phase 1 combined intervals; Phase 2 keeps the plan text)

> For Phase 1 combined intervals, hold all 341 census arrivals fixed at their observed contributions. Resample the k
> accepted prefix deals with replacement, k per draw, carrying every sampled non-arrival copy and its observations
> together. Use 2,000 draws, seed 32, and the same draws within each accepted prefix. Compute the 2.5th and 97.5th
> percentiles.

## 5. The ratio-calibrated sensitivity below the full prefix (fix B, "2.0236 below k = 500"; plan 3.1 "Weights", appended)

> Report the ratio-calibrated sensitivity for k = 500 using 2,659/1,314 per non-arrival. For an accepted shorter
> prefix, mark that sensitivity unavailable. Use the primary 1,000/k weights for the gate at every positive k.

## 6. K11's voucher-list share (fix B, "K11 list share can exceed 1"; plan 4.2 L_V, replaces the readout "list's share of K11's exposure")

> For the K11 descriptive list share, run an unrestricted voucher readout with the K11 affordability, reserve and
> legality tests. Attribute its first-anchor exposure to the selected voucher key. In each window report the share of
> that exposure attributable to L_V, with the same anchor, weights and horizon in numerator and denominator. For
> unresolved voucher identities give bounds or mark the share unavailable. Report the frozen K11 ceiling separately.

## Disclosure: Phase 1 data read since the freeze (adds to plan section 12)

The build and fix smokes played and captured 3 games of `identity30.tsv` (copy 1, deals 980254, 980052, 980607).
These are Phase 1 sample games. On these 3 games:
- **The build report** shows the certain points per rule and window.
- **Fix B** recomputed those points and found they match, and computed the Phase 1 table and E_max on 156 cells.
  The coordinator saw only the match count (156 of 156), not the values.
- **Fix B** reported K11's mid-window horizon ratio, 2.9 on these games, which is the reason for item 6.
- **Mask classes and reroll spending** for these games appeared in the reports (spending 0, 90 and 164).

No other Phase 1 game has been played or read. None of the texts above was chosen from these values. Items 3-6 are
definitions that apply to every rule, and items 1-2 concern recovery and capture.

Review: both seats (Sol, Opus), AGREE or verbatim replacement text, at most 3 rounds; then the more conservative text
is applied and logged.
