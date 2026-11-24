DISAGREE

# Round 32 amendment A2 v2: Opus council seat, round 2 (24 Nov 2026)

Reviewer: Opus 5.5 (high), read-only, no games, no code edits, no commits. I ruled only on the deltas from v1 (commit
3e83caa1f, sha256 e7d75f6d..., verified) to v2 (commit 428a169ca), against both round 1 notes
(`advisor/round32_A2_sol.md`, `advisor/round32_A2_opus.md`), plan v4 (sha256 3945a7c1..., verified) sections 3.1-3.3,
5, 9, 10 and 12, and the code at `t3/round32-fixes` ad3b532b2.

All six items pass. Only the disclosure needs new text, for two reasons. Its last part quotes Sol with a "[...]" cut
that removes Sol's sentence on item 2. And its claim "Items 1-5 depend on none of the values above" no longer holds,
because v2's item 2 now cites the fix A smoke's on/off identity in amendment text.

## Item rulings

### 1. A worker crash: AGREE (I accept Sol's text over v1)

The two changes from v1 fit plan section 10 and the code:
- The prefix fallback now applies "during production". An identity batch that cannot resume is simply not certified,
  as the new sentence on the 30 checked pairs says.
- "A pinned-input refusal" becomes "a verified failure of an input pin bound to the pass", and a resume attempted with
  a different binding is rejected without changing the pass's disposition. Plan 10 says "A resume under different
  capture flags, models or list refuses", and `round32_dispatch.py:581-586` does exactly that. A binding difference
  exits before the status check, so the pass is not marked invalid. Under v1's wording, the refusal itself could have
  invalidated a valid pass.

Non-blocking: the header calls Sol's text "stricter than v1". It narrows what invalidates a pass, so "more precise"
is the accurate word.

### 2. Mask reads at the capture boundaries: AGREE (I accept Sol's premise and rule)

Sol's premise matches my round 1 correction. I checked the ordering at ad3b532b2:
- The last kind (b) row is written by `capture.after_rr` at `rust_scripted_shop.py:2182`, after the loop recomputes
  `env.action_masks()` at `:2180` when RR78 stepped.
- The kind (c) hook at `:2259-2262` runs after the AO recomputation at `:2258`. When neither helper stepped, the kind
  (a) mask is for the same engine state.
- The intermediate kind (b) rows come from `rr_step` (`:2153-2157`), which receives only the state and the action.
- The recorder re-reads both layers today (`round32_capture.py:446` base, `:450-451` wrapper when none is passed).

The premise names only the RR78 and AO paths. RB, B1, K and AO2 also recompute (`:2149`, `:2206`, `:2226`, `:2238`),
but none of them runs in the production arm LHF2RR78AOa4, so the premise is accurate for this pass. The rule is
consistent with plan 3.2 ("the masks the loop and the helpers already hold") and 3.3. Plan 3.2 item 1 asks for
membership in the base and network masks, and 3.3 defines `wrapper_masked` by the network mask. A wrapper layer marked
"not applicable" at kind (b) therefore removes nothing the plan requires.

The fix C consequences from my round 1 note still apply. They are not amendment text, and v2's header does not carry
them, so the coordinator should send them to fix C when A2 freezes:
- Drop the wrapper re-read (`round32_capture.py:450-451`).
- At kind (c) and at the last kind (b) row, the loop keeps the wrapper mask it already computes and passes it in.
  Otherwise the layer is "not applicable".
- The `masks` coverage check (`round32_check.py:661-665`) must accept "not applicable" for the wrapper layer where
  item 2 allows it, and still require it at kind (a).

### 3. Blocked non-arrival games and the prefix: AGREE

v2 has my round 1 text verbatim. Sol agreed with v1's item 3, and v2 only adds the incomplete-coverage test.

### 4-6. AGREE

These are unchanged from v1, and both seats agreed in round 1. v2 correctly leaves the seats' non-blocking notes
(the crash retry stop, and one set of draws per accepted k including deals with zero non-arrivals) out of the
amendment text.

## Disclosure: DISAGREE

Three defects:
1. **The cut quote.** Sol's paragraph is labelled verbatim but carries a "[...]" that removes about 150 words. Among
   them is the sentence "Item 2 cites their on/off identity as evidence for the capture read." Frozen text should
   carry no elision.
2. **The dependence claim.** v2's item 2 now says "The three Fix A smoke pairs passed on/off identity with those calls",
   so "Items 1-5 depend on none of the values above" is false for item 2. The evidence still bears on the rule, because
   the rule keeps the loop-supplied base read inside the isolation assertion and only removes the wrapper re-read.
