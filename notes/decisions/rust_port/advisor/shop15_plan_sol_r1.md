AGREE

Fresh GPT-6.1-Sol design review of commit 2f81464bcecd8a7e2542afacdb951704c1736adc, 14 Nov 2026 (SGT). No blocking defect found under the requested “would make a reported number wrong” standard. This approves the numerical design, not unbuilt code or a claim of fresh, selection-adjusted confirmation. Only this output was written; no Python, build, tests, panels or SSH ran.

Paths are repository-relative. P = notes/decisions/rust_port/shop15_plan.md; Q = notes/decisions/owner_questions.md; J = native/third_party/jackdaw/crates/jackdaw-core/src/joker; H = native/third_party/jackdaw/crates/jackdaw-core/src/hand_eval.rs; C = native/third_party/jackdaw/jackdaw/engine/data/centers.json.

1. **[note] Independent trigger inventory: exactly five keys have the proposed containment condition.** `joker_main_shared` reads the center's `config.type`, resolves HandType, then tests `ctx.has_hand`; that calls PokerHands::contains, meaning nonempty groups, not equality with the best hand (J/mod.rs:130-132,347-368; H:238-246). All 23 XMULT entries (scripts/owner_habits_rule.py:51-55) classify as follows. Conditions below describe scoring/scaling, not a guarantee that buying the joker helps.

| Key | Engine trigger class / condition | Source evidence |
|---|---|---|
| j_cavendish | Unconditional main-stage x3 while present; end-of-blind extinction risk | J/batch_a.rs:58-75; C:1898-1902 |
| j_card_sharp | Hand history: current scoring type already played in this blind | J/batch_b.rs:145-149; C:1828-1832 |
| j_duo | Hand containment: Pair | J/mod.rs:354-368; C:2296-2299 |
| j_trio | Hand containment: Three of a Kind | J/mod.rs:354-368; C:4512-4515 |
| j_family | Hand containment: Four of a Kind | J/mod.rs:354-368; C:2434-2437 |
| j_order | Hand containment: Straight | J/mod.rs:354-368; C:3479-3482 |
| j_tribe | Hand containment: Flush | J/mod.rs:354-368; C:4455-4458 |
| j_seeing_double | Scoring-card suits: Club and another suit | J/batch_b.rs:249-282; C:3917-3919 |
| j_flower_pot | Scoring-card suits: all four, with the engine's Wild allocation | J/batch_b.rs:221-246; C:2504-2506 |
| j_blackboard | Held-card suits: every held card black; empty hand qualifies | J/batch_b.rs:207-218; C:1543-1545 |
| j_acrobat | Hand timing: last hand of blind | J/batch_b.rs:172-175; C:1384-1386 |
| j_loyalty_card | Hand-count cycle: every sixth hand since creation | J/mod.rs:350-351,387-405; C:3043-3048 |
| j_ramen | Unconditional current xMult; decays per discarded card, then dissolves | J/mod.rs:354-368; J/batch_d.rs:675-688; C:3615-3618 |
| j_photograph | Scoring-card face: first scoring face card | J/batch_c.rs:171-175; C:3554-3556 |
| j_baron | Held-card rank: each nondebuffed King | J/batch_c.rs:357-367; C:1503-1505 |
| j_ancient | Scoring-card suit: round's selected suit | J/batch_c.rs:321-327; C:1410-1412 |
| j_idol | Scoring-card rank AND suit: round's selected card | J/batch_c.rs:205-211; C:2926-2928 |
| j_bloodstone | Scoring-card suit plus chance: Heart, then probability roll | J/batch_c.rs:311-318; C:1563-1568 |
| j_baseball | Board rarity: each other Uncommon joker, OtherJoker stage | J/batch_c.rs:473-481; C:1523-1525 |
| j_constellation | Scaling from x1: Planet use; current xMult scores at main stage | J/batch_e.rs:67-75; J/mod.rs:354-368; C:2057-2060 |
| j_obelisk | Scaling from x1: hand-history test, reset if no other visible type has at least its played count, otherwise grow | J/batch_b.rs:456-476; J/mod.rs:354-368; C:3385-3388 |
| j_campfire | Scaling from x1: card sales; reset after Boss Blind | J/batch_e.rs:166-179; J/mod.rs:354-368; C:1808-1810 |
| j_hit_the_road | Scaling from x1: nondebuffed Jacks discarded; reset after blind | J/batch_d.rs:650-668; J/mod.rs:354-368; C:2853-2855 |

2. **[note] Independently derived ordinary containment table.** Columns are the five trigger types; Y = contained, - = absent. This is the canonical table with default evaluation flags and rank-distinct Flush/Straight examples, not every possible modified-card hand. The evaluator builds each category separately and downgrades Five -> Four -> Three -> Pair (H:382-449); Full House also produces Two Pair, which is irrelevant to these five columns (H:426-429).

| Most-played type | Pair | Three of a Kind | Four of a Kind | Straight | Flush |
|---|---|---|---|---|---|
| High Card | - | - | - | - | - |
| Pair | Y | - | - | - | - |
| Two Pair | Y | - | - | - | - |
| Three of a Kind | Y | Y | - | - | - |
| Straight | - | - | - | Y | - |
| Flush | - | - | - | - | Y |
| Full House | Y | Y | - | - | - |
| Four of a Kind | Y | Y | Y | - | - |
| Straight Flush (including Royal Flush) | - | - | - | Y | Y |
| Five of a Kind | Y | Y | Y | - | - |
| Flush House | Y | Y | - | - | Y |
| Flush Five | Y | Y | Y | - | Y |

