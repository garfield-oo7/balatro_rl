# Shop25 A1 council review, Sol round 2

GPT-6.2-Sol reviewed A1 r2 at `2baa34ca9`. The code and tests match `14aac3c80`.

## Accept the computed Stage B size

Accept 1,250 deals, 964000 through 965249 inclusive. Recomputing from the committed Stage A sizing record gives the same `N = 1250` and `BLOCK_AMENDMENT` status. The frozen 1,000-deal trigger still applies, so the adoption log must precede any production launch. The recorded Mac allocation is a projection from 07:19 SGT. Under Explain the Number, the remaining time and whole chunks that fit before 14:00 SGT determine the allocation at launch. [Sizing record](../round25/stageA/sizing.json), [frozen plan §5](../shop25_plan.md#5-stage-b-confirmation-under-the-reference-hand-player), [A1 r2](../round25/amendment_A1.md).

## Round-one objections resolved

- **Sol B1 and Opus B1.** Both `validity` and `stage-b` call `block_of()`. I checked the committed `sizing.json` directly. The checker refuses it without confirmation and returns `range(964000, 965250)` with a test reference. The sizing file retains SHA-256 prefix `a6a39127`. The fixture covers the missing reference, a populated `deals` field, out-of-range sizes, and the original sizing cases. The checker treats the reference as operator-supplied provenance. The adoption row supplies the actual approval and records the exact size and block. Both commands record the reference in their JSON. [Checker](../../../../scripts/shop25_check.py#L198), [sizing fixture](../../../../tests/test_shop25_check.py#L537).
- **Sol B2.** A1 requires both approvals, the adoption row, minimum tests at the launch head, the same pushed head on both job copies, and a committed manifest before launch. The frozen plan's model and wheel pins apply. The guard reserves deals 965000 through 965249 for the two Stage B arms with the B flag. The panel's inclusive range check refuses 965250 with B, and the guard permits ordinary use at 965250. The partition covers all 1,250 deals exactly once, with one active owner and a distinct output path for each chunk. Linux's lowest chunk absorbs the remainder. At 14:00 SGT the Mac job stops, and unfinished chunks move whole to Linux with new paths. A later Mac launch on AC may take whole unstarted chunks after the reassignment is committed. Stage B validity takes the reconciled manifest and checks exact coverage against complete results. [A1 r2, items 3–5](../round25/amendment_A1.md#proposal), [guard tests](../../../../tests/test_shop25.py#L153), [manifest check](../../../../scripts/shop25_check.py#L352).
- **Opus B2.** The diff from `c816ced66` to `2baa34ca9` changes the Stage B reservation constant and comment in `rust_scripted_shop.py` and the flag help in `rust_shop_panel.py`. The diff for `replacement_rule.py` is empty. I verified the live R and RR digest prefixes `1a1ade4a` and `c0a5989a`. This satisfies A1's condition for carrying forward the smoke and cross-machine identity evidence. [Production guard](../../../../scripts/rust_scripted_shop.py#L223), [panel flag](../../../../scripts/rust_shop_panel.py#L625).

## Verification

Prove It Works guided the direct check of the committed sizing record and the requested test selection against the reviewed checkout. I limited pytest to two CPUs and disabled its cache and Python bytecode writes.

```sh
PYTHONDONTWRITEBYTECODE=1 taskset -c 0,1 ~/.cache/jdvenvs/py-rust023/bin/python \
  -m pytest -q -p no:cacheprovider tests/test_shop25_check.py tests/test_shop25.py \
  -k "guard or flag or check or identity_and_streams"
```

Result was 34 passed, one skipped, and 10 deselected. The skipped test is the real-games check.

VERDICT: AGREE
