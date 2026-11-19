# shop25 Stage B result council, Opus seat, round 1 (20 Nov 2026)

Reviewer: Opus 5.5 (claude-opus-5-5, high), read-only, at commit f4f6f4ed2. I recomputed the main figures from the raw
results with small single-core scripts (`~/.cache/jdvenvs/py-rust023/bin/python -I`, no games, no ssh). The Claude Code
advisor tool (Fable) was consulted twice (plan of checks; review of this file); every claim below was checked against files or data.

## Blocking items
None.

## Q1: Is the evidence valid? Yes.

**Gates.** `validityB.txt` / `VB.json`: status PASS, all six gates (validity, pins, exits, firing_match, prefix,
loophole). Firing completeness: exits = firings in all 6 cells (8,139 / 8,536 / 8,315 / 8,548 / 8,010 / 8,211), 0
failures. Prefix: 979 / 953 / 846 rerolled deals and 271 / 297 / 404 no-reroll deals, 0 failures.

**Recomputed independently from the 26 `done` results files:**
- The manifest's `done` rows tile 964000-965249 exactly once. Every (copy, arm, deal) appears once: 7,500 games, none
  missing, no duplicates.
- P = +0.3664, sd 1.6666, half-width 0.0924, CI +0.2740 to +0.4588. Copies +0.517 / +0.326 / +0.257. All match the
  readout.
- Beaten blinds counted from the `blinds` stream equal the run rows' `blinds` in all 7,500 games. No game is above 24
  blinds, and every win has 24.
- RR-only swap games per copy: 594 / 487 / 383 (need 125 each). The exposure gate is met.
- In all 972 no-reroll RR games, the arm difference is exactly 0.

**Exclusion.** B25's first attempt (`out/B25_linux_965150`) holds only a `FAILED` marker and played no game. It is an
`excluded` row and is not among the readout inputs. The rerun `B25_linux2_965150` is counted.

**Cross-machine split.**
- Mac played B01-B22 (1,050 deals) and Linux played B23-B26 (200 deals). Both arms of a (copy, deal) always run in one
  chunk on one machine.
- `stageA/ID.json`: pass, covered, 20/20 games matched. It covers 8 RR games with a reroll followed by scoring, and 9
  post-reroll swaps.
- By machine, descriptive: Mac +0.359 +/- 0.100, Linux +0.403 +/- 0.239. They are consistent.
- Game path: `git diff c816ced66 d02654fca` on `rust_scripted_shop.py`, `rust_shop_panel.py` and
  `replacement_rule.py` shows 3 lines (the block constant, its comment and the help text), as A1 item 3 requires.
- Analysis code: no commit to `shop25_check.py` or its imported checkers after the launch head d02654fca. The one
  exception is cc3af6993 on `replacement_rule.py`, a shop26 refactor that adds `from_state` / `scores_in_order`. It
  leaves R's seed path and config unchanged, and the pins gate re-checked the R/RR digests against the current code.

**Amendments.** File sha256s match the log rows: plan 9a830a89, A1 ce7488af, A2 65f28192, A3 ea47e59a, A4 e5cb0974.
- A1 (N = 1,250, block extended) was a council pass. The guard and the checker `block_of` match it.
- A3 claims and fences are logged per chunk: B25, B24 and B23 were claimed, and B22 was returned to the Mac.
- The log rows I read for B11/B12 pauses, freezes, permits and `STOP_dispatcher` cite power, availability and the
  owner's words only. None cites a game result.

**Interim looks (A4).**
- Three looks: 950, 1,000 and 1,150 deals, at 01:50, 02:42 and 04:42 SGT. All are disclosed in `readoutB_notes.md`.
- Stage B ran to the full N = 1,250 with the arms, gate and verdict code unchanged. The only dispatch move after a look
  (B22 back to the Mac at 04:42 SGT) follows A3 item 3's availability rule.
- Nothing was acted on.

