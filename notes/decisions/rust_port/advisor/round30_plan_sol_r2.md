DISAGREE

Sol seat, round 2. Reviewed plan v2 at SHA-256 `58171811bd633bc8d7bde72fcc9c08b4c74a64f9f24dcbfa6a41bd9bb8cf7ac0`.

## Round 1 blocking items

1. **Sol B1, resolved.** Sections 7.5 and 7.6 size at the F4 target using the fixed fresh offer share. The hours formula includes offered controls, buyers, skip checks, and both arms of screen checks. The 4-hour Stage A limit stands. The council region can approve an over-budget first-block schedule at the original sample size.
2. **Sol B2, resolved.** Sections 3.1 and 5.1 through 5.3 define one purchase predicate, require the live redeem index, and fail on a missed or extra purchase. The archive comparison uses `NextRound` to distinguish visits in the same ante and applies the RR retention cut. Fresh games record pre-action steps and compare executed actions. Section 7.2 removes overlap from the three rerun samples. I checked both sides of archive chunk B00. All 220 stored games have one `NextRound` per recorded visit. Among its 22 buyers in the LHF world, three have a preceding visit in the same ante.
3. **Sol B3, resolved for the transition.** Sections 3.5, 4, and 7.1 require both DC actions to refresh the live wrapper state and get one cap exemption each. D3 uses the low-level Bell-to-Leaf route. D4 and D5 exercise the new observation and cap boundary. The new row formula has a separate blocking defect below.
4. **Sol B4, partially resolved.** The plan permits an over-budget schedule in the first block, adds the second block to admission, carries forward the evidence gates, and copies the seven-day deadline. Sections 7.6 and 10 still make the dated amendment mandatory only before play on the second block. The whole Stage B schedule needs to be pinned first. The exact screen count in the sizing record depends on both lists, and a second block can pass the Track D share gate while containing fewer offers than the schedule needs.

   Replace the final two sentences of 7.6(ii) with:

   > Before approving sizing or launching any Stage B game for a two-block schedule, run the Track D check on 953000-955999 on both machines. Require a clean block scan, agreeing F1 engine and replica lists, an offer share of at least 25%, and at least N_off - 1,220 offered deals. Commit the reservation, voucher and boss lists, and the exact offered and screen-check chunk schedule in a dated amendment. Recompute M and T for that schedule at the original N_off. If any check fails, the block is too small, or T exceeds 30 hours, stop under S3.

   In section 10, require the amendment hash for every Stage B job on that schedule, in either block.
5. **Sol B5, not resolved.** Section 1 correctly defines the whole-rule effect and treats F4 as a gross scenario. Section 8.8 still requires the report to say the agent's play against the listed bosses is unchanged. Paying $10 at an earlier shop can change the board, cash, and play even when the game faces the original boss. The before-and-after boss tables describe the mechanism. They cannot establish that claim.

   Replace the write-up sentence in 8.8 with:

   > Use section 1's whole-rule estimate. The rule replaces a listed boss when it rerolls, and the policy weights stay fixed. Show wins by original and selected boss and by arm. Report paired gains and losses for rerolled games and games that kept the original boss. Attribute the estimated win difference to the full DC rule.

6. **Opus B1, resolved.** S3 sends the council region to the council and stops on cancellation or a failed required block check. The likely first-block case has its own route, the council sees sizing inputs without W_A, and section 12 states the AOV precedent and its limits. The timing of the two-block amendment still needs the Sol B4 change above.
7. **Opus B2, resolved.** Section 7.6 uses per-game checkpoint seconds by sample, includes the screen and skip work, and floors the wall factor at 1.42. Stage A measures treatment and skip timing before the launch-region thresholds apply.

## New blocking item

**B1. The step invariant drops RR78 actions.** Section 3.5 adds DC to the AOV formula, but both Round 30 arms use RR78. RR sets `RunWrapper.scripted` during its shop rerolls and swaps. Those actions count against `engine_steps` and `rr_steps`. The existing checker adds `rr_steps` to the total. In archived B00 deal 980029, shop13c copy 1 in the LHF arm has 141 engine steps, 118 agent steps, two AO swaps, and 21 RR steps. The draft formula gets 120 for that valid reference. Across B00, 200 of 220 stored games have positive RR counts and would fail that formula. [RR transition](../../../../scripts/replacement_rule.py#L1430) [Existing counter gate](../../../../scripts/shop25_check.py#L557)

Replace the row invariant in 3.5 with:

> For both Round 30 arms, require `steps == engine_steps == agent_steps + rule_swaps + rr_steps + dc_steps`, with `dc_steps = 0` in control. Keep `rr_steps == rr_rerolls + 2 * rr_swaps` and the AO counter checks. Require `dc_steps == bought + rerolled` and reconcile each DC step to its recorded action and event. Test the invariant on an RR78 game with nonzero RR steps, and on a treatment fixture with both RR and DC steps.

## Should-fix items

- State the Stage B skip gate directly in 8.3. Every played offered-but-nonqualified pair must match its own live control end to end. Section 5.4 implies it, and spelling it out alongside the screen gate makes the zero-fill dependency clear.
- Compare shared archive fields after explicit schema normalization. The archived visit and game rows lack the new fields from 3.6. Validate the new streams separately and keep full comparisons on all fields the two sources share.
- Pin the Stage B runner's counts-and-timing-only summary, as Round 29 did. The existing runner's generic summary reports outcomes.
- Call the 100,000 sign flips a Monte Carlo sensitivity check. Exact enumeration and sampled sign flips are different procedures. Keep it descriptive and outside the verdict.
- For the screen floor, keep every modulo-40 hit and take the lowest full hashes among remaining in-range negatives until the floor is met. For example, the first 400 offered deals produce 10 modulo-40 hits, so the extension is exercised.
- Describe the engine draw as a draw from the least-used eligible showdown bosses and the equal-quarter forecast as F4's assumption. The stored F2 proof is an engine probe and a Lua source check. Schedule the announced reminder before the first Stage B game.

## Answers to section 14

1. Five round-1 items are resolved. Sol B4 and B5 still need the wording above. The RR counter omission independently blocks freeze.
2. The hidden Director's Cut bit is acceptable as a frozen design. It defines the treatment being evaluated. The set-bit diagnostic uses the same live inputs and effective mask apart from that bit and belongs in the descriptive results. The treatment report should identify the hidden bit.
3. A separate $35 match-game quota is unnecessary. Section 11 requires fixtures on both sides of the boundary and a later visit in the same ante. The purchase gate checks every played qualified pair against its control, and the skip checks cover end-to-end identity on sampled nonbuyers.

## Independent checks

I recalculated the F4 value from the reroll flags and boss-specific loss rates. The in-sample scenario is +0.395552719 percentage points over 3,000 games, with 533 purchase-qualified pairs and 51 predicted rerolls split 13, 13, and 25. The fresh list contains 1,220 offered deals. The v2 conditional target is 0.009726706 in win-rate units, and the three sample-size examples reproduce as 700, 850, and 2,400 offered deals. The older power sketch's scenario M can give a loss to a baseline loss or a gain to a baseline win. Section 12 discloses this, and section 7.6 sizes from the measured Stage A spread.

The decision uses the pinned plan, source code, archived checkpoints, and no-play lists. No games, training, or new performance measurements ran.
