# Round 32 process note: why code review round 2 did not converge (24 Nov 2026)

AGENTS.md "Tests: the minimum, then run" asks for a written cause when review rounds keep changing code.

**What happened.** Code review r1 (Sol) returned FIX with 8 blocking items (B1-B8). Two fix children closed each
item against the probes r1 named. Code review r2 (a new Sol) reopened all 8: each named case now passes, but
new probes in the same families still pass coverage, for example:
- an unreferenced RNG blob in the public file;
- a dealt card's rank changed;
- a visit, helper identity or CashOut altered;
- an empty acceptance ledger that certifies;
- two offers competing for one unresolved row.

Probe saved as `facts/cr_sol2_probe.py` (it needs the fix A smoke output, which lives in the fix A worktree).

**Cause.**
1. The fix briefs listed r1's examples, so the fixes tested examples instead of properties. A checker that compares
   chosen fields lets every unchosen field through. A schema check that lists forbidden keys lets every unlisted key
   through.
2. Analysis items (B6, B8, the rules half of B7, the estimate definitions) were reviewed in the same round as the
   items that gate the identity batch. Every analysis finding held the batch, though the batch does not depend on
   them.
3. Interpretation points went into the fix round before they were frozen. Fix B started from A1 v1 and had to be
   steered to v2.

**Changes from round 3 on.**
1. Each fix is briefed as a property with a construction that makes the probe family fail by design:
   - the public reader accepts exact keys at every level and rejects unreferenced blobs (an allowlist, not a
     denylist);
   - coverage rebuilds each record from the trace and archive and compares whole canonical records;
   - the receipt is recomputed from the accepted files, never read from a summary.
   Each r2 probe becomes a regression test.
2. The work splits by what it gates:
   - **Capture head** (gates the identity batch and capture): B1, B2, B3, B5, the missing-parts receipt half of B4,
     the capture half of B7, and fix A points 3, 5 and 15.
   - **Analysis checkout** (gates only the Phase 1 counts): the rest of B4, B6, B8, the rules half of B7, the
     Phase 1 driver, and the frozen analysis definitions.

   The analysis code stays off the certified capture head, so the same-head guard does not force a second identity
   batch.
3. Amendment A2 (both seats) freezes the crash rule, the mask-read exception and the four analysis definitions
   before any brief that depends on them.
4. Review r3 gives a verdict per stage (identity, capture, gates). r3 is the last round for each half (AGENTS.md:
   a review passes on AGREE, at most 3 rounds, then the owner). If r3 is FIX:
   - The coordinator applies each required change whose acceptance is a named probe. The probe becomes a test.
   - Anything that needs judgment goes to Agam with options and a recommendation.
