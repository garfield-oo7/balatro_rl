# Round 32 amendment A5 v3 FROZEN (25 Nov 2026): R's trial trades and Fortune Teller

**Status.** FROZEN 25 Nov 2026 after council round 3: Sol `(ii)` (also accepts iii), Opus `(ii)` (also accepts i) (`advisor/round32_A5_sol_r3.md`, `advisor/round32_A5_opus_r3.md`). Option (ii) is adopted: A3 v3 item 2's first paragraph is replaced by the v2 text (section "v2"), followed by the fresh-validation-set paragraph of option (ii). The binding readings are in section "Freeze" at the end.

**Why now.** A3 v3 item 2 (frozen) makes a Check 2 evaluation unscorable when an R trial evaluates a board holding
Fortune Teller, and A3 item 3 makes an unscorable evaluation keep the replay gate from passing. The clause's base rate
was not sized before the freeze. Two facts, kept apart:
1. **Structural fact from a gate firing** (disclosure addendum item 4): one of the 20 replay firings has Fortune
   Teller on the shelf with a full board, so R trial-scores pairs that buy it. Under A3 v3 the gate cannot pass. The
   seats are not given that firing's pair statistics and must not open its records.
2. **Development evidence, Round 24 states only** (`facts/phase2_build_facts.md` section 12,
   `facts/phase2/ft_clause_probe.py`, `.out`; 1,350 games, 8,764 R evaluations at k = 0, Antes 4-6):
   - the clause applies to 2.59% of R evaluations (Fortune Teller on the board 1.12%, Satellite 0.03%, Fortune Teller
     in an eligible pair 1.44%);
   - in all 227 such evaluations, R's outcome, eligible pairs, chosen pair and next step were the same with
     `consumeable_usage` rebuilt empty and with it copied back (and the same as the raw state);
   - pair statistics changed in 13, only for pairs that buy Fortune Teller after a Tarot had been used (3-45% lower
     with empty usage), all "fail" either way;
   - inferred: a 49-evaluation gate meets the clause with probability about 40-50% before any gate data is seen, and
     the clause turns about 4% of Ante 7-8 firings into missing mass in scoring.
   - Caveat: the Round 24 arm used few Tarots; the Phase 1 baseline uses more.

**No other change.** A5 is the last change before the stage 1 freeze row. Anything else the gate finds binds under
A3 item 3. No other Check 2 evaluation has been or will be scanned for such conditions before the gate runs.

## Proposed replacement for A3 v3 item 2's first paragraph (coordinator draft; seats may replace it)

> An anchor holding Fortune Teller or Satellite is unscorable with reason "private history". Within a draw, the same
> reason applies if either arm acquires either joker. Stop that pair and retain its full draw weight as missing. An R
> trial that evaluates a hypothetical trade whose resulting board holds Fortune Teller or Satellite, without
> committing it, is scored with `consumeable_usage` as reconstructed and does not by itself make a state, a draw or a
> Check 2 evaluation unscorable; this is a declared approximation, and the pair statistics of such trials are
> reported as diagnostics. If R commits such a trade, the acquisition rule above applies. A recorded first decision
> that attempts to use The Fool, including BuyAndUse or a pack pick that uses it, makes the anchor unscorable with the
> same reason. Apply the same rule if either arm needs to test the legality of, select, preview, or execute a use of
> The Fool later in the horizon. Check these conditions before a decision can depend on the fabricated value. For
> Check 2, an evaluation that requires one of these unsupported operations is unscorable under item 3.

The second paragraph of A3 v3 item 2 (`consumeable_usage` empty, `last_tarot_planet` unset, recorded as an
approximation) is unchanged. Check 2 still compares all 49 evaluations under A3 item 3: a mismatch caused by this
approximation fails the gate.

## Options the seats weigh

- **A. A3 v3 stands** (default).
- **B. The text above:** a hypothetical R trial is scored at the reconstructed usage; committed acquisitions, held
  Fortune Teller or Satellite, and The Fool keep A3's treatment.
- **C. Exclusion** of affected evaluations from Check 2. The coordinator does not propose it: plan 6.2 says "at every
  R evaluation k", and it is the pass by exclusion A3 was written to prevent.
- Any other reading a seat writes as verbatim text.

The question that discriminates A from B: does plan 6.1's "a state whose required effect depends on ... private
history is unscorable" cover an R trial that is scored but never executed, whose only output is R's choice, which
Check 2 then compares against the record on merit?

## v2 (after round 1)

Round 1: Sol `A3 STANDS` (`advisor/round32_A5_sol_r1.md`); Opus `DISAGREE (replacement)` (`advisor/round32_A5_opus_r1.md`). v2 proposes Opus r1's replacement verbatim: it replaces A3 v3 item 2's first paragraph in full; scoring keeps A3's trial clause, and only Check 2 runs Fortune Teller trials and compares them on merit. The second paragraph of A3 v3 item 2 is unchanged. The default is unchanged: without both seats' AGREE by round 3, A3 v3 stands.