3. **The K11 ratio wording.** Both seats paraphrased it, and differently: mine said "1.0 over all later cells", Sol's
   said "1.0 for mid-window all-later exposure". The code computes every ratio within a window
   (`round32_rules.py:1297-1300`). I did not open any capture or output to settle which window. That would be a new
   data read, so the replacement quotes fix B's own sentence (`fix_report_B.md:227`).

Smaller points: fix A's own reads, which Sol's cut text names, are missing, and so is the commit order behind the
chronology claim. I checked that order: the build report "rules on captured games" commit `f58436cf2` is 06:12:35Z,
and A1 v2 `12b363d60` is 06:24:41Z.

**Replacement (verbatim).** It replaces everything from the heading "## Disclosure: Phase 1 data read since the
freeze" down to the end of Sol's quoted paragraph (v2 lines 83-120). "Correction to A1" and "Review" stay as written,
and "the paragraph above" in the correction still refers to the chronology paragraph, which now ends the section.

> ## Disclosure: Phase 1 data read since the freeze (adds to plan section 12)
>
> The build smoke and the fix A smoke played and captured copy 1 of three `identity30.tsv` deals: 980052, 980254
> (twice in the build smoke, at `aaf4307d1` and `102370b54`) and 980607, identity walk positions 1, 4 and 13. These
> are Phase 1 sample games; 980607 copy 1 is also an Ante 8 Boss arrival. On these games:
> - **The build report** shows the certain qualifying points per rule and window, decision rows by point kind
>   (34/14, 33/16/17, 59/28/23), offers tracked (82, 121, 206), the archived end cells (A5 Boss, A6 Boss, A8 Boss), and
>   bytes and seconds per game.
> - **Fix A** reran the three on/off pairs, read the latest captures for coverage and exercised the qualifying walk.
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
> No other Phase 1 game has been played or read. The only Round 32 checkpoint files on Linux are these games; the
> campaign log has no Mac launch since the freeze, and the build and fix reports state no Mac access. Fix C may play at
> most 3 more smoke games of `identity30.tsv` (`fix_brief_C.md`). Their copy-deals are added here when played.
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

**Convergence.** Round 3 is the last. If Sol's round 2 offers its own disclosure text, I accept it in place of mine
provided it (a) has no elision, (b) says that item 2 cites the smoke on/off identity, (c) does not claim that items
1-5 all depend on none of the observed values, and (d) states the K11 ratios in fix B's words or in wording that does
not imply a window for the 1.0.

**Could a text have been steered?** My round 1 answer stands with one change. The on/off identity supports item 2's
reads, but no gate depends on it, and the rule is stricter than the code it describes. The identity batch at the fix C
head certifies that code. No text could have been steered toward a gate outcome.

## Premises verified (this round)

- v1 and plan sha256 match the A2 header. The v1-to-v2 diff touches the header, item 1, item 2 and the disclosure;
  items 3 to 6 differ only in item 3's added test, which is my round 1 text word for word.
- Item 1: plan section 10 (resume refusal); `round32_dispatch.py:576-588` (the binding check refuses before the status
  check, and only `run_status == "invalid"` blocks a same-binding resume).
- Item 2: `rust_scripted_shop.py:2149, 2153-2157, 2166-2182, 2206, 2226, 2238, 2255-2262`; `round32_capture.py:438-454`.
- Disclosure: `fix_report_B.md:226-227`; `round32_rules.py:1295-1301`; build-branch commit times of `build_report.md`
  (`102370b54` 05:53Z, `f58436cf2` 06:12Z, `eabbfa947` 06:12Z) against A1 v2 `12b363d60` (06:24Z). The A1 correction
  is in campaign log row 1192 (08:00:17Z).
- No new Phase 1 data was read this round. The only checks were the fix C worktree's listing (`t3-7b5c985d...`,
  branch `t3/round32-fix-c`: no Round 32 run folder, only copied `shop13c` finals) and the Linux host ledger
  `runs/round32_phase1/host_ledger.jsonl` (29 rows, last written 07:22Z, unchanged since round 1). So "No other Phase 1
  game has been played" still holds.

RECOMMENDATION: Freeze A2 with items 1-6 as in v2 and the disclosure replaced by the text above (or Sol's r2 text if it meets conditions a-d); fix the header's "stricter" to "more precise" and send fix C the three mask consequences under item 2 with the frozen text.
