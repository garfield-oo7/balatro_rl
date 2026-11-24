# Round 32 amendment A2 v4 FROZEN (24 Nov 2026): crash rule, capture mask reads, Phase 1 estimate definitions

**Source.** The fresh Sol code review r2 (`advisor/round32_code_review_sol_r2.md`) found five points where the frozen
plan v4 (sha256 3945a7c15515f20f...) is silent or ambiguous, and ruled AMENDMENT NEEDED on each. Each point could
change an admitted prefix, a gate or a reported exposure. Fix A point 5, the mask reads, got a FIX ruling with a
fallback exception text.

**History.** Every text below is a seat's text, verbatim.
- **v1** (sha256 e7d75f6d..., commit 3e83caa1f) quoted Sol r2.
- **v2** (sha256 85ceb67e..., commit 428a169ca) took seat texts after round 1: item 1 Sol, item 2 Sol, item 3 Opus,
  and the disclosure Opus plus Sol's chronology.
- **v3** follows round 2 (`advisor/round32_A2_sol_r2.md`, `advisor/round32_A2_opus_r2.md`). Both seats AGREE on items
  1, 2, 4, 5 and 6, which are unchanged from v2.
  - **Item 3:** Sol's round 2 replacement. Opus agreed with v2's item 3. Sol's text keeps Opus's archive-checked prefix
    and its two scenarios, and extends the same test to the failed status under the all-later ceiling and to Phase 2
    roster eligibility, so it is the more conservative text.
  - **Disclosure:** Opus's round 2 replacement, with its fix A bullet replaced by Sol's round 2 fix A bullet, which is
    the fuller one. Opus's text meets Sol's two requested edits: fix A's qualifying walks, and item 2's reliance on the
    smoke on/off identity. It has no elision.

- **v4 (FROZEN)** follows round 3 (`advisor/round32_A2_sol_r3.md`, `advisor/round32_A2_opus_r3.md`). Both seats AGREE
  on item 3 and on everything else except one paragraph of the disclosure. Both seats name the same replacement for
  that paragraph, Sol's text, which claims only what the recorded launches and reads show. v4 applies it verbatim.
  Opus asked that the paragraph after it (items 6, 2, 1 and 3-5) keep v3's text, and Sol proposed no change to it.

**Not amendment text.** Item 2 needs three changes in fix C, which both seats name:
1. Drop the recorder's wrapper re-read (`round32_capture.py:450-451`).
2. Have the loop keep the wrapper mask it already computes and pass it in at the last kind (b) row and at kind (c).
3. Make the `masks` coverage check accept "not applicable" for the wrapper layer where item 2 allows it, and still
   require it at kind (a).

The seats' non-blocking notes are also not amendment text: a stop after two crashes of the same game, and one set of
draws per accepted k that includes deals with zero non-arrivals.

The texts below replace or extend the named plan clauses. Everything else in the plan and in A1 v2 stands. Items are
named by subject.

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
> withhold the combined gate.
>
> Before declaring a Phase 1 gate outcome, a failed status under the all-later ceiling, or Phase 2 roster eligibility,
> check whether coverage could change that decision. Recompute on the longest prefix of complete deals whose games are
> all completed and archive-checked under section 3.1, regardless of the rule's coverage fields. Keep the same census
> at weight 1 and use 1,000/k' per non-arrival for those k' deals. In one recomputation, count each non-arrival that
> fails a required field as unexposed. In the other, count it as a possible appearance for its copy and deal. In that
> upper scenario, count its archived terminal loss toward each applicable ceiling when any anchor in the rule's window
> could reach it under that ceiling's reach definition. Count the game at most once per ceiling. Preserve section 4.1's
> certain and possible bounds for all other games. Apply the frozen section 7 gate, the section 3.4 and section 7
> all-later failure criterion where applicable, and the section 6.5 scoring roster test to both scenarios. If a
> determinate decision on the field-checked prefix changes or becomes indeterminate in either scenario, withhold that
> decision and report the rule as unresolved, reason "incomplete coverage". The scenario that counts blocked games as
> exposed can only establish that a decision is unresolved.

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

