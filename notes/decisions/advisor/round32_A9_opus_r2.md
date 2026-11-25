# Round 32 A9 council, round 2, Opus seat (25 Nov 2026)

Reviewer: Opus 5.5 (`claude-opus-5-5`), seat `opus`. Read-only review of `rust_port/round32/amendment_A9.md` v2. The
built-in advisor tool (Fable) was consulted before finishing. No games, no commits, 2 cores (`taskset -c 0,1`),
synthetic worlds only. Scratch scripts are in `jobs/a9_opus_r2/`.

## Verdict in one line

v2 is my round 1 replacement word for word. It blocks all five refusal routes found so far (Sol's probe, my two
worlds, Sol's two variants), and the positive control stays eligible. It is at least as strict as Sol r1's text at
every point. **Item 1: AGREE.**

## Reruns

`jobs/a9_opus_r2/rules.py` is the round 1 script, unchanged. Its `OPUS` column computes the v2 rule: the code's usable
E and plausibility answer, the v2 lower endpoint with the W bound, the augmented upper endpoint, and the direction
hull in both banks. `jobs/a9_opus_r2/sol_worlds.py` rebuilds Sol r1's two variants from Sol's prose. Floor 0.363029,
D = 4, W = 0 in every row, status `unresolved` in every row.

| World | Refused | A8 code | A9 v1 | v2 | What blocks v2 |
|---|---|---|---|---|---|
| Sol probe | no | no | no | no | lower 0.335 |
| Sol probe | one Small clear | **yes** | no | no | lower 0.335 |
| Positive control | no | yes | yes | **yes** | (eligible) |
| Positive control | one Small clear | yes | yes | **yes** | (eligible, lower 0.608) |
| Opus straddle | no | no | no | no | E straddles |
| Opus straddle | one Small clear | **yes** | **yes** | no | augmented upper 0.375 |
| Opus direction | no | no | no | no | E unusable |
| Opus direction | one Small clear | **yes** | **yes** | no | bank B hull not fixed |
| Sol direction (emax_all 0.93) | no | no | no | no | E unusable (A 0.050, B -0.100) |
| Sol direction (emax_all 0.93) | one Small clear | **yes** | **yes** (0.380) | no | bank B hull not fixed |
| Sol straddle | no | no | no | no | E [0.325, 0.375] straddles |
| Sol straddle | one Small clear | **yes** | **yes** (0.368) | no | augmented upper 0.375 |

The rebuilt Sol direction variant gives Sol's numbers exactly: banks 0.050 and -0.100 before, 0.100 in both after,
outside 0.330, A9 v1 endpoint 0.380. The rebuilt straddle gives Sol's E of [0.325, 0.375] before and 0.350 after. Its
outside ceiling is 0.043, not Sol's 0.060, because I guessed emax_all. The A9 v1 endpoint is therefore 0.368, not
0.385. It is still a flip under A9 v1 and still blocked by v2.

I reran `probes.py pilot_refusal_flip`. It still fails its last assertion against the current code, as recorded
(`facts/p2s2b_cr_sol2/pilot_refusal_flip.txt`). That is expected. The code still implements A8 item 3, not A9. Its
world is the "Sol probe" row above, and v2 blocks it.

## Q1. Is the item faithful to the frozen intent?

Yes. I checked the frozen text directly this round. Lever item 9 (`lever_decision.md:88`, quoted verbatim in plan 7
at `round32_plan.md:531`) says "add at most the ceiling from outside validated reach to that E when checking the gap".
Plan 6.5 (`round32_plan.md:489`) says "A gate stays unresolved when coverage can change the direction, the E floor or
the winner-risk check". Lever item 12 adds no condition. It picks at most one rule and applies item 9's eligibility. A7 item 12 needs usable E, a yes
plausibility answer, and a lower endpoint at the floor. A8 item 3 says a refusal that removes a harmful cell cannot
make a pilot eligible. Plan 7 keeps a rule unresolved when unknown mass can change a gate. v2 keeps every A7 item 12
condition and checks them over A8 item 1's subsets. It removes nothing.

**v2 against Sol r1's replacement.** They match except where v2 is stricter.
- **Lower endpoint.** The two are the same: the validated lower bound, plus min(0, lower contribution) over the
  coverage-case cells, plus the published ceiling less the coverage-case E_max. v2 adds the clamp order. Sol's text
  left it open.
- **Upper endpoint.** Sol asks that each set's bank A upper bound be below the floor. The largest is E's upper bound
  plus max(0, upper contribution) over the coverage-case cells, which is v2's test. They are the same. "E" in v2 is
  A7 item 12's E. In the code it is bank A (`r["E"]`).
- **Direction.** Sol asks that each set have usable E. v2 asks that each bank's hull over all sets have one fixed
  sign, and the two banks agree. The hull's ends are reached by actual sets: the set of cells with a negative lower
  contribution, and the set with a positive upper one. So v2 holds exactly when every set has usable E **and** every
  set has the same sign. The one exception is a hull end at exactly zero, which A7 item 4 already treats as not fixed. v2 fails a rule whose sign flips when coverage resolves. Sol's text would pass it. That
  failure fits plan 7: the unknown mass changes the direction gate.

## Q2. A more conservative reading?

**Removing coverage-case E_max from the plausibility answer too.** It cannot change eligibility. My round 1 argument
still holds. If the v2 lower check passes, then E's upper bound plus the outside credit is at least that endpoint,
which is at least the floor. So the stricter plausibility answer is yes whenever v2 says eligible. Sol r1 also found
it has weaker textual support. I would keep the published answer as A7 item 12 defines it.

I found no other reading that is both more conservative and equally supported. v2 already takes the stricter side of
the only point where the seats differed.

## Q3. Can the item change a status?

No. v2 changes only `direct_pilot_eligible`, and only from yes to no. The status branch in
`scripts/round32_p2_estimate.py` (after the K11 voucher call near line 930) never reads it. Every row above keeps
status `unresolved`.

## Why a refusal cannot create eligibility under v2

In round 1 I left this general claim open. This round I checked its premises in `scripts/round32_p2_estimate.py`.

- **A cell's E_max term does not move with a refusal.** A cell's N is the sum of its loss-strata sizes (line 535).
  The conversion comes from the Phase 1 input (line 404). Refusals enter neither. So the outside ceiling rises by
  exactly the term v2 subtracts, unless the ceiling was clamped at zero. If it was clamped, v2's credit goes negative,
  which is stricter.
- **A refused draw only widens bounds.** A loss draw with no value adds its weight to `miss`, and the bounds are
  (num - miss) and (num + miss) (lines 551-565). A clear draw enters only validation, through its AUC interval
  [k/D, (k + D - s)/D] (line 439), which widens as s falls. Clears do not enter E's bounds.
- **W does not fall.** A winner is charged its partial harm only when it is fully scored. Otherwise it is charged its
  full weight (lines 657-658). A refusal can only move a winner from the first case to the second.
- **A cell that a refusal unvalidates becomes a coverage case.** This is the premise that matters most. If such a cell
  became a plain unvalidated cell, its E_max would stay in the credit and its harm would vanish. It does not. A
  refused unit stays an entry with no score (lines 432-440), so it still counts in possible support (line 464). A
  validated cell already had support of at least 10, and its AUC lower bounds were at least 0.70. Its possible support
  stays at least 10, and the widened upper bounds stay at least 0.70, so the A7 item 2 test (lines 520-523) holds. In
  the probe world the refused Small cell shows pooled possible clears 10, observed 9, and `coverage_case` true
  (`jobs/a9_opus_r2/support.py`). I read the AUC-bounds step from the code's structure. I did not test it alone.
- **A refusal cannot newly validate a cell.** Observed support only falls and the AUC lower bounds only fall.

Given these facts, take a refusal that moves cell X from validated to coverage case. Its bounds widen from [lo, hi]
to [lo', hi']. The other cells keep theirs. Then:
- The lower endpoint falls or stays: min(0, lo') <= lo' <= lo, and the outside credit is unchanged.
- The augmented upper endpoint rises or stays: max(0, hi') >= hi' >= hi.
- Each bank's direction hull contains the old range, so an unfixed or mismatched sign stays that way.
- W does not fall.

A refusal inside a cell that stays validated, or one that was already a coverage case, only widens bounds. The same
three points follow. So each of the four ways to fail before the refusal still fails after it. Those are: unusable E,
E reaching the floor alone, a lower endpoint below the floor, and the W test.

## Roster effect (not blocking, repeated from round 1)

A8 item 1 says the non-Boss cells of K2, K4, K5, K7 and K11 can be coverage cases through their zero-allocation clear
frames. They may stay coverage cases for the whole of Phase 2. Under v2, those cells lose their E_max from the outside
credit. If they also have unscored or unallocated losses, their bounds are wide: an unallocated loss stratum adds
-size and +size (lines 543-547). Then they count their whole negative bound in the lower endpoint and widen the upper
and direction checks. These checks may block direct eligibility for those rules for the whole of Phase 2. I did not
size this against the allocation. Lever item 9's "at most" permits it, and A8 item 1 already accepted the same effect for the pass. Both
seats should accept it knowingly.

## Note for the build (not part of the item)

When the code follows A9, the probe `pilot_refusal_flip` should pass. I suggest that the build also adds the
straddle and direction worlds (mine or Sol's) as fixtures, plus the positive control, so that a "no" that blocks
everything fails a test. The worlds are in `jobs/a9_opus_r1/rules.py` and `jobs/a9_opus_r2/sol_worlds.py`.

## Item 1: AGREE

A9: AGREE
