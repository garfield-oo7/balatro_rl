# Round 32 amendment A2 v2 (24 Nov 2026): crash rule, capture mask reads, Phase 1 estimate definitions

**Source.** The fresh Sol code review r2 (`advisor/round32_code_review_sol_r2.md`) found five points where the frozen
plan v4 (sha256 3945a7c15515f20f...) is silent or ambiguous, and ruled AMENDMENT NEEDED on each. Each point could
change an admitted prefix, a gate or a reported exposure. Fix A point 5, the mask reads, got a FIX ruling with a
fallback exception text.

**What changed from v1.** v1 (sha256 e7d75f6d..., commit 3e83caa1f) quoted Sol r2's texts. Round 1 of the two-seat
review:
- Sol (`advisor/round32_A2_sol.md`): DISAGREE on items 1 and 2 and the disclosure, AGREE on 3-6.
- Opus (`advisor/round32_A2_opus.md`): DISAGREE on item 2's premise, item 3 and the disclosure, AGREE on 1, 4, 5, 6.

v2 takes seat text only, verbatim:
- **Item 1:** Sol's replacement. It is stricter than v1, which Opus agreed with.
- **Item 2:** Sol's replacement premise and rule. It is the stricter rule (no extra wrapper or network call), and it
  agrees with Opus's corrected premise.
- **Item 3:** Opus's replacement. It is Sol's v1 text plus a test that makes a rule unresolved when a coverage block
  could change its gate, so it is the more conservative of the two.
- **The disclosure:** Opus's replacement section, followed by Sol's paragraph on the chronology of A1.

The seats' non-blocking notes are not amendment text: Opus's "crashes twice" retry stop, and the clarifications to
item 4's draws (Opus: one set of draws per accepted k; Sol: include prefix deals with zero non-arrivals).

The texts below replace or extend the named plan clauses. Everything else in the plan and in A1 v2 stands. Items are
named by subject, because the review brief numbered fix B's open points one higher than the checked-in
`fix_report_B.md`.

## 1. A worker crash (fix A open point 3; plan section 10, first bullet, added after its first sentence)

> A worker crash before a checked result leaves that game unaccepted. Stop submissions, terminate in-flight work,
> charge elapsed active time and record an interrupted launch. Resume the same bound output if the remaining caps
> permit. If the caps prevent resume during production, use only the checked prefix under section 3.1. An interrupted
> identity batch still requires all 30 checked pairs before certification. A verified failure of an input pin bound to
> the pass, a capture isolation assertion, an archive mismatch or an on/off mismatch invalidates the pass. Reject an
> attempted resume with a different binding and leave the existing pass's disposition intact.

## 2. Mask reads at the capture boundaries (fix A open point 5; plan section 3.2, added after "...the network mask `m`)")

> At intermediate kind (b) points, the RR78 helper callback receives the snapshot and action. The helper's base mask
> is local to the rule module. If the final kind (b) point follows an RR78 step, the loop already computes a wrapper
> mask while resolving NextRound. At kind (c), the latest wrapper mask comes from the AO swap path, the RR78 step path,
> or the initial loop computation when neither helper stepped. The current recorder calls both bound mask methods
> again. The three Fix A smoke pairs passed on/off identity with those calls.
>
> Record the base table-prefix mask at each capture boundary. Copy it if it is already held for that boundary.
> Otherwise, copy it through the loop-supplied pure table-prefix read inside the capture isolation assertion. Record a
> wrapper mask only when the loop has already computed it for the same engine state. At kind (a), copy the network
> mask used for that decision. At scripted points the network mask is not applicable. Mark an unavailable wrapper mask
> not applicable. The recorder may make no additional wrapper or network mask call.

## 3. Blocked non-arrival games and the prefix (fix B, "blocked games past the prefix"; plan 3.1 "Capped stop", appended)

> For a rule, form the intersection of its required coverage fields and use the longest complete-deal prefix after
> the full field-checked census. Use weight 1 for arrivals and 1,000/k for non-arrivals in that prefix. Report
> coverage-blocked non-arrivals outside the prefix, with their original design weight, in a separate coverage ledger.
> Do not add those weights on top of the prefix extrapolation. If no usable prefix (k >= 1) or complete census exists,
> withhold the combined gate. Before a gate on that prefix is published as passed or failed, recompute it on the
> longest prefix of complete deals whose games are all accepted under section 3.1 (completed and archive-checked),
> regardless of the rule's coverage fields, with k' deals and 1,000/k' per non-arrival: once with every non-arrival
> that fails a required field counted as exposed (its archived terminal loss counted wherever any anchor in the rule's
> window could reach it) and once with it counted as unexposed. If either recomputation's pass or fail outcome differs
> from the gate's outcome on the field-checked prefix, the rule is unresolved, reason "incomplete coverage".

