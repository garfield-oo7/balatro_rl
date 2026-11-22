# Round 30 Stage F facts plan: Opus seat, plan council round 2 (Opus 5.5)

Written 23 Nov 2026. Reviews `round30/facts_plan.md` DRAFT v2 (sha256 79ee0e50..., checked) against the round 1 notes
`advisor/round30_factsplan_opus_r1.md` (B1-B3) and `advisor/round30_factsplan_sol_r1.md` (S1-S4). Read-only: no
games, no code edits, no commits. I did not compute F1, F2, F4 or Track S outputs.

Disclosure: I extracted `functions/button_callbacks.lua` and `functions/common_events.lua` from the local
`Balatro.exe` into `/tmp/round30_plan_opus/` (`bc.lua`, `ce.lua`) to check the cited Lua lines. My grep for the
candidate block covered this worktree only. It is not F1's two-machine pre-read check. In this worktree the block
appears only in the plan and the campaign log row, and as training step numbers in `data/training_curves.json`.

## Answer in short

v2 resolves B1-B3 and S1-S3. S4 is resolved except for one fork in Track S rule 4: the rule says which sizing method to
use but not which spread, and the two spreads in that note give thresholds of +0.36 or +0.65 points. That rule is
part of the frozen section 4.3, so the plan needs a one-line fix before the freeze. Everything else I checked against
code and records holds.

## Round 1 items, one by one

| Item | v2 | Status |
|---|---|---|
| B1 / S2 route | F2 runs at engine level. The scripted-only route becomes DC-plan build item 6, with its smoke. Stage F forbids changing `native/` (section 1), and the native table drops type 21 (`table.rs:33-34`, `:144-146`, read). So the controller check cannot run in Stage F, and the smoke holds its assertions: the shown boss changes, `blind_key` and target in the recorder, the obs v2 blind block. | Resolved (one gap, should-fix 3) |
| S2 checks | Refusal without DC, refusal with DC and less than $10, real DC redemption, single debit, `boss_rerolled` set, second reroll refused, least-used draw, Lua 2784-2798 and 2800-2853. | Resolved |
| B2 | Reroll stop at half of F4's per-copy prediction, or zero (Opus r1 text, verbatim). | Resolved |
| B3 / S3 | One world. Purchase at visit entry with $35. Reroll needs $20 at Ante 8 Boss entry. Equal weight on the four replacements. The gate is the smaller of in-sample and Round 27 cross-block. 3,000 in the denominator, unrounded. Counts by copy, boss and ante. Missing records count as not buying. | Resolved (should-fix 2 and 4 tighten the wording) |
| S1 | Fixed block 983000-985999 with a pre-read check and a fallback. Engine and replica must agree on every cell. Every recorded visit is checked. Each check passes or fails. A share below 25% stops F1. | Resolved (should-fix 1) |
| S4 | A mechanical rule: one trigger, per-copy counts with unknowns stated, E with f and downstream conversion kept separate, a clears term, a council on f. | Open: rule 4 (blocking item below) |

## Premises checked against code and records

- **Record fields.** One archived Round 29 Stage B game (`archive/round29/out/B00_control`) holds
  `row.visits[].{ante,dollars_in}` and `blinds[].{ante,slot,blind_key,entry_dollars,outcome}`. The recorder sets
  `ante` from `round_resets.ante` and `dollars_in` from the first `shop` phase after a non-shop phase
  (`scripts/rust_scripted_shop.py:1013-1018`). `entry_dollars` is the cash when the blind is entered
  (`scripts/blind_recorder.py:126-136`). Inferred, not read: choosing a blind does not change cash, so this is the cash at the Ante 8 Boss select. In that game the visit antes run
  1,1,2,2,2,3,3,3,...: the shop after the Ante k-1 Boss counts as ante k. That matches v2's definition of "ante".
- **Validity 3 detector.** Every shop-phase action, RedeemVoucher included, goes into `events`
  (`rust_scripted_shop.py:1853-1856`, `event()` at `:1350`). The native table drops only types 21 and 22. So "zero
  RedeemVoucher events" is a real check.
