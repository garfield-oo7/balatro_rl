# Fast scorer parity and reproducibility review

**BLOCKED — 5 blockers**

I reviewed the working tree on `98edb120` against jackdaw `02635fb9`. The first two findings concern imported or synthetic states. I found no evidence that they occurred in the recorded games. The score examples follow from code inspection and binary64 arithmetic. I ran no builds, training, or evaluations.

Paths below use `native/crates/balatro_native/src/` for the wrapper, `native/third_party/jackdaw/crates/jackdaw-core/src/` for the engine, `notes/decisions/v3/perf_jackdaw/` for results, and `/tmp/perf_jackdaw_bench/phase3/` for logs.

## 1. The compiler accepts custom abilities that change the score

`fast_scorer.rs:219-220` promises exact results on mutated snapshots. The snapshot reader accepts all three fields below at `snapshot.rs:490-495`. The checks at `fast_scorer.rs:255-264` miss the following cases. Each example uses level-one High Card on a Small Blind with no other effects.

- **Midas Mask.** Play a base King with `ability.bonus = 30`. The compiled scorer caches 40 chips, changes only the enhancement, and scores 45 including the hand (`fast_scorer.rs:267-274,2448-2457,2506-2507`). Jackdaw converts the King to Gold, resetting the ordinary bonus and preserving the permanent bonus. It scores 15 (`joker/batch_b.rs:533-543`, `pools.rs:345-351`, `card.rs:857-864,1031-1038`).
- **Hiker.** Play a red-seal Three with `p = perma_bonus = 0.49999999999999883`. After the first trigger, chips are `8.499999999999998`. Jackdaw adds `3 + (p + 5)` on the repeat and reaches 17 (`joker/batch_c.rs:132-136`, `card.rs:1031-1038`). The compiled path adds `(3 + p) + 5` and reaches `16.999999999999996`, which floors to 16 (`fast_scorer.rs:2554-2562,2708-2709,3007`). The fuzzer uses only multiples of five at `../tests/fast_scorer_parity.rs:1243`.
- **Joker.** Give ordinary `j_joker` its usual +4 Mult and set `ability.x_mult = 2`. Jackdaw applies the shared multiplier first and returns 2 Mult (`02635fb9` `joker/mod.rs:421-429,446-461`). The compiled opcode adds four and returns 5 Mult (`fast_scorer.rs:1690,2847`).

Reject unsupported ability values before compilation or reproduce the engine's updates and operation order. Add these three cases to the differential tests.

## 2. Erosion counts too few cards

`fast_scorer.rs:1455-1458,1708-1713` counts only cards in areas. Jackdaw explicitly excludes pending stones from that iterator (`game.rs:436-440`) but includes them in Erosion's count (`joker/api.rs:192-198`, `joker/batch_b.rs:152-155`). A snapshot with starting size 52, 51 cards in areas and one pending stone gives an extra +4 Mult only on the compiled path. The importer accepts that list (`snapshot.rs:1904-1907,1949-1954`). Use `game.playing_card_count()` for Erosion or reject nonempty pending lists.

## 3. Public discard scratch can reuse the previous hand

Run direct bounds and cached discard on A, then use `score_bounds_v2` and the same discard scratch on a different hand B of equal length. The first discard takes the board but leaves `valid` true (`bounds.rs:735-747`). The second bounds call has no scratch to invalidate (`bounds.rs:1190-1194`). Cached discard accepts A's hand by length, builds A's keep sets, then scores A's kept cards with B's draws (`discard.rs:440-452,511-527,593-606,617-624`). Recompiling B at `bounds.rs:752-753` leaves the old hand in place.

The normal `NativeEnv` path refreshes the cache each step (`native.rs:723-729`, `bounds.rs:1309-1313`). Make the shared state a single-use input tied to the matching bounds, or keep that path private and invalidate scratch on standalone calls. Cover early exits before the board is taken.

## 4. The headline overstates training-loss parity