## 4. The bootstrap (fix B, "bootstrap"; plan 3.1 "Weights", replaces "Intervals resample deals with their copies (and any repeated target observations) together (2,000 bootstrap draws, seed 32)" for Phase 1 combined intervals; Phase 2 keeps the plan text)

> For Phase 1 combined intervals, hold all 341 census arrivals fixed at their observed contributions. Resample the k
> accepted prefix deals with replacement, k per draw, carrying every sampled non-arrival copy and its observations
> together. Use 2,000 draws, seed 32, and the same draws within each accepted prefix. Compute the 2.5th and 97.5th
> percentiles.

## 5. The ratio-calibrated sensitivity below the full prefix (fix B, "2.0236 below k = 500"; plan 3.1 "Weights", appended)

> Report the ratio-calibrated sensitivity for k = 500 using 2,659/1,314 per non-arrival. For an accepted shorter
> prefix, mark that sensitivity unavailable. Use the primary 1,000/k weights for the gate at every positive k.

## 6. K11's voucher-list share (fix B, "K11 list share can exceed 1"; plan 4.2 L_V, replaces the readout "list's share of K11's exposure")

> For the K11 descriptive list share, run an unrestricted voucher readout with the K11 affordability, reserve and
> legality tests. Attribute its first-anchor exposure to the selected voucher key. In each window report the share of
> that exposure attributable to L_V, with the same anchor, weights and horizon in numerator and denominator. For
> unresolved voucher identities give bounds or mark the share unavailable. Report the frozen K11 ceiling separately.

## Disclosure: Phase 1 data read since the freeze (adds to plan section 12)

Opus's replacement section, verbatim:

> The build smoke and the fix A smoke played and captured copy 1 of three `identity30.tsv` deals: 980052, 980254
> (twice in the build smoke, at `aaf4307d1` and `102370b54`) and 980607. These are Phase 1 sample games; 980607 copy 1
> is also an Ante 8 Boss arrival. On these games:
> - **The build report** shows the certain qualifying points per rule and window, decision rows by point kind
>   (34/14, 33/16/17, 59/28/23), offers tracked (82, 121, 206), the archived end cells (A5 Boss, A6 Boss, A8 Boss), and
>   bytes and seconds per game.
> - **Fix B** recomputed those points and found they match. It reported rows before and after coalescing (48 to 34,
>   66 to 51, 110 to 91), the mask-class counts at the build head (110 and 22, 93 and 18 table actions `unknown` at
>   kind b and c rows), R's scored pairs (all status `fail`), RR78 reroll spending (0, 90 and 164), and K11's horizon
>   ratio against `K11_any`: 2.9 in the mid window and 1.0 over all later cells. It computed the Phase 1 table and E_max
>   on 156 cells and reported only the match count (156 of 156). The coordinator did not see those values.
> - **Sol, code review r2**, the author of the six texts above, reopened the saved capture-off and capture-on files
>   of 980607 copy 1 and ran `facts/cr_sol2_probe.py` on them. The probe prints coverage failures under mutation,
>   the archive and captured CashOut counts, and the row's array fields.
>
> No other Phase 1 game has been played or read. The only Round 32 checkpoint files on Linux are these games; the
> campaign log has no Mac launch since the freeze, and the build and fix reports state no Mac access. Fix C may play at
> most 3 more smoke games of `identity30.tsv` (`fix_brief_C.md`). Their copy-deals are added here when played.
>
> Item 6 was written because the 2.9 ratio showed that the plan's "list's share of K11's exposure" can exceed 1. It
> is a descriptive readout and enters no gate or status. Items 1-5 depend on none of the values above. Items 3-5 are
> definitions that apply to every rule, and items 1-2 concern recovery and capture.

From Sol's replacement, verbatim, for what Opus's section does not cover (the two code reviews and the chronology of
A1):

> The two Sol code reviews used saved smoke captures for identity, coverage and negative probes. Fix B used the saved
> build captures and played no new games.
>
> Before A1 v2 froze, the build had computed the Phase 1 table and descriptive readouts on these three games. Its
> report published certain qualifying points by game, rule and window, decision and offer counts, and coverage, timing
> and size diagnostics. [...] No evidence in the review record shows a change to any frozen candidate, gate threshold,
> horizon or cap in response to these observations. The build's published counts predate A1 v2, so the earlier claim
> that no Phase 1 game or rule count existed before A1 is inaccurate.

**Correction to A1.** A1 v2's first line, "Written before any Phase 1 game or rule count exists", is inaccurate, as the
paragraph above says. A1 stays frozen as written; this note and the campaign log record the correction.

**Review.** Both seats rule AGREE or give verbatim replacement text, for at most 3 rounds. After that, the more
conservative text is applied and logged. This is round 2.
