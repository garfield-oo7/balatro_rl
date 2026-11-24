DISAGREE

# Round 32 amendment A2 v1: Opus council seat, round 1 (24 Nov 2026)

Reviewer: Opus 5.5 (high), read-only, no games, no code edits, no commits. Inputs: `round32/amendment_A2.md` v1 and
its brief; `round32_plan.md` v4 (sha256 3945a7c15515f20f6c98fb8e87c78b7fccbad6834d471a17b000b58db22bb84e, verified)
sections 3.1-3.3, 4.1-4.2, 5, 7, 9, 10 and 12; `round32/lever_decision.md` items 2, 9, 10 and 11;
`advisor/round32_code_review_sol_r2.md`; `advisor/round32_plan_sol_r1.md` B6 (the origin of the prefix text); the
code at `t3/round32-fixes` ad3b532b2 (`scripts/rust_scripted_shop.py`, `round32_capture.py`, `round32_rules.py`,
`replacement_rule.py`); `fix_report_B.md` and the fix A section of `build_report.md` on that branch;
`round32/facts/cr_sol2_probe.py`; `fix_brief_C.md`; `lists/sample.tsv`; the Round 32 run folders and the Linux host
ledger.

The quoted rule texts of items 1, 2, 4, 5 and 6 pass. Three things need new text: item 3 (blocking: it lets a
coverage block change a gate without the rule becoming unresolved), one premise bullet of item 2 (factually wrong
against the code), and the disclosure (incomplete, and its last paragraph contradicts itself).

## Item rulings

### 1. A worker crash: AGREE

Consistent with plan 3.1 ("only completed, checked games are accepted"), section 9 (time charged per host, retries
included; stop at the cap) and lever item 11, which name only identity mismatches as invalidating. The text is
stricter than the plan in one place, which is safe: a capture isolation assertion now invalidates Phase 1, where the
plan names it only for Phase 2.

Non-blocking. Games here are deterministic (on/off identity rests on that), so a crash from a code or engine fault
will recur on every resume. Each recurrence stops submissions and terminates in-flight work, so the remaining cap is
spent on retries. Because the prefix is complete-deal, a game that never completes ends every prefix at its deal
anyway. A sentence such as "A game that crashes twice at the same head is not dispatched again; the pass ends and is
read under section 3.1" would save cap time without changing any gate. The cap already bounds the loss, so this is
not a blocker.

### 2. Mask reads at the scripted boundaries: AGREE on the rule text; DISAGREE on the third premise bullet

The quoted rule is consistent with plan 3.2 and 3.3. It allows one read the loop does not already hold: the pure
table-prefix base mask (`CompatGymEnv.action_masks` indexes `_MASK_TABLE`, built in `scripts/compat_env.py:129-133`).
That read must run inside the isolation assert. Network membership stays "not applicable" where no network mask
exists, as 3.2 item 3 already says.

Premises checked:
- Bullet 1 is true. `rr_step(s, fa_r, ...)` (`rust_scripted_shop.py:2153`) receives the state and the action only.
- Bullet 2 is true. `fire_rr` computes its own base mask (`replacement_rule.py:1503`) and calls `on_step(snap, action)`
  without it. The `RRFiring` result carries no mask.
- Bullet 3 is wrong. The loop recomputes `env.action_masks()` after every scripted helper that stepped, not only after
  an AO swap: RB at `:2149`, RR78 at `:2180`, B1 at `:2206` and AO at `:2258`. In the production arm, LHF2RR78AOa4,
  that means after RR78 and after AO. Each result goes straight to `jor.next_round_index` and is not stored. When no
  helper stepped, the kind (a) wrapper and policy masks (`mask`, `m`, `:1988-2036`) belong to the same state as the
  kind (c) row. The kind (c) hook passes `wrapper_mask=None` (`:2262`).

**Replacement for the third bullet and the sentence after the bullets (verbatim):**

> - At kind (c) (`:2242-2262`) the loop recomputes `env.action_masks()` after any scripted helper step (RR78 at `:2180`,
>   AO at `:2258`) and passes it to `jor.next_round_index` without keeping it; the kind (c) hook passes
>   `wrapper_mask=None`. When no helper stepped, the kind (a) wrapper and policy masks are for the same state.
>
> Held masks are therefore not passed out at kind (b) rows (`fire_rr` computes a base mask but does not pass it to
> `on_step`), the loop holds no engine base mask at kind (a) rows, and at kind (c) the wrapper mask is computed but not
> kept. The literal text would leave the base layer at kinds (a) and (b) not applicable by construction, and the
> wrapper layer at kind (b) and, unless the loop keeps the mask it computes, at kind (c).