3. **[should-fix] Call this a frozen representative-hand heuristic, not exact containment of every real hand.** P:34-40/Q:657 are implementable with the table above, but the name alone does not uniquely determine all PokerHands groups. Example: five Hearts of ranks 2,2,5,7,9 evaluate as Flush and also contain Pair; a rank-distinct Flush does not (H:263-285,289-305,417-432,466-469). Four Fingers also permits four Hearts plus an off-suit matching-rank fifth card to score Flush + Pair (H:253-259,289-305). Pin the actual fixtures, default flags and the full table before the panel; state that this proxy ignores extra containment enabled by duplicated cards or hand-forming jokers. A frozen proxy still has a valid measured policy contrast; claiming that it exactly reconstructs real hand containment from most_played() would be wrong.

4. **[should-fix] Sharpen “all other triggers cannot be judged by played counts”; preserve the all-in rule.** Card Sharp is hand-history dependent, Obelisk explicitly reads played counts, Acrobat/Loyalty are timing triggers, and Baseball is board-rarity dependent (inventory above). Thus P:38-39/Q:657's parenthesis is incomplete. No key is misassigned under the precise rule “only the five config.type containment jokers are filtered; the remaining eighteen pass.” Do not reinterpret “hand-type joker” to include Card Sharp or Obelisk, or claim all eighteen are suitable for the current board. That would be a different policy.

5. **[should-fix] Read the type through the adapted offer or center config, not an absent raw ability field.** Engine Ability deliberately omits type (native/third_party/jackdaw/crates/jackdaw-core/src/card.rs:573-587). scripts/rust_shop_state.py:77-93 restores it into adapted RsCard.ability from centers.json, whereas the existing buy loop iterates raw snap.d cards (scripts/owner_habits_rule.py:239-242). P:35 is feasible without native changes: use that adapter/center lookup and test all five nonempty trigger values plus the eighteen pass-through keys. Missing type must not silently make a containment joker pass. Keep the registered most_played() fallback/tie order (scripts/rust_shop_state.py:169-178); no hands played means High Card as stated.

6. **[note] Four-primary arithmetic and gate are coherent.** For each arm form D_s = (1/3) sum over copies k of [arm(k,s) - AO(k,s)], s=100000..100299. Compute mean(D), sample SD(D) with denominator 299, h = 2.4977*SD(D)/sqrt(300). Bonferroni k=4 gives individual confidence level 0.9875; each tail is 0.00625, so Phi^-1(0.99375) is approximately 2.4977 (P:50-59; Q:659). Shared AO/correlated contrasts do not invalidate Bonferroni. These are normal-approximation intervals, conditional on the three fixed copies, not training-seed uncertainty. Keep 1.96 intervals descriptive; do not accidentally inherit them for the primary verdict from scripts/shop11_check.py:464-475 / shop14_check.py:465-469.

7. **[note] Apply each arm's exposure gate before BOTH HELPS and HURTS.** At least 30 changed games in each of its three copies; otherwise INADEQUATE EXPOSURE even if an endpoint excludes zero (P:54-59; Q:660; scripts/shop11_check.py:452-461). Count games with an actual variant buy/sale/use, not attempted exits, AO swaps or the agent's own purchases. Keep all 300 deals in every contrast, including unchanged games, and retain k=4 even for a failed gate. Endpoints equal to zero give NO MEASURED READING; loophole cleanliness remains required for HELPS. No gate threshold was newly chosen from shop14: 30 already appears in Q:640.

8. **[note] Recorded AO pairing and validity gates are sufficient as designed.** Match by copy AND deal; exact equality of all 900 AO game rows and their complete blind streams makes recorded and rerun controls numerically interchangeable (P:47,56,68-77; Q:662). Prefix identity ends at completed blinds before the first rule step; divergence afterward is the intervention, not loss of pairing. No-change common fields must still match. Preserve the full shop13 results hash and validity-to-record/readout byte binding when copying scripts/shop14_check.py:114-131,288-327,391-445,512-540. AO alone suffices; A is unused. For descriptive arm-minus-OHAO, also pin the full shop14 results/identity and use its same-copy/same-deal OHAO rows; it is not a new primary.

9. **[should-fix] Disclose adaptive panel reuse; k=4 is not selection correction for the campaign.** P:18-20/Q:651-652 disclose having seen shop14 key counts, and the new pass explicitly follows its outcome and component diagnostics (P:3-13; notes/decisions/rust_port/advisor/shop14_eval_sol_r1.md:17-19). I find no bespoke key omission, ranking or numerical threshold traceable to those counts: all 23 keys remain, the five-key boundary exactly matches engine config.type, sale/M/J stay frozen, and calibration changes forecasts only. That supports “no detected per-key tuning,” not proof that the design was independent of the panel. The choice to ablate and add a fit arm is plausibly panel-informed. Label this exploratory follow-up on a reused panel; the four intervals supply the registered within-pass yardstick, not guaranteed selection-adjusted or campaign-wide 95% coverage. A newly independent confirmation would be needed for that stronger claim. Do not add exceptions after calibration or promote a descriptive comparison to replace a failed primary.

10. **[note] The contrasts answer policy questions, not additive mechanisms.** FAO-XAO changes the admission filter; FSAO-FAO changes access to the frozen sale step, including its downstream money, hand and AO consequences (P:61-64; Q:656,658,663). Baseball disables AO only while held (scripts/joker_order_rule.py:218-229); holding intervals are the correct diagnostic. Neither contrast identifies sales' effect in shop14's selected sale games, and the four arms need not sum to OH. Freeze before calibration what “F-vs-X differs” counts (e.g. differing rule-action traces, not merely differing terminal blinds); “few” can qualify a descriptive interpretation but must never change a primary gate, policy or verdict (P:39-40,89-90).