> The build smoke and the fix A smoke played and captured copy 1 of three `identity30.tsv` deals: 980052, 980254
> (twice in the build smoke, at `aaf4307d1` and `102370b54`) and 980607, identity walk positions 1, 4 and 13. These
> are Phase 1 sample games; 980607 copy 1 is also an Ante 8 Boss arrival. On these games:
> - **The build report** shows the certain qualifying points per rule and window, decision rows by point kind
>   (34/14, 33/16/17, 59/28/23), offers tracked (82, 121, 206), the archived end cells (A5 Boss, A6 Boss, A8 Boss), and
>   bytes and seconds per game.
> - **Fix A** checked archive replay, on/off identity and coverage on its smoke captures, reported timing and size
>   diagnostics, and exercised every rule and window's qualifying walk on those captures.
> - **Fix B** used the saved build captures and played no new games. It recomputed the certain points and found they
>   match. It reported rows before and after coalescing (48 to 34, 66 to 51, 110 to 91), the mask-class counts at the
>   build head (110 and 22, 93 and 18 table actions `unknown` at kind b and c rows), R's scored pairs (all status
>   `fail`), RR78 reroll spending (0, 90 and 164), and K11's ratios against `K11_any`, in its words "the mid-window
>   horizon ratio is 2.9, while the all-later ratio is 1.0" (`fix_report_B.md`, open point 5). It computed the Phase 1
>   table and E_max on 156 cells and reported only the match count (156 of 156). The coordinator did not see those
>   values.
> - **The two Sol code reviews** used saved smoke captures for identity, coverage and negative probes. Sol code review
>   r2, the author of the six texts above, reopened the saved capture-off and capture-on files of 980607 copy 1 and ran
>   `facts/cr_sol2_probe.py` on them. The probe prints coverage failures under mutation, the archive and captured
>   CashOut counts, and the row's array fields.
>
> The recorded Round 32 Phase 1 launches and reads cover these three unique copy-deals. The Linux checkpoint inventory
> and host ledger agree with the reports. The campaign log records no Mac launch since the freeze, and the build and fix
> reports record no Mac access. Fix C may play at most 3 more smoke games from `identity30.tsv` under `fix_brief_C.md`.
> Add their copy-deals and what was read here when played.
>
> Item 6 was written because the 2.9 ratio showed that the plan's "list's share of K11's exposure" can exceed 1. Its
> replacement uses a common anchor and attributes a subset of one denominator, a definition that applies at any
> observed ratio. It is a descriptive readout and enters no gate or status. Item 2 cites the on/off identity of the
> three fix A smoke pairs as evidence that loop-supplied reads inside the capture isolation assertion leave play
> unchanged. Its rule keeps the base read and removes the wrapper re-read, and the identity batch at the fix C head
> tests the code it permits. Items 1 and 3-5 depend on none of the values above: items 3-5 are definitions that apply
> to every rule, and item 1 concerns recovery.
>
> Before A1 v2 froze, the build had computed the Phase 1 table and descriptive readouts on these three games. Its
> report published certain qualifying points by game, rule and window, decision and offer counts, and coverage, timing
> and size diagnostics (build report commit `f58436cf2`, 06:12Z; A1 v2 commit `12b363d60`, 06:24Z, 24 Nov 2026). No
> evidence in the review record shows a change to any frozen candidate, gate threshold, horizon or cap in response to
> these observations. The build's published counts predate A1 v2, so the earlier claim that no Phase 1 game or rule
> count existed before A1 is inaccurate.

**Correction to A1.** A1 v2's first line, "Written before any Phase 1 game or rule count exists", is inaccurate, as the
paragraph above says. A1 stays frozen as written; this note and the campaign log record the correction.

**Review.** Both seats rule AGREE or give verbatim replacement text, for at most 3 rounds. After that, the more
conservative text is applied and logged. Round 3 was the last. A2 v4 is frozen with both seats' texts.