Consequences the coordinator should send to fix C with the frozen text:
- The rule does **not** permit the current wrapper re-read (`round32_capture.py:450-451`, `reads["wrapper"]()` at kinds
  (b) and (c)). Fix C must drop it. At kind (b) the wrapper layer is then not applicable. At kind (c) the loop may
  pass the wrapper mask it already holds (the kind (a) `mask` when no helper stepped, or else the kept result of its
  own recomputation); otherwise the layer is not applicable. The 3-game on/off evidence cited in the premise was for
  the code this rule retires. The identity batch at fix C's head certifies the new code.
- The checker must change with it. The `masks` coverage field requires a wrapper bit string on every row
  (`round32_check.py:661-665`, `_bits(m.get("wrapper"), n)`), so once the re-read is dropped every kind (b) row would
  fail `masks` and block that field. Fix C must accept "not applicable" for the wrapper layer where the rule allows
  it, and still require it at kind (a).
- The rules module handles this (checked in `round32_rules.py` only). At kinds (b) and (c) the network layer is "n/a", which classes an action `scripted`
  or `rule_excluded` before the wrapper layer is consulted (`round32_rules.py:940-941,1027-1030`). A missing wrapper
  at those kinds therefore does not turn into `unknown`. The loop holds no engine base mask at kind (a) either (no
  `rw.env.action_masks` call between `:1940` and `:2083`), so the base read the rule permits is needed there too. Plan 3.3's `wrapper_masked` class is defined by the network
  mask, so it applies at kind (a) only.

### 3. Blocked non-arrival games and the prefix: DISAGREE (blocking)

Sol's text settles the double count correctly. A non-arrival that fails a required field ends the field-checked
prefix at its deal, so adding its design weight of 2 next to the 1,000/k weights would count that deal twice. Fix B
open point 2 states the same thing.

But the text gives the coverage ledger no effect on any gate. Example: one non-arrival fails a required field at the
third deal in hash order. The rule's prefix is then k = 2, and item 5 runs the gate at every positive k. Every
non-arrival in the gate is extrapolated from 2 deals. The blocked game enters only the ledger, and every later
accepted game enters nothing. The gate can pass or fail on that k without regard to the blocked game. The frozen texts forbid that:
- plan 4.1: "An unknown can neither create a pass nor justify a failure";
- plan 5(c): "the game keeps its weight in the coverage bounds";
- plan 9 and lever item 10: "A capped outcome is unresolved wherever incomplete coverage could change a gate";
- plan 7 and lever item 9: a class fails "only when adequate coverage establishes" it.

The text needs a test for "could change a gate". Sol r1 B6, the source of 3.1's "complete-deal prefix", does not say
whether a complete deal needs the field checks or only completed, archive-checked games. The smallest fix therefore
keeps Sol's prefix and adds the test.

**Replacement text (verbatim):**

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

This touches only the analysis checkout (the driver and `round32_rules.py` acceptance), not the capture head. By
`fix_report_B.md` (Acceptance, open point 2), fix A's per-field prefix file read through `read_prefix` already lists
the accepted games, each field's failing games and their design weights, which is what the test needs; I did not
re-read that code. It does not change items 4 or 5.

### 4. The bootstrap: AGREE

