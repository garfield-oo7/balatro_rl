# Stage 3 fresh review — round 3, GPT-6.1-Sol

Reviewed `4ce572b` (includes `0d8bd7c`), 10 November 2026. Read-only except this report. Local diagnostics used `taskset -c 3,4`, `OMP_NUM_THREADS=1`, disabled bytecode and pytest cache writes; no installs, commits, pushes, panel/pilot games or `data/` writes.

**Round 2's objection is resolved. Stage 3 meets its A gate under the owner's A8–A10 amendments. Admit the four narrowly bounded rule-fix classes from round 1; retain its two accepted limits. No open objection.** This does not certify deferred T, readouts, BC work or pruning as completed, or authorize activation of `main` by itself.

## Hook reconstruction

- `scripts/rust_scripted_shop.py:514-532,916` now passes the pre-step live game into the Hook probe and transports the resulting count through the existing one-use action metadata. `scripts/rust_shop_state.py:397-410` applies the same test-before-decrement loop to explicit and forced discards. Both observe routes consume it. The seed 794904 case retains exactly `1.015 - .01`, approximately **1.005**, after removal.
- The clone is a valid count instrument on the supported game paths. Rust `blind.rs:338-375` queues Hook discards before scoring and selects at most two remaining held cards. `joker/batch_d.rs:675-688` changes Ramen only on a non-Blueprint discard context. Setting its clone value to 1000 keeps it alive; its later scoring contribution may change whether the clone wins, but cannot change the earlier Hook selection or add another Ramen decrement. Other discard handlers do not change Ramen's ability. The fixed .01 decrement is easily distinguished for counts 0–2 by the rounding at `rust_shop_state.py:395`.
- Snapshot RNG is preserved, not independently reseeded: upstream `snapshot.rs:829-835,955,1297-1302,1448` exports and restores the stream map, seed and hashed seed. The engine action is reconstructed against the cloned state. Runtime highlights are not serialized, but this legal PlayHand supplies its selected card indices explicitly; the Hook uses the remaining hand and its serialized RNG.
- Local verification: **7 seen-joker regressions passed**, including both Hook observe routes and no-Hook/disabled-Hook controls. Eight additional probes used seed 794904 with **0, 1, 2 or 7 cards remaining after play**, each alone and with Green Joker, Castle, Trading Card and Yorick. Counts were exactly `min(2, remaining)`; retained Ramen values were correct. Every probe asserted the live snapshot, including RNG, unchanged by `note_step`, then exact full-snapshot equality between the real action and an unmodified snapshot-round-trip replay.
- Cost is confined to PlayHand with a held seen joker, then an active Hook and a held seen Ramen (`rust_scripted_shop.py:527-528`, `rust_shop_state.py:381-390`). There is no clone on ordinary plays or disabled Hook. A8's documented exception is justified: the engine exposes neither the hooked count nor the removed joker's final dict, and round-end pile cleanup defeats a pile-growth count.

## Removal sweep and gate

I checked the section-7 sweep against the Python removal callers and handlers, including Hook, selling-self, consumable destruction and round end. Its three reconstruction contexts are sufficient: explicit Ramen discard, Hook Ramen discard, and Madness/Dagger at blind select. Other self-removers test before decrement or only roll/save; selling-self does not mutate the seller; Hex/Ankh victims leave before consumable notifications. Gift Card's round-end cost bumps are applied **after** removals (`engine/game.py:2007-2046`), so they do not require reconstructing a removed victim's costs. No additional same-step retained-state defect found.

I read the requested builder notes and recorded gate evidence. `out_4567/seenfix2/p0.log`–`p3.log` total **21 passes**, including the complete decision file; `DONE` omits p3 from its summary, but p3 itself records its pass and exit 0. Earlier coordinator evidence retains round 1's qualifications: the initial dict suite had one failure, separately rerun; the API short-node failures were fixed by 2bd4fba and the entire eight-test lookahead file rerun. These are recorded runs, not suites rerun by this reviewer.

Together with rounds 1–2: **G21 Seeing Double/Smeared, G17 Satellite, G22 8 Ball room-before-roll, and G23's end-of-round normal/odds correction remain admitted only within round 1's source-bounded scopes and controls.** Arm B pack picks remain covered by regenerated complete rows rather than per-decision records; Stone re-centring remains restricted to one-hand deck-value scoring without round end. A9 permits game-level divergence while preserving per-decision exactness. The Ramen correction removes the outstanding port defect rather than adding another rule-fix admission.

Verdict: AGREE

No objections.
