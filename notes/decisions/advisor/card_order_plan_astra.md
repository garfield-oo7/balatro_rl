# Can the network make each choice and still finish the turn?

**Build as written: 5/10.** I would keep B and the four separate treatments. Fix the following before building the affected arms.
I checked draft 2 against the source. Runtime frequency and effects on wins are unverified. I ran no training or evaluation.
Rust paths below refer to `native/crates/balatro_native/src`. Engine paths refer to the A2 job's `jackdaw-core/src`.

## Blockers

### M and J cannot enforce the stated undo rule

`MoveGuard` loses the original slot (`build_plan.md:63-65,113-119`). Both ABC moving A from 0 to 2 and
BAC moving A from 1 to 2 produce BCA and the same stored tuple. Their inverse destinations differ.
With two jokers, either drag restores the previous order. Masking both leaves no destination if Move is still offered.
The engine swaps neighbours in either direction (`action.rs:385-415`).

Store the previous source and destination. Reject every drag that restores the previous permutation, including the
other card's reverse drag for adjacent swaps. Derive From and Move from surviving destinations. Count both sorts
against the same four moves, or alternating sorts can reset the budget. Sort only in hand play (`action.rs:368-373`).
Expose positions and the count only. A raw `sort_id` reveals an original deck card's position in the sorted template
even face down (`run.rs:637-655,661-673`, compare the public encoding in `shop.rs:344-351`).

### T cannot always reverse Death's swaps

The last pack pick returns the hand to the deck before the step returns (`packs.rs:258-271,295-329`,
`action.rs:215-227`). The unconditional swap back in `build_plan.md:91-92` is then illegal (`action.rs:373-393`).
Track the two card identities internally and resolve both indices again after moving the source. For example,
moving A past C in ABC yields BCA, so the targets are now 1 and 2. Restore order only if the same hand remains,
including a first Mega pack pick or a held use. Test the closing pick separately.

### O can turn a legal play into a refused play under Cerulean Bell

Death copies the source's forced flag onto the target (`consumables/hand.rs:24-36,145-151`,
`consumables.rs:382-393`). When the forced card is the source, both copies can be forced. The engine checks
only the first in hand order (`action.rs:329-339`, `jackdaw-env/src/mask.rs:180`).
For hand [forced copy, forced source, X], playing slots 0 and 2 is legal. Putting X first leaves the source
at slot 1 as the first forced card, outside the play. This also applies with T off because ordinary Death
can copy the rightmost forced card (`table.rs:216-220,317-333`).

Check legality in the proposed final order. Mask each Next that leaves no legal completion and check PlayNow
against its actual completion. Include this case in the Bell test.

### Opening the shop gates can suppress every normal hand play

`v3_policy.py:81-89,208-216` uses the same phase test to gather rows and replace **all** logits with
`NEG` before writing row scores. Widening that test for T removes PlayHand and Discard scores. Neither
type gets a row (`shop.rs:862-867`). Conversely, M's proposed `shop_cards` are all zeros in hand play
(`shop.rs:845-859`, `rust_shop_view.py:395-399,475-476`). A2 stores only eight hand and eight joker rows
(`v3_shapes.py:12-23`), so O cannot always index the selected card in the base hand.

Keep whole-row replacement exclusive to shop and pack. Overlay T's scores only at its indices in hand play.
Populate public hand rows for T, M and O there. Define a safe overflow row for every pointer beyond capacity.
Write move scores after shop replacement, including Move itself. Explicitly allow the new entries through the
idle masks (`table.rs:300-310`, `balatro_wrappers.py:346-351`). Check legal logits on a mixed hand and in a pack.

### The recorders would count the choice before the engine executes it

O starts with a PlayHand index but finishes on a different type (`build_plan.md:76-77,101-109`).
`blind_recorder.py:105-124` reads the old or empty score on the first step and misses the committed play.
`native.rs:356-360,389-393` and `hand_features.py:333-340` also check the pre-order prediction too soon.
Reusing types 11 and 14 for target steps makes them look like uses or pack picks to `v3_eval.py:104-110,134-164`
and `rust_scripted_shop.py:1398-1416,2329-2340`. Type 14 can index the pack with a hand position.

Separate the policy selection from the committed engine action. Count each policy step once, but feed only the
commit to game recorders and visit accounting. Compute O's check after the swaps and before PlayHand, using the
chosen positions even if a fresh subsample would drop them (`table.rs:111-117`). Assert one score row per play
and one use per item across a multi-step choice.

## Council answers

1. **Keep both routes and lockstep parity.** Python already records the historical comparison and per-hand scores
   (`v3_eval.py:296-316`, `blind_recorder.py:105-124`). Compare the committed actions as well as masks and observations.
2. **Count ordinary PPO steps for this comparison.** Twelve extra steps multiply a later reward by
   `0.99^12 ≈ 0.886` and its contribution through the advantage estimator by `(0.99 × 0.95)^12 ≈ 0.479`
   (A2 `env.sh:34-37`, SB3 `common/buffers.py:425-435`), so interpret each result as including that delay.
3. **The corrected cap guarantees progress, but cannot prevent every loop.** Two different swaps on disjoint pairs,
   then the same two again, restore the order in four moves without an immediate undo. Count these cycles.
4. **Use equal PPO steps and report completed games per copy.** Training deals advance on reset
   (`env.rs:216-225`), so the arms share deal prefixes and can consume different counts. Pair results on the
   fixed evaluation deals (`v3_eval.py:304-310`).