- **Reroll and boss draw.** `reroll_boss` and its body are at `select.rs:110-129`, `can_reroll_boss` at `:131-138`,
  and `get_new_boss` at `:159-201`, which picks among the least used through `element_index` on `'boss'`. The Lua
  lines match: the gate at `button_callbacks.lua` 2784-2798, the body at 2800-2853, `get_new_boss` at
  `common_events.lua` 2338-2383. Neither side lowers the old boss's use count on a reroll. At Ante 8 the shown boss is
  therefore excluded, and the draw is uniform over the other four. That matches F4's equal weights.
- **Voucher draw.** The draw and its `_resample` keys are at `pools.rs:170-226`, and `in_pool` at `:230-244` (read).
  Informational: v2's in-shop exclusion is probably inert. `leave_shop` removes the shop's cards (`shop.rs:364-386`).
  Card removal clears `used_jokers` for that name unless a joker or consumable of it is held (`cards.rs:230-243`). By
  the Boss's `end_round_final` draw, the shop area should be empty. I read only fragments of the removal path.
  Validation will settle it either way.
- **Obs v2.** Owned vouchers sit at `observation.rs:714-721` and the blind block at `:723-736`, as cited. The blind
  block carries only the boss flag, disabled flag, mult and suit or face debuffs. Vessel's mult is 6 and the other four
  showdown bosses' is 2 (`jackdaw-data/src/generated.rs:11077-11132`). So the block tells Vessel apart, and (inferred)
  not the other four. Item 6's check is satisfiable as worded.
- **RerollBoss legality.** `action.rs:474-479` needs only BlindSelect and `can_reroll_boss`. It is also legal with
  Small or Big on deck. F2 item 1 is true as written, and the DC route must allow the reroll only with the Boss on
  deck (should-fix 3).

## Blocking item

**K1. Track S rule 4 names a method but no spread.** `round30_lever_sol_r1.md:37` gives N = (2.8 x SD / effect)² with
two deal-level spreads: 0.041 (Round 29) and 0.073 (Round 27 RR78). At 1,000 deals those resolve +0.36 or +0.65
points. So "+0.3" never binds, and the threshold that does bind is left open until E is known. Sol S4 asked for +0.3
points and 1,000 deals as planning targets. Replacement for section 3 rule 4:

> 4. E is at least **+0.363 points**: the effect 1,000 deals resolve at 80% power, 100 x 2.8 x SD / sqrt(1000), with
> SD = 0.041, Round 29's deal-level SD of the win difference (`round30_lever_sol_r1.md:37`). The candidate's own plan
> re-sizes from a pilot.

Alternative, which also clears K1: "4. E is at least +0.3 points. The 1,000-deal size is a planning target, sized in
the candidate's own plan." Either text must be in the plan before the freeze.

## Should-fix (may land with the freeze, no new round needed)

1. **The Voucher Tag follows from zero skips.** Tags enter a run only from `skip_blind` (`select.rs:79-89`), from the
   Anaglyph Deck (`tags.rs:327-333`, not Red Deck), and as the Double Tag from a Diet Cola sale
   (`joker/batch_e.rs:115-118`). A Double Tag only copies a later tag (`tags.rs:42-55`), and a later tag needs a skip.
   So zero skipped blinds means no Voucher Tag. Validity 3 can say "established by zero skips (these lines)" instead of
   "not established". Keep the live log in Stage A.
2. **F4 purchase sentence, one reading.** My vote rests on the "first qualifying visit" reading. Replacement: "A game
   buys DC at the entry of its first shop visit, over all antes whose F1 voucher is Director's Cut, whose `dollars_in`
   is at least $35." Add to section 0: "The arm buys at visit entry, before the network and RR act", so F4 and the arm
   describe the same rule.
3. **Item 6's smoke gets the purchase and the gate.** Sol S2 asked for the real DC redemption "through the same
   scripted path". v2 does it at engine level only. Add to item 6's smoke: "a real offered DC is redeemed by the
   scripted layer through its table index (RedeemVoucher is in the native table): ownership bit set, $10 debited once,
   event logged; RerollBoss is issued only with the Boss on deck."
4. **Define "loss rate" in F4.** Replacement: "a boss's loss rate is (arrivals at the Ante 8 Boss with that
   `blind_key` that did not win) / (arrivals with that key), in the named world; a dead end or truncation counts as a
   loss."

VERDICT: DISAGREE
