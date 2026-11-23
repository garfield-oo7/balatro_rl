# Round 30 DC plan council, round 2: Opus seat

Seat: Opus (claude-opus-5-5, high), 23 Nov 2026, a fresh reviewer for this round. Brief
`round30/plan_council_brief_r2.md`, sha256 `2fae37bf89509ab3e1af2710f49e955877be2df17b3262f2cd68350b7b2084ba`
(checked). Plan reviewed: `round30_plan.md` v2, sha256
`58171811bd633bc8d7bde72fcc9c08b4c74a64f9f24dcbfa6a41bd9bb8cf7ac0` (checked). Read-only. No games, no training, no
edits other than this file. Two diagnostics: Python reads of the pinned Round 29 archive on one core (sections 3 and 6). I
did not read the Sol r2 file.

## 1. Verdict

**DISAGREE.** There is one new blocking item, N1: the row invariant in 3.5 leaves out RR's steps. The invariant is an
evidence gate (7.3, carried to Stage B by 8.4). As written, it fails 2,356 of the 3,000 Round 29 control rows and
1,169 of the 1,282 LHF rows, so the smoke and Stage A would read INVALID EVIDENCE on valid games. The fix is one
sentence. Every round-1 blocking item from both seats is resolved by the v2 text. I would AGREE once N1's sentence is
applied, so round 3 can be a mechanical check.

The faulty formula came from my own round-1 should-fix 2, which wrote the invariant without the RR term. v2 copied
it and added an `aov_steps` term.

## 2. Round-1 blocking items

| Item | Status | Reason (from the v2 text) |
|---|---|---|
| Sol B1 (fresh-share target, full pricing) | Resolved | 7.6 sets δ = min(0.005, g) / p0 with p0 = 1,220 / 3,000, which gives 0.009727. T(N) prices control, treatment (q_buy·t), skip-check (q_skip·u) and screen-check (6·M·c0) games separately. c and c0 are archived Mac means on offered and non-offered deals (Round 29 `chunks.tsv`: all 20 chunks ran on the Mac, so both means exist), and f = max(1.42, measured). The 700 / 850 / 2,400 examples check out: 658.7, 831.0 and 2,381 before rounding. The "nominal 80% power conditional on ..." label and the all-deal report are present. |
| Sol B2 (prefix comparison the formats support) | Resolved | 5.3 has one predicate (`dc_rule.qualifies`, live mask included), the purchase gate (missed or extra purchase fails), live pre-action steps and an executed-action stream for Stage B, the `NextRound` visit-group comparison for the archive with `row.visits` reconciliation, RR retention normalization, and the four tests. 3.1 makes "slot and cash hold but index masked" an eligibility-gate failure. 7.2's control rerun takes 36 distinct games, excluding overlaps. The archive supports the visit-group rule: in all 3,000 control and 1,282 LHF rows of the Round 29 archive, the executed `NextRound` events equal `shop_visits`, no event follows the last `NextRound`, each group has one ante, and the group antes equal `row.visits` antes (the 23 control rows with no shop visit have an empty list). |
| Sol B3 (scripted transition, smoke proof) | Resolved, apart from N1 | 3.5 sends each DC action through the live transition with recorder hooks and refresh, gives an AOV-style cap exemption restored per game, and asserts no termination. D3 runs on the low-level route, D5 tests the cap boundary and the next game, and 7.1 asserts the real purchase and reroll effects plus D4 live. N1 is a separate defect in the counter formula, not a gap in B3's rule. |
| Sol B4 (permissions and gates for any approved schedule) | Resolved | 7.6 council region (i) covers an exact first-block N_off and (ii) a capacity shortfall with the named second block and a dated amendment. 8.2 uses the union-of-ranges scale. 8.3 assigns each screen-check deal to exactly one chunk. 8.4 carries the 7.3 gates. Section 10 has the second-block row with guards on both ranges. 8.8 adopts the deadline in substance. |
| Sol B5 (claims) | Resolved | Section 1 quotes the replacement wording verbatim. F4 is "a gross scenario, not a bound" whose net "sign and size are unknown". 8.8 describes the mechanism with the before-and-after boss tables. 8.8's "the agent's play against them is unchanged" restates the fixed weights. It is not a causal split, so it stays inside B5. |
| Opus B1 (S3 against the council region) | Resolved | The 7.5 header and S3 now stop only in the stop region, on a council cancel, or when a needed second block fails its check. The council confirms the exact N_off or cancels, never picks a smaller one, and its brief excludes W_A, wins gained or lost, and the per-boss win tables. |
| Opus B2 (hours understated) | Resolved | f = max(1.42, Stage A's measured factor) replaces 1.10. The ambiguous t_A is replaced by checkpoint means per game type (c, c0, t, u), each with its source, and every input goes into the sizing record. |

## 3. New blocking item

**N1. The 3.5 row invariant omits RR's steps, so the evidence gate fails valid games.**

- v2 3.5: "steps = engine_steps = agent_steps + rule_swaps + aov_steps + dc_steps".
- RR's sale, buy and reroll steps are scripted. They do not raise `agent_steps` (`replacement_rule.py:571-613`
  asserts `rw._agent_steps == ag0`). The play loop adds them to `steps` (`rust_scripted_shop.py:1765`), and the
  `RRTracker` counts them as `rr_steps` (`replacement_rule.py:1555-1590`). The table below shows they are not in
  `rule_swaps`: the rows that fail without the RR term are exactly the rows with `rr_steps` > 0, in both arms.
