DISAGREE

## Blocking items and replacement text

### R2-1. Capture can leak a full state or certify an unknown anchor (Sol B1 still blocking)

Section 3.2 drops arrays from R's pair records, but each pair also carries `post`, a full simulator snapshot after the trial trade. Section 3.3 lists subsampled tuples as engine-legal and also allows unknown tuples. The entity mask establishes that a consumable has a legal use. It does not establish the legality of every tuple. Section 4.1 handles an unknown earlier point, but an unknown **later** point can move the last qualifying occurrence of an earlier offer. That can change the first qualifying state and its horizon.

Replace the pair serialization and mask rules in sections 3.2 and 3.3, and the unknown-point rule in section 4.1, with:

> Write scalar R pair fields only. Write the pair's identities, costs, status and summary statistics. Exclude `post` and the per-draw arrays. Keep the observed proposal and action separate. At scripted points record network-mask membership as not applicable when no network mask was produced for that state.
>
> Record engine legality, table presence, network-mask membership and scripted exclusion as separate fields. The type and entity masks can establish exclusion. For a targeted tuple, establish legality from captured facts with an offline, fixture-verified resolver. Mark the tuple unknown if the captured facts cannot resolve its legality, even if the entity is legal or the tuple appears in the table. Record an action as legal but absent only when its legality is established independently of table presence.
>
> Mark the first qualifying state unknown when any unresolved record could change it. For purchase and open rules this includes a later point that could supersede the last selection of a previously selected offer, and an unknown offer fate. For each exposure gate report the lower bound from certain exposures and the upper bound including every possible exposure. Use the archived terminal cell and the possible anchors to bound horizon coverage. Apply the same certain/possible distinction to recurrence and the winner ledger. An unknown can neither create a pass nor justify a failure.

### R2-2. The first action and the visit transition are inconsistent (Sol B2 and Opus B1 still blocking)

Section 6.2 both promises to replay the first control action and asks RR78 to recompute that action at kind (b). The adapted R check can choose a different trade or stop on the reconstructed state. The RR78 loop can also end in a two-leg trade. Replaying the sale alone can leave a different board. The same section sends K12 through the branch for its baseline Reroll or BuyCard, which runs S32 and can spend before the treatment exit. A recorded network OpenBooster also leaves an open pack with no transition back to S32. At kind (c), a purchase or pack can change AO inputs without changing the joker list.

Replace the arms, V and “What is replayed” in section 6.2 with:

> Both arms start at the same state with the same analysis draw. Control takes the recorded first decision. Treatment executes the candidate action and its immediate pick or use sequence, then attempts the recorded first decision if that action remains legal and affordable. The opened-pack rules and K12 replace the recorded first decision. Resolve every recorded entity and target through its captured identity. A refusal of a required control action makes the draw unsupported. Report how often treatment cannot execute the subsequent baseline action.
>
> At kind (a), a recorded exit proposal enters the qualifying visit's exit sequence. At kind (b), record the RR78 firing key, reroll count and next decision as a reroll, committed sale-plus-buy trade, or stop. In control, execute the recorded reroll or the committed trade as a unit. If the required reroll fails its frozen floor, cap or legality checks, or either trade leg cannot be executed as recorded, mark that draw unsupported. In treatment, attempt that same decision after the rule action under the same checks. If the decision can no longer execute, continue RR78 from the current state and reroll count. After an executed reroll both arms use the adapter for subsequent decisions. After a completed trade or recorded stop, run AO v1 and NextRound. A stop carries no purchase. Do not restart RR78 from zero at kind (b).
>
> After a non-exit network action that opened a pack, close that baseline-opened pack with SkipPack in either arm. A pack opened by the candidate uses the candidate's frozen selector until it closes. For an already open pack comparison, compare the first pick or skip, then take SkipPack if it remains open. Follow the pack's return phase before taking shop actions. Use S32 before the exit sequence if the compared action returns to or leaves the shop open. Pass directly to P32 if the pack returns to blind select.
>
> K12 treatment's replacement action enters the exit sequence directly. K12 control takes the recorded action, then goes through S32 and the exit sequence. An explicit exit proposal never runs S32 first. The exit sequence runs RR78 at most once in scope, then AO v1, then NextRound. At kind (c) RR78 has finished. Resolve any pack opened by the candidate and apply AO v1 to the resulting state before NextRound, including when the joker list is unchanged. No S32 or further RR78 runs at kind (c).

