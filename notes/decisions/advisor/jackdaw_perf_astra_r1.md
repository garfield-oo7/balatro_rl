# Jackdaw 1.3.0 performance review

**BLOCKERS FOUND** in patches 4 and 5 and in the performance and verification claims. The goal is to speed up Jackdaw while preserving every observable result of `8a26e59a`.

I compared the five patch bodies with the commits through `8e7f7c4`. The diffs match. Core citations below are relative to `native/third_party/jackdaw/crates/jackdaw-core/src/` at that head, except where marked base. Native citations refer to `native/crates/balatro_native/src/`. The report and drafts are in `notes/decisions/upstream/jackdaw_perf/`.

This was a read-only review. I checked source, generated data, the golden file and existing release binaries' test inventories. The counterexamples below follow from the code. I did not build or run the simulator, benchmarks, test suites or evaluation.

## Patch 1. Snapshot export

**Blockers** None found.

**Non-blocking notes** The same numerical conversions and non-finite markers remain in `snapshot.rs:68-81`. Optional values, stickers and ordinary card facing survive the rewrite. Only the face-down area export forces front facing (`snapshot.rs:532-585,866-875,1028-1048`).

## Patch 2. Snapshot import, canonical encoding and card fronts

**Blockers** None found in the code.

**Non-blocking notes** The seen count includes present nulls once, excludes absent optionals and checks both stores before counting. Unknown keys still follow map iteration order. I found no changed error paths or extra-value handling (`snapshot.rs:107-246,340-379`). The hash sink preserves byte order across buffer boundaries, including the sorted fallback and number markers (`canon.rs:49-95,105-194`). I checked all 52 generated suit and rank pairs against the old key rule. Each maps uniquely (`card.rs:221-224,729-749`, `jackdaw-data/src/generated.rs:11478`).

## Patch 3. Setting the hand

**Blockers** None found in the code.

**Non-blocking notes** The first invalid, duplicate or out-of-area ID fails before either list moves. Slots retain their sort IDs. The remaining deck precedes displaced hand cards, and the facing, wheel, view epoch and forced-highlight updates match the original (`area.rs:764-818,868-873`, `debug.rs:317-351`, `game.rs:330-353`). The arena iteration order can change. Its consumers count, test membership or pick by sorted ID (`game.rs:420-435`, `round.rs:259-300`).

## Patch 4. RNG and state cloning

### Blocker 1. Copying state can preserve the destination's sign of zero

`state.rs:400-406,583-585,707-709` skips copying equal maps. Rust compares `0.0` and `-0.0` as equal. Put `-0.0` in the source's `consumeable_usage.totals["all"]` and `0.0` in the destination's otherwise identical map. After `dst.clone_from(&src)`, the destination's `to_bits()` returns zero. The base copies the source sign bit, giving `0x8000000000000000`.

The same problem affects `by_key` and numbers inside `modifiers` and `pool_flags`, including nested `LuaValue::Table` entries (`state.rs:125-132`). Import accepts these values (`snapshot.rs:88-91,1487-1493,1715-1719,1740-1760`). Both snapshot export and canonical encoding collapse signed zeros, so digest checks cannot catch this (`snapshot.rs:68-77`, `canon.rs:111-121`). Copy these maps unconditionally or compare every floating-point leaf by bits. The shortcut is safe for `orbital_choices` and `banned_keys`.

### Blocker 2. RNG equality now depends on shared storage

`rng.rs:546-550` returns true for shared stream maps without comparing their values. Construct `r` with `Rng::from_parts("S".into(), 0.5, HashMap::from([("x".into(), f64::NAN)]))`. On the base, `r == r.clone()` is false because the map compares NaN values (`rng.rs:541-546` at base). It is now true, while an independently constructed copy still compares unequal. Import accepts `{"$f":"nan"}` for a stream (`snapshot.rs:92-98,1822-1832`). Compare the underlying maps by value without the pointer shortcut.

**Non-blocking notes** I found no shared mutation in stream advancement, priming or tail caching (`rng.rs:615-632,663-724,732-743`), no loss of `Send + Sync`, no public signature break and no unsafe code.

## Patch 5. Scoring and hand operations

### Blocker 3. Scoring ignores passive jokers in an accepted snapshot

The old scoring code called `eval_cards`, `eval_flags` and `has_joker_center` (`scoring.rs:232,248` at base). The lookup searches **both** jokers and consumables by name and excludes debuffed cards (`cards.rs:32-37`). The new loop only scans jokers (`scoring.rs:239-250,281-285`). The public evaluation helpers still use both areas (`scoring.rs:126-143`).

Take a first Small Blind snapshot in `selecting_hand` with only an active, unmodified Splash. Move its object from `areas.jokers` to `areas.consumables`, keeping its unique sort ID. Import accepts this layout (`snapshot.rs:1769-1792,1911-1921`). Play a plain 9 and 2 with no held bonuses and level-one High Card. The base scores both for 16 chips. The patch scores only the 9 for 14 (`card.rs:1025-1033`, `jackdaw-data/src/generated.rs:11972-11976`). This is an edited-snapshot case. I found no normal shop route that puts Splash there. Four Fingers, Shortcut and Smeared Joker have the same lookup gap. Restore the original flag lookups or preserve both areas and name matching in the combined scan. Keep hook dispatch scoped to the original joker area.