- The established invariant for RR arms includes them: `shop25_plan.md:97`, `shop25_check.py:35`, and
  `round28_check.py:795-796` (`engine_steps == steps == agent_steps + rule_swaps + rr_steps + b1 steps`).
- `aov_steps` exists nowhere in `scripts/`, and neither arm sets `aov`.
- Data check on the pinned Round 29 Stage B archive (`round29_record.load`, readout hashes verified on read):

  | Rows | v2 formula without RR (`steps == agent_steps + rule_swaps`) fails | With RR (`steps == engine_steps == agent_steps + rule_swaps + rr_steps`) fails | Rows with `rr_steps` > 0 |
  |---|---|---|---|
  | LH2RR78AOa4 control, 3,000 | 2,356 | 0 | 2,356 |
  | LHF2RR78AOa4, 1,282 | 1,169 | 0 | 1,169 |

- 7.3 makes the invariant an evidence gate ("the `dc` counters and the 3.5 row invariant reconcile"). 8.4 carries it
  to every fresh game, and section 11's tests target it. A build that follows the frozen text fails the smoke on
  valid games. A build that departs from it departs from a frozen gate. Either way, the stage needs an amendment
  before it can run.

**Replacement text** (3.5, the sentence that starts "The row invariant becomes"):

> The row invariant becomes steps = engine_steps = agent_steps + rule_swaps + rr_steps + dc_steps (the RR-arm
> invariant of `round28_check.py:795-796` without B1, plus the DC steps; it holds with dc_steps = 0 on every
> archived Round 29 row of both arms), and dc_steps equals the count of accepted DC actions in the event rows.

7.3, 8.4 and 11 point to 3.5 by reference and need no change.

## 4. Should-fix items (non-blocking; each is settled before any fresh game or fails closed)

1. **Second-block capacity.** 7.6 (ii) assumes 953000-955999 holds at least N_off − 1,220 offered deals. Add to the
   amendment's check: "if the block's F1 list has fewer offered deals than N_off − 1,220, Round 30 stops (S3)." The
   rule fails closed today through "if the check fails", but the shortfall case is not named.
2. **M(N) in case (ii).** T(N_sized) needs the exact screen-check count M. In case (ii) part of M lies in a block
   whose F1 list does not exist yet. Say: "in case (ii) the sizing record estimates the second block's M from the
   first block's screened-out share, and the amendment recomputes T at the exact M; if T then exceeds 30 h, Round 30
   stops (S3)."
3. **Screen range wording in two blocks.** In 8.3, "from the first to the last scheduled offered deal" can be read
   across the numeric gap 956000-982999 in case (ii). Write "within each scheduled range, from its first to its last
   scheduled offered deal". 8.2 already says the scale never counts the gap.
