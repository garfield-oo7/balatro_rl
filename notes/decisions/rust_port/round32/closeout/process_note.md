# Round 32 process note: why the build took so many review rounds (close-out, 26 Nov 2026)

Round 32's Phase 2 filed 46 advisor seat reports. The branch holds 330 reachable commits from `3f68a6bff` through this
note, 197 of them since the Phase 1 hand-off. The Phase 2 scoring run charged 8,459 s (about 2 h 21 min; 2 h 22 min
with the timing launch) on the Mac and resolved nothing. This note records why, for the next design. It is a post-mortem, not a verdict on any
one reviewer.

## What happened

- **Every stage went to three code-review rounds.** Phase 2 stage 1, stage 2a and stage 2b each took Sol's maximum of
  three rounds. Each round found real defects, mostly in input validation of artifacts the code itself produces
  (receipt provenance, ledger snapshots, JSON types, the D-log keys), and each fix opened new edges for the next round.
- **Seven amendments (A3-A9), most at three council rounds.** Each amendment settled a reading the frozen plan did not
  settle: missing data, coverage cases, pilot eligibility. A9 alone took three Sol + Opus rounds to close refusal
  routes in direct-pilot eligibility, a decision that in the end applied to no rule.
- **Tests-first children doubled the hops.** Every FIX became a tests-only child, a coordinator ruling, then a fix
  child. Consistent and auditable, but a one-line fix (the r3 type-sensitive comparison) cost two children.
- **The measurement could not succeed for five of six cells, and nobody checked before the freeze.** The roster said
  the saturated winner reserves left the other cells unable to validate. The allocation-only AUC ceiling per cell,
  a cheap pre-freeze number (Sol's result review computed it in minutes), was never computed. The review effort went
  into making the estimator airtight for cells that had no data.

## Rules for the next same-state design

1. **Make feasibility the first design gate.** Before the freeze, compute for each target cell at the frozen
   allocation: the minimum label support, the attainable pooled and own-rule AUC bounds (allocation-only, every pair of
   two allocated units credited), and the best possible rule-level ceiling after winner charges. Check a plausible
   missing-draw width separately. Drop or re-allocate cells that cannot pass; if no cell can pass, do not build.
2. **Spend review where the outcome can move.** Rank reviews by whether a finding could change a status. Low-impact
   malformed-input cases get one review round and a named-probe rule, not three. Keep full review of cross-stage
   provenance, acceptance and refusal, where a defect could admit the wrong evidence.
3. **Amendments for cases that can occur.** Before a council round on an edge reading, check with the frozen
   allocation whether any rule can reach the case. A9's pilot eligibility needed a usable E, which no rule could have.
4. **Keep tests-first, merge the hops for one-line fixes.** A probe-named fix under 10 lines may go to one child that
   commits the red test, then the fix.
5. **Machine identity.** Pin a stable host identifier, not the network host name, which changed with the owner's
   Wi-Fi and forced a re-record (25 Nov).