**Non-blocking disclosures for the write-up:**
- (a) A2 was adopted as the conservative option, not as a council pass. Its file header still reads "PROPOSED"; the
  adopted text is the sha in log row 2026-11-19T02:35:26Z.
- (b) A4 took effect on the owner's direct instruction. It was reviewed by Sol (AGREE) plus a Fable 5.2 analysis, not
  the Sol + Opus pair. Its looks are naive intervals.
- (c) B11 and B12 were paused for hours, and parts ran on battery under permits. Their worker-seconds include the
  pauses. The games do not depend on timing: `ID.json` shows identical streams at about a 3x speed difference between
  the machines, and the log records clean spot checks for B11 and B12. One step went outside A2's written mechanics:
  the manual SIGSTOP of the Mac dispatcher and watchdog (18:41-18:47 SGT 19 Nov, on the owner's instruction). No chunk
  moved and no result was used, so it is non-blocking.
- (d) Linux B25 and B24 started under A3 item 1(c) on the owner's no-answer for battery episode 2.

None of these touches the deal set, the arms or the analysis, and the identity check covers the split.

## Q2: HELPS under the verdict order, and the loophole review? Yes.

**Verdict order** (`verdict_b` matches plan section 5 step by step):
1. Evidence valid.
2. The required counts are reported: rerolled games 979 / 953 / 846 (2,778) and RR-only swap games 594 / 487 / 383
   (1,464), per copy and pooled.
3. The upper end (+0.459) is not below 0, so not HURTS.
4. The lower end is +0.274 > 0 (strict), and the exposure gate is met in every copy. So the verdict is **HELPS**.

R failures are 0 / 173,726 in the RR arm and 0 / 76,677 in the control arm.

**Loophole review (plan section 7):**
- Blinds from blind rows match the run rows (checked above).
- No game is above 24, and every win has 24.
- Mr. Bones saves are listed: control 3 / 1 / 4, RR 1 / 1 / 2.
- The Obelisk line is printed.
- Plus my checks on all 26,733 RR rerolls:
  - Each debit is exact (price = dollars before - dollars after).
  - None is free (no $0 rerolls).
  - The floor equals max(25, interest_cap) every time, and dollars after are never below it (min $25, median $31).
  - All rerolls are in Antes 4-6.
  - Per-game `rr_spend` equals the sum of the reroll prices in every game.
- The checker's descriptive line reports no Bull or Bootstraps held at any of the 15,191 rerolled visits, so the
  `cash_joker` stop works (the checker's figure, not recomputed here).

**Money (Ante 5 entry: control about 71, RR about 43).** This is the intended reroll spending, not a loophole or a
measurement artefact:
- **Primary evidence is per reroll** (above). Every reroll debit is exact, and the readout's RR spend by ante sums to
  $154,622, or $41.2 per game, which is the size of the gap. The arms diverge after the first reroll (RR also makes
  more swaps), so this is not a dollar-for-dollar ledger. No reroll left the agent below the interest floor, so
  interest barely moved (control / RR mean per round): 4.45 / 4.45 at Ante 4, 4.83 / 4.80 at Ante 5, 4.95 / 4.90 at
  Ante 6. It is slightly lower at Ante 8 (4.86 / 4.74), where the RR arm holds less money.
- **Supporting evidence only:** add back each RR game's earlier reroll spend to its money at shop entry (different games
  reach each ante in each arm, so this is support, not proof). Pooled means, control vs RR plus spend: Ante 4 48.0 vs
  47.7, Ante 5 68.5 vs 69.8, Ante 6 88.4 vs 93.7. The gap is the reroll spend.
- **Cost of the spending (control vs RR):**
  - The agent's own rerolls: 5.80 vs 5.04 per game.
  - Joker buys from the visits' `joker_buys` field (agent shop steps in `rust_scripted_shop.py:853`; the checker
    labels it the agent's): 7.14 vs 7.30 per game, about the same.
  - Money at Ante 7 entry: about 108 vs 63.
  - Loss rate at Ante 7 among games that reach it (from the readout's losses by ante): copy 1 63% vs 65%, copy 2 63%
    vs 64%, copy 3 59% vs 56%, pooled 61.6% vs 61.5%. About the same.
- **Where the gain comes from** (descriptive; the split conditions on what happened after the rule acted):
  - Games with an RR-only swap: +0.919 (1,464 games).
  - Rerolled games with no RR-only swap: +0.022 (1,314).
  - No-reroll games: exactly 0 (972).

  So rerolling alone neither gains nor loses blinds. The gain comes through R's score-checked swaps on the new offers,
  which is the mechanism the plan names.
- **The agent keeps the new jokers:** it sells RR-only buys within 1 blind 6% of the time (12% within 3), against 12%
  (27%) for R's buys in the control.

**Winner's curse, descriptive:** RR-only swaps predicted r +0.485, realized +0.409 on the next blind, RR higher in
76% of sign pairs.

## Q3: Route and limits

**Route.** The route is the one plan section 5 names for HELPS, verbatim in the checker's `ROUTE_HELPS`: "RR replaces R in
the reference shop rule (LH2RRAOa4) and is the next baseline". It carries config pins R 1a1ade4a and RR c0a5989a, and
the frozen RR parameters: 5 rerolls, floor max(25, interest_cap), no reroll with Bull or Bootstraps held, the same
estimator seeds.

**Limits the write-up must state:**
1. **Scope.**
   - This is a test-time scripted shop rule on three fixed trained copies (shop13c_s1-s3 finals +ov2) under the LH2
     hand player and AO.
   - It is not a training result and not a recipe across training seeds.
   - The interval treats the copies as fixed and does not generalise to new copies.
2. **Unit and measure.**
   - The deal is the unit, and the measure is mean blinds beaten.
   - The block is 1,250 fresh deals (964000-965249), not the 300-seed panel, so it is not directly comparable to
     panel rows.
3. **Wins are descriptive.** 99 vs 118 of 3,750 games (2.6% to 3.1%). The plan makes no win claim.
4. **Copies vary.** +0.52 / +0.33 / +0.26, all three CIs above 0. The spread follows spend: $49 / $43 / $32 per game.
5. **The spending has costs.**
   - Money at shop entry is about $45 lower at Ante 7 and $38 lower at Ante 8 (pooled).
   - The agent rerolls less on its own.
   - Interest is slightly lower at Ante 8.
   - The net is the measured P. A future learned shop or economy may interact with it differently.
6. **Stage A's +0.591 is descriptive only.** The Stage B effect is smaller (+0.366). Quote only Stage B.
7. **Disclosures.**
   - A2 was adopted as the conservative option, not a council pass.
   - A4's interim looks were seen by the owner and not acted on.
   - Chunks were paused (worker-seconds include pauses).
   - B25 attempt 1 is excluded (no games).
   - The cross-machine split is covered by the identity check.
8. **What the size means.** The plan names LH2RAOa4 as "the reference since shop21 (+0.340 +/- 0.086)". RR adds
   +0.366 on top of it. These are sequential paired contrasts on different deal blocks, so do not sum them into one
   CI.

## Should-fix (non-blocking)
- S1: The readout states the effect only for all deals. Add the descriptive split above (no-reroll 0 / rerolled
  without swap +0.02 / RR-only swap +0.92), labelled as conditioned on what happened after the rule acted. It shows the
  mechanism cheaply.
- S2: In the write-up, cite the A2 adoption row (sha 65f28192), since the file header still says PROPOSED.
- S3: When building the next baseline, note that `replacement_rule.py` changed after the Stage B launch (cc3af6993,
  shop26 refactor). R/RR digests are unchanged and pins pass at HEAD, but the shop26 thread should keep RR's
  `Estimator(d, deal, visit)` seed path intact.

VERDICT: AGREE (HELPS; route: RR replaces R in the reference shop rule, LH2RRAOa4 is the next baseline)
