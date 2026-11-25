# Round 32 amendment A8, council round 2: Opus seat

Seat: Opus 5.5 (high). Read-only except this file. No games, no commits. I opened neither `runs/round32_phase1/` nor
`runs/round32_phase2/`, and computed no Phase 2 score. I did not use `/tmp`. While looking for a Python setup I ran one
`find` for `.venvs` paths under my home folder. It matched nothing and opened no file, but it may have listed the
names of those directories in other checkouts.

**Read:** `round32/amendment_A8.md` (v2), and its diff from v1 (`git diff f409c1e2e 71f11cba3`); the round 1 reviews
`advisor/round32_A8_{sol,opus}_r1.md`; the Sol stage 2b review, its two AMENDMENT NEEDED items and its rulings on
calls 9 and 10; the probe `validation_drop_pass`; A7 items 1, 2, 4, 7, 10, 12, 18 and 19; my A7 r3 note
(`advisor/round32_A7_opus_r3.md`, "Other open choices", A); plan v4 sections 6.4, 6.5 and 7; build report calls 9, 10
and 14; the E3 tests; and the status and coverage code in `scripts/round32_p2_estimate.py` (lines 485-512, 753-890).

## Facts checked this round

1. **v2 is v1 plus my r1 text, and nothing else.** The diff changes the status line, replaces item 1's reason bullet
   with my r1 text, adds my r1 roster bullet, and replaces item 2's reading with my r1 text. Both landed verbatim.
2. **The code is unchanged since r1.** No commit has touched the estimator or the probe since `f409c1e2e`, and
   `git status` shows no edit to `scripts/` (the only untracked test file is `tests/test_round32_p2_stage2b_r1.py`,
   which is not under review). I did not rerun the probe this round: this box has no Python setup with NumPy. The r1
   result stands on unchanged code: full coverage gives E 0.325 (unresolved), one refused Small clear gives E 0.400
   (passes). Item 1's worst case is 0.400 + (-0.075) = 0.325, below 0.363029, so K1 stays unresolved.
3. **The alternative is the current code.** The failure branch (`round32_p2_estimate.py:880`) needs
   `emax_all["upper"] < FLOOR and not checks`. `checks["validation"]` opens whenever any cell is a coverage case
   (lines 777-781). Coverage cases count zero-allocation evidence (lines 506-509, `all_poss` and `P["possible"]`, build
   call 14). So any coverage case, zero-allocation or not, already vetoes a failure. Item 2 as drafted in v2 needs no
   code change. The draft that Sol chose in r1 would need new logic to split allocated from zero-allocation causes.

## Item 1. Pass rule over coverage cases: AGREE

- **Faithful.** Yes. Plan 7: unknown mass "is never dropped", and a rule "stays unresolved ... when that unknown mass
  can change a gate". In the probe, completing the refused clear validates Small and drops E below the floor. That is
  unknown mass changing the E floor gate. Plan 6.4 still fixes E on the validated cells, and item 1 leaves E's
  reported bounds alone. It adds a pass condition only.
- **The reduction is right.** Each added cell adds its own contribution. The worst subset for E adds every negative
  lower contribution. W is fixed, so the same subset is worst for E minus W. For direction a pass already needs a
  positive bank A sign, so the check is that each bank's worst-case lower bound is strictly above zero (A7 item 4:
  bank B at exactly zero cannot match). A validated cell cannot lose validation when allocated units complete, since
  A7 item 7 already requires the lower bounds to hold. Zero-allocation units do not activate the own AUC (A7 item 19).
  So the subsets cover every completion.
- **More conservative reading.** "Any coverage-case cell blocks a pass, whatever its sign." Plan 7 does not support it
  equally. A cell whose lower contribution is at least zero cannot move a pass check. It would also stop K2, K4, K5,
  K7 and K11 from ever passing. Sol r1 reached the same view.
- **Status change.** Passes to unresolved only, never the other way. The empty subset keeps every existing pass
  condition. It acts through refused or unfinished allocated units (the probe) and through the zero-allocation
  coverage cases of the five rules named in the roster bullet. v2 now states the second effect.
- **Item 1 and failure.** When the all-later ceiling is below the floor, E's upper bound is already below it on the
  validated cells (E is at most E_max on those cells). The E floor then fails on validated cells alone, not "only
  through coverage-case cells". So item 1 opens no new failure veto. The two items do not interact there.

## Item 2. Failure veto: AGREE (I accept the alternative, now the v2 reading)

Sol r1 chose the draft. Its two points, answered:

- **"A7 item 2 says the counterfactual changes reasons only; Opus r3 read it as an explanation only."** My r3 note A
  read zero-allocation frames as never opening the validation check. The freeze did not adopt that reading. A7 item 2
  took Sol r3's text, which puts zero-allocation evidence in the coverage-case counterfactual, and build call 14
  (accepted by Sol) counts it. So my r3 note no longer describes the frozen text and should not decide this item.
  More to the point, Sol already accepts that the coverage-case flag feeds the failure condition: call 10 and the E3
  six-refusal fixture veto a failure through that same flag (Sol's rulings on calls 10 and 14 both ACCEPT). A7 item
  2's "status unchanged" sentence is about the E floor explanation. It cannot tell allocated from zero-allocation
  causes, so it cannot ground the draft's split. My r3 note also said "Both readings change the reason only". That
  was written about which reason a row names, before anyone asked about the failure veto. It stays true on the frozen
  roster under v2, because no roster row can fail.
- **"Test whether completing the allocated evidence can resolve validation with zero-allocation evidence still
  unknown."** That test drops the zero-allocation mass from the adequacy question. Plan 7 says refused, unsupported,
  missing and unallocated mass "is never dropped". "Adequate coverage" is not defined as coverage the frozen allocation
  can supply. Both readings are open. The alternative claims less.
- **Why this is a clarification, not a change to A7 item 2.** The veto rests on plan 7 ("fails only when adequate
  coverage establishes") and A7 item 10, as call 10 already reads them. It does not use item 2's counterfactual to set
  a status. Item 2 only defines which cells are coverage cases. v2 uses that one definition for both A8 items.
- **Faithful.** Yes, as above. **More conservative reading.** This is the more conservative one. **Status change.**
  Only failed to unresolved, and only on synthetic rows. On the frozen roster every all-later E_max upper bound is at
  least 0.4011 (K12), above 0.363029, so no row can fail (r1 fact 2). By r1 fact 3 neither reading touches a pass.

## Clarifications to record at the freeze (not open objections)

None of these changes a status. I AGREE with or without them. A7 item 19 is the precedent for recording them.

- **Direction mass.** Item 1 says "the bank whose sign is not fixed". A7 item 2 says each bank with an open sign.
  Read: "each bank whose sign is not fixed". This changes reasons and details only.
- **Conversion.** Item 1's "its own E contribution bounds" are at the main conversion, as E's gate is (plan 7).
- **Precedence.** A8 governs where it says it amends or clarifies an A7 item or build call. A7 governs everything
  else.

## Note for the coordinator (outside items 1 and 2; does not block)

A refusal that un-validates a harmful cell can also make a direct pilot eligible. A7 item 12 makes a row directly
eligible when usable E's upper bound is below the floor and E's lower bound plus the outside-reach ceiling reaches it.
Un-validating a cell with a negative contribution raises E by that amount. It also moves the cell's E_max into the
outside-reach ceiling. Both make eligibility easier. In the probe itself nothing flips: refused E is 0.400, at or above
the floor, so the plausibility answer is no. With the Boss at about 0.30 instead of 0.40, full coverage gives E 0.225,
and the refused world gives E 0.300 plus a larger outside ceiling. Eligibility can then move from no to yes. I worked
this example by hand from the outside-reach code (lines 787-807). I did not run it. It is the same defect class as
the harmful-cell pass that Sol's review flags under its no-favorable-flip property.

This is not a status. A7 item 2 keeps "pilot eligibility unchanged" for its explanation, and item 1 is scoped to the
pass check. So I withdraw my r1 note "Item 12's pilot eligibility is unchanged" without this qualifier: item 1 leaves
eligibility unchanged, but the same refusal mechanism can still create it. If the coordinator wants it closed, one
sentence would do, in A8 or a later amendment before any pilot decision: "For direct-pilot eligibility, use E's lower
bound plus the sum of min(0, lower contribution) over the coverage-case cells, as in item 1." A wrong yes does not
make a false pass, since the pilot measures the effect itself. But only one pilot is allowed, so a wrong yes could
spend it.

## Notes for the build (not blocking, carried from r1)

- Before editing, check each "passes" assertion in `tests/test_round32_p2_stage2b.py` (for example `base_world`)
  against item 1. Record any flip as an item 1 consequence. Do not weaken the assertion.
- Item 2 needs no estimator change (fact 3). Add a synthetic fixture where the only coverage case comes from a
  zero-allocation stratum and the ceiling is below the floor, and assert "unresolved".

A8: AGREE