> An anchor holding Fortune Teller or Satellite is unscorable with reason "private history". In scoring, within a
> draw, the same reason applies if either arm acquires either joker, or if an R trial evaluates a resulting board
> holding Fortune Teller; stop both arms of that draw and retain its full draw weight as missing. A recorded first
> decision that attempts to use The Fool, including BuyAndUse or a pack pick that uses it, makes the anchor
> unscorable with the same reason. Apply the same rule if either arm needs to test the legality of, select, preview,
> or execute a use of The Fool later in the horizon. In scoring, check these conditions before a decision can depend
> on the fabricated value.
>
> For Check 2, an evaluation is unscorable with reason "private history" under item 3 if its decision state holds
> Fortune Teller or Satellite, or if it needs to test the legality of, select, preview, or execute a use of The Fool.
> As an explicit exception to the scoring rules above, an R trial in a Check 2 evaluation that evaluates a resulting
> board holding Fortune Teller or Satellite does not make that evaluation unscorable. The replay checker runs the
> trial with `consumeable_usage` and `last_tarot_planet` initialized as in the next paragraph. It compares the
> evaluation's outcome, eligible pairs, chosen pair and next resolved action with the record under item 3, including
> a recorded or reconstructed chosen pair that buys Fortune Teller or Satellite. A mismatch fails the gate. This
> exception tests the approximation; it does not license the approximation in scoring. Report the pair statistics of
> such trials as diagnostics. The gate report lists every Check 2 evaluation this exception applies to separately. It
> names firing `1:980607:16:111` as the case known before the gate ran, and states that A5 was adopted after that
> trigger was seen and after the coordinator had seen that firing's Fortune Teller pair statistics.

## v3 options for round 3 (the last)

Round 2: Sol `A3 STANDS` (`advisor/round32_A5_sol_r2.md`: v2's Check 2 comparison is a real test, but its
admissibility rule changed after a gate member was read; a narrower rule should be "frozen before inspecting a fresh
replay set"); Opus `AGREE` to v2 (`advisor/round32_A5_opus_r2.md`). Round 3 offers three texts. If both seats AGREE
to the same one, it is adopted; otherwise A3 v3 stands.

- **(i) v2 as written** (above).
- **(ii) v2 plus a fresh validation set.** Sol r1 and r2's "fresh replay set", made concrete by the coordinator. v2's
  text, followed by:

> The Check 2 exception counts toward a pass only if it also holds on a fresh validation set chosen and frozen before
> any of its members is read. The set is the first 20 R evaluations, in ascending SHA-256 hex of
> `round32-a5-fresh-v1:<firing key>:<k>`, among accepted Phase 1 RR78 evaluations in Antes 4-8 outside the six games
> of `rr78_replay20.tsv` whose eligible pairs include a buy of Fortune Teller or Satellite and whose decision state
> holds neither; all qualifying evaluations if fewer than 20. The replay checker selects them itself from the records
> and never prints a selected member's data before its verdict. Each member is reconstructed and compared exactly as a
> Check 2 evaluation under A3 item 3 with this exception, with bank A, draw 0, and the original deal and visit for R's
> estimator. The gate passes only when the 49 frozen evaluations and every member of the fresh set match and Check 1
> passes. A missing, unscorable or mismatching member makes the gate incomplete or failed under A3 item 3. The fresh
> set is reported separately, and it has no other use.

- **(iii) A3 v3 stands** (the default).

## Freeze (25 Nov 2026)

**Adopted text.** Both seats chose (ii). A3 v3 item 2's first paragraph is replaced by the two quote blocks of
section "v2" (Opus r1's text), followed by option (ii)'s quote block. A3 v3 item 2's second paragraph and every other
A3 v3 item stand.

**Binding readings, from the round 3 seat notes (each is the stricter of the seats' readings, fixed before any
member is selected):**
1. An empty fresh set leaves the prerequisite unmet: the gate is incomplete (Sol r3; Opus r3 flagged the gap).
2. "Fresh" excludes, before hashing, every copy-deal named in the Round 32 disclosure records (`disclosure_addendum.md`,
   A2's disclosure, A3's disclosure): copy 1 of 980052, 980254 and 980607, as well as the six replay games. Sol r3
   reads a selected row whose comparison data was already inspected as failing the freshness condition; excluding
   those rows from the population applies that reading without leaving a known-incomplete member in the set.
3. The gate report gives the fresh set's population definition and size, lists every evaluation the Check 2
   exception applied to (in the 49 and in the fresh set), names firing `1:980607:16:111` as the trigger seen before
   A5, and states that the coordinator saw its Fortune Teller pair statistics (Opus r1-r3).
4. The selector is tested before the freeze row on synthetic or Round 24 records only (Opus r3). It runs on Phase 1
   records only inside the gate run.
5. A5 is the last change before the stage 1 freeze row. Anything else the gate finds binds under A3 item 3.