4. **Coordinate the second block with shop26.** `round29/facts/data_facts.md:280` and `round28/facts/data_facts.md:234`
   list 953000-959999 as free. `shop26/stageC/facts/process_facts.md:156` lists it as "unseen and unguarded ... for
   any further need". So shop26 Stage C could pick it too. Post the name of the Round 30 fallback to the shop26 thread
   with the Stage A window (section 9 already posts windows), or reserve 953000-955999 at the freeze together with
   983000-985999. The amendment's rescan fails closed either way.
5. **Section 12 numbers use v1's δ.** The N_sized and T values (800 / 950 / 1,450; 12.8 / 15.2 / 23.1 h) and "binds
   at s_A about 0.10" were computed with v1's δ. The text says "about 11% more at v2's δ". Either restate them at
   v2's δ (the binding s_A falls to about 0.095) or label the column "v1 δ". The section is descriptive and drives no
   rule.

## 5. Answers to section 14

1. **Round-1 blocking items:** all resolved as written (section 2). The change list in section 15 matches the text,
   with one exception: section 15 credits "Opus should-fix 2 (step accounting)" as applied, and that formula is N1's
   defect.
2. **Q1, the obs bit hidden:** no change from my round 1. Hiding the Director's Cut bit removes a never-seen input
   from every post-purchase decision of the 482 non-reroll buyers. It adds no information, so honesty condition 1
   holds. 3.4 freezes the choice explicitly and keeps the visible-bit diagnostic log-only under `isolation_state`.
   `model.predict(..., deterministic=True)` (`rust_scripted_shop.py:1644`) touches neither the game nor a generator,
   so the isolation assert costs only time.
3. **Should-fix 12 (oversampling the $35 boundary) not taken:** no objection. It was optional in round 1. The 5.3
   purchase gate checks every pair's trigger against the live predicate in both directions. The skip and screen
   checks test the identity end to end. 3.1 makes a masked index at a $35+ offer a gate failure. The 7.1 smoke
   includes 2 offered but not purchase-qualified pairs per copy.

## 6. What I checked, and what I did not

Checked:
- Both sha256 values (above).
- δ = 0.0039555 / (1,220 / 3,000) = 0.009727. N_sized examples 700 / 850 / 2,400. Power at net effects
  (56% at +0.30, 29% at +0.20) does not depend on the δ convention, because the ratio to the target is the same.
- Round 29 Stage B chunks 0-19 all ran on the Mac (`round29/stageB/chunks.tsv`), so c and c0 are defined.
- The honesty-5 log row (`jackdaw_rust_upgrade_campaign.tsv`, 2026-11-23T00:02:39Z) exists and says what section 0
  says.
- Over `scripts/`, `dollars_in` is written only by the recorder (`rust_scripted_shop.py:1017`, and the old
  `scripted_shop.py`) and read only by report fields and checkers. So DC's redemption at visit entry cannot feed RR or
  LHF a stale cash value. The archived events carry pre-action cash (the first event's `dollars` equals `dollars_in`
  in the sampled game), which 5.3's cut-visit cash comparison needs.
- N1's counts (section 3) and the visit-group reconciliation (section 2, Sol B2). The scripts are scratch files
  outside the repository and read the pinned archive only.

Not checked:
- In this round I did not reopen `facts_plan.md` section 4, the Track D and F4 files, the power check, the honesty
  ruling or `round29_plan.md` sections 5-12. The F4 numbers (+0.3955527, 533 / 51, 13 / 13 / 25) and the section 0
  mapping rest on the round-1 seats' independent recomputations, which agree. I checked the v2 text against the
  round-1 items and against the code and archive named above.
- The jackdaw `observation.rs:714-736` and `select.rs:132-138` citations. They are not in this worktree.
- Whether obs v2 encodes Director's Cut ownership anywhere besides the voucher bit.
- Any engine behaviour. No game was run.
- The availability of 953000-955999 on the Mac (should-fix 4; the amendment's rescan covers it).