`results.md:3,9` associates the fastest B1+B2 rates with bit-exact loss parity against main. I compared all logged losses by workload, repetition, training seed and update. Only 8 of 336 `p3_b1b2` losses match main. For example, `train_matrix/100m_3c/0_main/s1.time.json:89` records `0.2704746425151825`. Both `train_matrix/100m_3c/0_p3_b1b2/s1.time.json:89` and `train_threads/100m_3c/0_p3_nt2_amx2/s1.time.json:89` record `0.2704780101776123`.

All 1,008 comparisons actually specified at `results.md:157` and `SUMMARY.md:53` match. State those limits in the headline. The exact candidate matches main at 75,397 steps/s. The 77,805 and 79,686 steps/s configurations match the B1+B2 control.

## 5. The published patch commands fail

I reproduced `No such file or directory` at `results.md:165-166`. After `git -C native/third_party/jackdaw`, the path `../../notes` resolves under `native/`. Use `../../../notes` in both commands. The saved patch matches the upstream working diff byte for byte. The corrected path passed both forward `git apply --cached --check` against the clean index and reverse `git apply --reverse --check` against the patched files.

## Non-Blocking Notes

The replay and training rates agree with the logs and the same-compiler controls in `SUMMARY.md:3-6,19,42-46,59-61`. The 391 included power readings were on AC. The excluded CPU run ended on battery (`eval_v3_smoke_1000/power.jsonl:9-10`), as disclosed at `results.md:144`. I found no separate blocker in the binding's dirty spans, boxed events, or memo collision handling.

## Re-Check Verdict

**BLOCKED — 2 blockers**

The existing release binary passed `oracle_b_astra_blocker_regressions`, including 5a–5c. Two cases remain by code inspection. Neither establishes a mismatch in the recorded games.

- **#1 remains open for copy jokers.** Repeat case 3 with a lone Blueprint and `ability.x_mult = 2`. With no target, `fast_scorer.rs:1206-1209,1539-1550` emits `NoOp` before the check at line 1599. Jackdaw still applies Blueprint's own multiplier (`joker/mod.rs:451-482,505-517`). A base Two scores 7 compiled and 14 in Jackdaw. Check each active joker's own ability before resolving copies. The Midas, Hiker and ordinary Joker guards cover the original examples.
- **#3 remains open when IDs stay the same.** In 5c, clone A as B and change only `gb.gs.areas.jokers_mut()[0].ability.mult` from 4 to 9 before computing standalone B bounds. The signature is identical (`bounds.rs:679-704`). Cached discard accepts A's board (`discard.rs:457-465,610`), so its ratios use +4 instead of +9 (`fast_scorer.rs:1743`). The current 5c changes hand IDs. Restrict board sharing to the paired internal call or verify all scoring inputs. Entry invalidation and the `menu_dirty` error paths look correct.

**#2, #4 and #5 pass.** Erosion includes pending cards. The logs confirm all 1,008 same-mode loss matches and 8 of 336 B1+B2 matches against main. The documented patch path passed forward `--cached --check` and reverse `--reverse --check`. I found no separate new blocker. No build or benchmark ran.

## Final Re-Check Verdict

**PASS — 0 blockers**

- **#1 closed.** The compiler checks each active joker's own `ability.x_mult` before copy resolution can emit `NoOp` (`fast_scorer.rs:1543-1591`). Case 3b confirms that a lone Blueprint with ×2 and a base Two scores 14, matching Jackdaw bit for bit.
- **#3 closed.** Only the paired path can reuse a compiled board. Public cached discard clears the board and memo before any early return (`discard.rs:445-530`). `NativeEnv` invalidates the cache after the discard block, even when it skips the menu (`native.rs:790-805`). Case 5d keeps all IDs fixed and changes Joker's Mult from 4 to 9. The ratios change, and the reused scratch matches fresh scratch on the seed, probabilities, and ratios.

I ran `oracle_b_astra_blocker_regressions` from the existing release binary. It passed both cases. I found no new blocker in the reviewed paths. No build or benchmark ran.