### R2-3. Replay and public scoring need separate inputs (Sol B3 still blocking)

The dealt-hand reconstruction and seeded initial deck order address the round 1 findings. The new hash replay gate needs a lossless snapshot. The fields named in the hidden part are insufficient to complement the sanitized public schema. The live R scorer also receives the deal and visit as RNG inputs. Section 6.2 leaves the adapter's evaluation seed implicit. The new public-invariance gate covers the initial artifact, but unmodified Round 24 previews can also inspect face-down cards generated during a simulated continuation.

Add to sections 3.2, 6.1 and 6.2, and replace the hands bullet in section 6.3 with:

> Before capture, bind the first 15 archived RR78 firings in sample run order and within-game visit order, plus the first five distinct archived trade firings in the same order. Save lossless pre-firing engine snapshots for these anchors as private replay fixtures, with the original deal and visit ordinal, pre-step hash and resolved helper trace. Include them in the disk cap. In the replay checker require the reconstructed full state's initial hash and the sequence of actions and post-step hashes to match. The replay checker can access those fixtures. The Phase 2 scoring process has access to the public artifacts and declared control descriptors only. An unavailable fixture leaves the replay gate incomplete.
>
> In the scoring adapter derive R's surrogate deal integer from the first eight bytes of SHA-256 of `round32-rr78-v1:<bank>:<draw>`, in big-endian order. Keep the same qualifier visit ordinal in both arms. Use the same surrogate deal throughout the firing and reserve the original deal seed for the private replay checker. Recompute the gate J, Stone and sellability inputs from the modeled state, with fixtures for the first-action branches and for resuming at a nonzero reroll count.
>
> For fully visible hands and boards, use Round 24's preview-best-play sequence on a preview copy with a separate seed per decision. A preview copy uses the public view, a fresh RNG and an unseen deck independently ordered from the preview seed. If a card in the hand or on the joker board is face-down, choose the first legal play tuple in displayed position order, ordered first by tuple length. Use only public selection constraints. K4 tries only visible targets. If a public action or preview cannot be reconstructed, mark the draw unsupported. Test choice invariance when hidden card identities, unseen order and RNG vary while the public view stays fixed. The simulated engine still resolves the selected action with its own hidden state.

### R2-4. Some v2 rule choices can change the frozen first point (Sol B4 still blocking)

K6 can qualify or disappear depending on whether “prefer” means fall back to inferior targets or require a preferred target. The same ambiguity affects K10 through U_T. Pack pick and use is a single engine action. The opened-pack walk needs an explicit answer for other recorded actions, since the engine allows selling and using held consumables in that phase. The new K7/K8 tests and K13's named-offer rule address Opus B4.

Replace the affected parts of sections 4.1–4.3 with:

> Opened-pack rules qualify only against a recorded PickPackCard or SkipPack. Compare a pick by offer and target-card identities. K3, K6 and K10 apply the consumable through PickPackCard, which executes its effect once. For K5 and K6 use the first eligible L_T card in displayed pack order. For K9 and K10 use L_S list order, then displayed pack order. For K2 prefer the Planet of T*, then other Planets by highest displayed hand level, canonical engine hand order and displayed pack order.
>
> For an enhancing Tarot, require a legal tuple with at least one card of the preferred rank, and maximize that count. For Strength, require at least one card that would become the preferred rank, and maximize that count. Hanged Man selects eligible cards outside the preferred rank, lowest ranks first. Suit conversion requires the preferred output suit and targets outside it. Death requires a rightmost donor of the preferred rank and picks the lowest-rank eligible receiver. Aura and Cryptid require the preferred rank. Break remaining ties by the tuple of displayed hand positions. A targeted effect without a tuple satisfying its rule is unavailable if the recorded facts prove the absence, and unknown otherwise. Untargeted effects use their engine action. In K4, try the same selector once before choosing the first play or discard of the next blind. Keep the card unused when that attempt finds no legal preferred tuple.
>
> For Straight Flush use either the straight-window test or the flush test. For Flush House and Flush Five use either the preferred-rank test or the flush test. For purchase and open rules, find the last legal selection within the rule's window, and use the offer's complete archived fate.

### R2-5. Coverage bounds, the winner reserve and Phase 2 admission need an operative rule (Sol B5 still blocking)

Section 7 bounds missing effects but gives no calculation for the weight of a missing draw, refused state or zero-quota stratum. Section 6.5 reserves winners first but omits the separate probability for that stage. Q11 says to exclude rules that cannot pass, while section 6.5 allocates over all passing Phase 1 rules. The two versions yield different quotas and target validation samples.

Add to sections 6.5–6.6 and 7:

> Freeze the scoring roster before timing. Admit provisional Phase 1 passes except when the upper bound on provisional E_max minus established minimum winner risk is below the floor. For this exclusion check, each certainly triggered winner whose Ante 8 Boss is outside the rule's horizon contributes its census weight to minimum winner risk. Report excluded rules and their specific reason. Apply the same admission check to the cash rules. Allocate quotas and compute validation only on the scoring roster.
>
> The reserved winner frame contains the rule's in-horizon Ante 8 Boss winner units. If the reserve selects m of M winners by the frozen hash, use inclusion probability m/M for that frame. Exclude the reserve frame from the ordinary clear allocation. The winner-risk bound uses each triggered winner's census weight once and charges unscored and possibly triggered winners as fully at risk. Use inverse-probability weights only for the separate scored-winner estimate and the clear validation frame.
>
> For each allocated stratum use the fixed Phase 1 stratum weight times the weighted sample mean of the paired draw changes. Use the allocated sample as the denominator, retaining each missing pair of draws at its prespecified draw weight. Bound each missing draw's change by [-1,+1]. Assign the full Phase 1 stratum weight to that interval when the stratum has zero allocation. Carry the same bounds through signed E in each bank. Keep the gate unresolved when coverage can change direction, the E floor, or the winner-risk check. A capped interruption retains every allocated but unfinished unit as missing. If proportional quota reduction cannot fund any valid allocation at the smallest D, report the timing shortfall and leave Phase 2 unresolved.

### R2-6. Pooled AUC can validate a target through differences between rules (Q12)

The control is the actual first decision, but the sampled states and continuations depend on the rule's anchor. The pooled Mann–Whitney statistic compares clears from one rule to losses from another. As a counterexample, take one rule with 90 clears and 10 losses, all scored 0.9, and another with 10 clears and 90 losses, all scored 0.1. The proposed weighted AUC with equal weights is 0.90. Each rule has AUC 0.50.

Replace the validation bullet in section 6.4 with:

> For each target cell use bank A control scores and the archived clear and terminal-loss labels. Compare weighted clear/loss pairs within each rule for that cell and give half credit to ties. Pool by summing the weighted concordance numerators and pair-weight denominators across those rule frames. Require at least 10 distinct scored copy-deals for each label among contributing frames and a pooled within-rule AUC of at least 0.70. A rule may use the cell only if its frame contributed both labels. Where a rule has at least 10 distinct copy-deals per label, also require its own AUC to reach 0.70. Report per-rule and cell support, deal-level intervals and coverage. Bound the validation result by allowing missing comparisons any concordance in [0,1], using the logged frame and design weights. If coverage could change validation, mark that target unvalidated for the affected rule. Recompute within-reach E_max and E on the resulting validated cells for each rule.