Consistent with plan 3.1 and lever item 2 ("resamples by deal with the copies together"). The 341 arrivals are a full
census across all 1,000 deals, so they carry no design sampling error, and holding them fixed is the correct stratified
bootstrap. The code it replaces resampled in-prefix arrivals while keeping the other arrivals fixed, which is
inconsistent. Phase 1 intervals feed no gate (plan 7's Phase 1 gate compares the E_max point), so the text cannot
move a status. Phase 2 keeps the plan text.

Non-blocking: with item 3 making the prefix per rule, "the same draws within each accepted prefix" is best read as
"the same draws for every rule with the same accepted prefix (the same k)". The hash order makes the same k the same
deals. The code already does this (`round32_rules.py:1266`, "one set of draws per accepted design, shared by its
rules"). A clause saying so would remove the second reading.

### 5. The ratio-calibrated sensitivity below the full prefix: AGREE

Arithmetic checked against `lists/sample.tsv` by counting rows, not against the plan's prose: 1,655 rows, 341 arrivals,
1,314 non-arrivals, all of them in the 500 deals (186 arrivals in the 500). Design weights sum to 341 + 2 x 1,314 =
2,969, as in plan 3.1. The ratio is (3,000 - 341) / 1,314 = 2,659 / 1,314 = 2.023592, which matches the frozen 2.0236.
At k = 500 the primary weight is 1,000/500 = 2, the plan's "every other game 2". Marking the sensitivity unavailable
below k = 500 removes a reported number but leaves every gate alone, because the gate uses 1,000/k. The plan states
2.0236 only for the full design.

### 6. K11's voucher-list share: AGREE

The plan's readout, "the list's share of K11's exposure", is 1 by construction, because K11 redeems only L_V
vouchers. Its evident meaning is the list's share of an unrestricted voucher rule, which is what the text defines.
Numerator and denominator use the same anchor, weights and horizon, so the share stays within [0, 1]. The share is
descriptive and enters no gate or status: plan 4.2 calls it a readout, and `K11_any` is "never a rule"
(`round32_rules.py:41`). The frozen K11 ceiling is reported separately. Non-blocking: when two vouchers are both
eligible at the first anchor, the unrestricted readout breaks the tie by plan 4.2's displayed area order.

## Disclosure: DISAGREE (incomplete; last paragraph contradicts itself)

Checked against the run folders and the host ledger, not only against the reports. The only Round 32 checkpoint files
on Linux are copy 1 of 980052, 980254 and 980607:
- `t3-8a90f4a3-.../runs/round32_smoke/identity`, with 980254 again in `identity_102370b`;
- `t3-7cb1a6bd-.../runs/round32_fixa_smoke/{walk4,walk1_13}`.

Fix C's worktree has no Round 32 runs yet. The Linux ledger holds only the build smoke's charge and the two fix A
smoke runs. "No other Phase 1 game has been played" therefore holds today.

Omissions, all already in the checked-in reports or files:
- the all-later K11 ratio of 1.0 beside the 2.9 (`fix_report_B.md`, open point 5);
- R's scored pairs, all with status `fail` on the smoke (the item 7 joker-trade readout);
- row counts by point kind, offers tracked, rows before and after coalescing, and the mask-class `unknown` counts at
  the build head;
- Sol r2, the author of all six texts, reopened 980607's saved capture files and ran `facts/cr_sol2_probe.py` on them.
  The probe prints CashOut counts and the row's array fields;
- fix C may play up to 3 more `identity30.tsv` smoke games (`fix_brief_C.md`).

"None of the texts above was chosen from these values" contradicts the bullet that gives the 2.9 as the reason for
item 6.

**Replacement section (verbatim):**

> ## Disclosure: Phase 1 data read since the freeze (adds to plan section 12)
>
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
> campaign log has no Mac launch since the freeze, and the build and fix reports state no Mac access. Fix C may play at most 3 more smoke games of `identity30.tsv` (`fix_brief_C.md`). Their copy-deals
> are added here when played.
>
> Item 6 was written because the 2.9 ratio showed that the plan's "list's share of K11's exposure" can exceed 1. It
> is a descriptive readout and enters no gate or status. Items 1-5 depend on none of the values above. Items 3-5 are
> definitions that apply to every rule, and items 1-2 concern recovery and capture.

**Could a text have been steered by these values?**
- **Item 6:** motivated by a value, as now disclosed. It changes only a descriptive share, and the share's direction
  favours no rule.
- **Items 1-2:** no crash occurred. On/off identity held, and every coverage field passed on the three games, so
  nothing in the data favours one recovery or mask rule over another.
- **Items 3-5:** no coverage failure, capped stop or interval was observed. These texts were written without any
  E_max value.
- **Conclusion:** no text could have been steered toward a gate outcome.

## Premises verified

- Plan v4's sha256 matches A2's header. Lever decision items 2, 9, 10 and 11 were read for the weights, the status
  rule, the capped-outcome rule and the stop rules.
- A2 items 1-6 match Sol r2's "New interpretation rulings" texts word for word (fix A points 3 and 5; fix B points
  3-6).
- Item 2 code: `rust_scripted_shop.py:1940` (`bind_reads`), `:1988-2036` (`mask` and `m` at kind (a)), `:2083`,
  `:2149`, `:2153`, `:2180`, `:2258`, `:2262`; `round32_capture.py:372-376,438-454`; `replacement_rule.py:1487-1503`;
  `round32_rules.py:932-941,1015-1033`.
- Item 5 arithmetic: counted from `lists/sample.tsv` (see item 5).
- Disclosure: the checkpoint files under every Round 32 run folder on Linux, the 29 rows of
  `runs/round32_phase1/host_ledger.jsonl`, and what `facts/cr_sol2_probe.py` reads and prints (`:11`, `:87-88`).
- The test fixture game in `tests/test_round32.py` is seed 797001, a fixture state, not a Phase 1 game.

RECOMMENDATION: Freeze A2 v2 with items 1, 4, 5, 6 as written, item 2's rule with the corrected premise, item 3 with the added incomplete-coverage test, and the replacement disclosure; steer fix C to drop the wrapper re-read and let the `masks` check accept "not applicable" at kind (b).