**Non-blocking notes** I matched all 150 generated joker keys to their registrations and compared the 54 nonzero masks with scoring branches in `joker/batch_*.rs`. I found no missing current hook. The test at `joker/mod.rs:476-555` checks nonzero membership, so a wrong nonzero bit can pass. The held-card buffer counts effects per card and spills beyond 16 (`scoring.rs:480-555`). Mime needs an effect (`joker/batch_c.rs:456-466`). I found no additional change in effect order, copying, debuffs, queued mutations, retriggers, editions or seals.

A read-only enumeration of five-card rank multisets, including rankless cards, across both flags found no false straight rejection in 34,272 cases. I found no further issue for documented ranks, flushes, larger hands, tie order, validation before highlight mutation or short draws (`hand_eval.rs:263-435`, `action.rs:313-365`, `area.rs:989-1077`, `flow.rs:367-418`).

## Report and PR draft audit

### Blocker 4. The report attributes work to steps that skip it

`report.md:19-20,31,141-144` says V3 snapshots every step and treats the entire 20.7% shop share as removable. On a normal selecting-hand step, `native.rs:563-573` calls the helper, but `shop.rs:40,844-855` allocates output buffers and returns before the snapshot. Only Shop and PackOpening reach it. Encoding and allocation would remain even with direct reads. Separate the whole helper from the snapshot portion and reconcile the 32.3% and 35.9% baseline labels. Discard trials also skip hidden hands and exhausted discards (`native.rs:517-543`, `discard.rs:398-413`).

### Blocker 5. The drafts mix different operations and patch baselines

- `report.md:33-34,66,91-93,111-113,143` and `pr_drafts.md:63,82,104` mix fresh-clone timing, warmed `clone_from` counts and component estimates. The report's 2,630 ns and 1,366 ns are the fresh-clone totals minus 471.8 ns. PR 3 calls the former a measurement after `clone_from`. The baseline `clone_from` alone is listed as two allocations, while the combined play row lists four and the play alone also lists four. Show directly measured pairs with matching setup and distinguish estimates. A fresh clone copies allocated vectors (`area.rs:320-341`). A first play can reserve the queue (`game.rs:355-362`), a triggering joker can allocate (`scoring.rs:387-399`), and a Lucky Card can detach the shared stream map (`card.rs:1037-1042`, `rng.rs:615-631`). Zero allocations and a 15% gain cannot be generalized to `Scorer::play`, which also builds a JSON action and an owned result (`bounds.rs:194-204`).
- `pr_drafts.md:82-83,104-105` and `report.md:75-79,90-99` mix cumulative results with individual PR claims. For example, PR 5's 1,743 to 1,085 ns includes the clone changes in patch 4. The 254,277 to 271,349 steps/s pair is about 6.7% apart. The stated 9.6% uses 247,604 as its denominator. Label both endpoints by commit and reserve cumulative claims for the stack. PR 1 also cites the final stack's 184 passes (`pr_drafts.md:21`), including a test first added in patch 5.
- `report.md:55,87,146` needs narrower claims. A successful import with a modifier or orbital choice still formats paths (`snapshot.rs:1452,1491`). The 97% rejection rate has no stated hand distribution or count. The proposed early exit has no measurement supporting a further halving. Scope the first claim to the changed readers and label or remove the unsupported estimates.

### Blocker 6. Timing evidence cannot establish the claimed gains per patch

`report.md:24-36,47-50,58-60,65-68,75-80,90-116` gives point estimates and load averages without repeat counts, ranges, alternating runs or clear separation of sampled and unsampled timing. Neither the V3 driver, allocation benchmark, sample files nor their raw runs are supplied with the report. For example, the reported clone time moves from 369.7 to 407.6 ns without a further clone patch. The 2.7% rollout claim in PR 4 cannot be distinguished from run variation with this evidence.

Provide the drivers or reproducible commands, inputs, warmup, success counts and repeated unprofiled results per revision, or describe these as preliminary observations. Keep verification throughput separate. Upstream explicitly marks `--verify` as a correctness check (`jackdaw-env/examples/rollout.rs:10-12,121-131`). The loop also drops the cut reason at line 116. A refused action can become a counted truncated step (`jackdaw-env/src/env.rs:368-375`).

### Blocker 7. Verification claims exceed the evidence

`report.md:118-135` claims proof of bit identity. The 100,000-step checksum sums reward and the first observation and mask elements (`jackdaw-env/examples/rollout.rs:116-120`). Different scores or RNG states can share that sum. Even verification skips terminal snapshots. I confirmed the golden file SHA-256 and 1,330 native rows, including 72 resets with no reward. Observation and mask hashes contain the first 24 hex digits of SHA-256 (`notes/decisions/v3/v31/golden_v123.py:26-27,52-54,87-94`). The supplied files lack `verify_golden` and its output. Report what matched on these cases, supply the checker or its reproducible invocation and avoid claiming universal parity.

The existing release test binaries also contradict `report.md:127`. Listing tests with `--list` and `--list --ignored` in `native/target/release/deps` gives 17 test binaries, 66 tests and one ignored (`native/crates/balatro_native/tests/F_vector.rs:92-94`). That leaves 65 enabled, not the stated 64 passes across 18 binaries. Reconcile against the actual run log. The upstream inventory is consistent with 184 enabled and one ignored (`jackdaw-core/tests/perf.rs:57-59`). Listing tests alone cannot establish passes.