## Should-fix items

- **Sol B6 RESOLVED.** The launcher and census-first prefix meet the round 1 request. State explicitly that a complete census with a zero-length complete-deal prefix supports the census readout and withholds the combined gate.
- **Opus B2 resolved in substance.** Section 6.3 discloses the limited policy, but “E counts only” the qualifying visit is too strong. Cash can still matter through a free slot in a later shop or a cash-dependent joker. Overstock can change the current shelf. Report K11 results by voucher key and say which mechanism the policy estimates. For example, Crystal Ball's extra slot has no use under later-shop S32, and later reroll savings are unmeasured.
- **Opus B3's dealt-hand and gap fixes are carried.** R2-3 and R2-5 address the new replay and estimation contracts. **Opus B4 is carried** by the new Standard card definition and the deterministic K13 named offer with the no-joker-action condition. I found no separate objection to either of those choices.
- When the game ends before the next CashOut, record next accrued interest as unavailable. Keep that value separate from the interest implied by the displayed cash.

## Q8–Q12

- **Q8 REPLACE.** Keep insertion before the same first decision when legal, with the explicit RR78 cursor, atomic trade and pack return in R2-2. I accept the insertion estimand in place of the round 1 displacement estimand for the purchase and open rules.
- **Q9 AGREE.** Keep the conservative census charge at the Ante 8 Boss and report the scored-only estimate beside it. A mid-window rule's horizon ends by the Ante 7 Boss.
- **Q10 REPLACE.** Use the K12 dispatch in R2-2. RR78 runs after the treatment's exit proposal and before AO v1. S32 purchases belong to the control's continuation after its recorded non-exit action.
- **Q11 REPLACE.** Adopt the skip when the upper bound cannot pass, and put the actual roster rule in section 6.5 as in R2-5. Cash rules use the same arithmetic.
- **Q12 REPLACE.** Use same-rule pairs within the target cell and the support rule in R2-6.

## Premises verified

- R's preflight returns a whole post-trade snapshot. Its evaluator stores that dict in each pair before adding per-draw arrays. RR78 calls R with the original seed and visit, terminates on a trade, and increments the count after each reroll. AO's board context includes cash, usage totals and public pool facts. [R preflight](../../../../scripts/replacement_rule.py#L391) · [R pairs](../../../../scripts/replacement_rule.py#L497) · [RR78 loop](../../../../scripts/replacement_rule.py#L1487) · [AO context](../../../../scripts/joker_order_rule.py#L178)
- The pinned engine's `legal.rs` lines 91–113 and 288–305 give pack actions and a default legal selection. `compat_env.py` expands entity tuples from mask fields and can subsample the table. In `packs.rs` lines 209–214 a consumable pick uses the card immediately, and lines 317–343 distinguish the two return phases and the dealt hand. [Action table](../../../../scripts/compat_env.py#L307)
- The Round 24 hand policy reads the raw hand and reseeds the full preview copy. The published Round 24 result documents that its simulated previews see face-down identities. [Hand policy](../../../../scripts/round24_clear.py#L75) · [Round 24 result](../round24/results/results.md#what-it-means-and-does-not)
- SHA-256 of both Phase 1 lists matched the full hashes printed in DRAFT v2. I read the source of `r_bare.py`. The probe runs `evaluate` with `hidden=False` and `owns_stone=False`, and it neither executes `fire_rr` nor compares helper hashes. [Sample](../round32/lists/sample.tsv) · [Identity list](../round32/lists/identity30.tsv) · [Bare R probe](../round32/facts/r_bare.py)
- Review used source reads and list hashing at head `5f7e1322055d2cb8ab0aec7c30fe777956c28eb1`. I ran no engine game, probe rollout or training job.

RECOMMENDATION: Return v2 for the six replacements and review the revised text before freezing or starting the build.
