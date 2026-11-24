# shop26 Stage C pre-registration — DRAFT v1 (24 Nov 2026), not frozen, in council round 1

Planning only. Nothing here runs until this file is frozen after its council (Sol `gpt-6.2-sol` high, normal speed,
per the owner's 24 Nov rule; + Opus 5.5 high). The owner answered round 2 on 24 Nov (about 20:45 SGT): R2-1 **A**
(`REORDER_TRAIN = AO1`) and R2-2 **A** (he almost never sells a Blueprint that copies a strong joker).

Inputs: the approved plan `rust_port/shop26_plan.md` v4.1 (sections 4-9; owner "A, A, A", 19 Nov 17:30 SGT); Stage B
records `shop26/stageB/records/` (route "C1: value confirmed", bank 1,336 labels sha256 1f6f13cf...); gate council
notes `advisor/shop26_gate_{opus_r1,sol_r1,sol_r2}.md`; facts `shop26/stageC/facts/{code,data,process}_facts.md`.
Where this file and the plan differ, this file (once frozen) wins for Stage C, and each difference is listed in
section 12.

## 0. Owner decisions in force

- **22 Nov 2026, 00:00 SGT** (relayed by Lab after the read-only joker reordering audit), verbatim: "Approved:
  reorder-in-training is a REQUIRED arm in Stage C: AO runs at each shop exit from Ante 1, as a free scripted move (no
  step penalty, not counted toward the step cap, not in PPO's rollout), with no reward term. Judge it first on whether
  the agent buys and keeps Blueprint (mechanism readout), then on blinds. Also plan a dedicated AO2-vs-AO test on the
  current baseline (AO2 is NOT going into the baseline until that test passes)." Item 1 of that decision was not
  relayed to this thread.
- 21 Nov 23:25 SGT: planning only until frozen and reviewed; delete nothing without Agam's path-list approval
  (including `jobs/shop26/run/out`); Sol work on `gpt-6.2-sol`; jobs on the Mac when idle and on charge, Linux as
  identity partner or fallback; coordinate Mac time with Round 29 through the campaign log and the handoff.
- Baseline note (23 Nov): LHF2RR78AOa4 is the project baseline (Round 29). C1 and C2 compare inside shop26 (P against
  O and OT, all under the same reorder, no LH or RR), so the baseline change does not alter them; it changes section 10.
- 19 Nov: 0a (order in training as a free scripted reorder), 0c (goal: the agent learns the value of copy jokers,
  buying included; "the main priority now"), 0e-0g (his Blueprint habits), round 1 (plan v4 approved, all stages).

## 1. Question, and an honest forecast

**Question.** Does the agent's own buying and keeping of Blueprint change when (O) the joker reorder runs inside
training, and (OT) a teacher also shows the sale-then-buy; and, after that, does it beat more blinds?

**Forecast before any data** (from the facts; for the council to challenge):
- The fixed parents buy about 1.9 Blueprints per 1,000 games (shop buys 0.93 + pack picks 1.00; data_facts 4). They
  keep their own Blueprints (2 of 29 sold within one blind), but sell 71% of the Blueprints rule K forced on them (39%
  at the first shop after the buy; s2 79%, s1 18%, s3 17%; data_facts 2). All of Kk - Kf (+0.70) comes from those
  sales: +0.99 blinds per sold game, exactly 0 on kept games.
- **O (reorder alone, AO1).** In training a bought joker now lands where AO1 puts it, so a Blueprint can copy from
  Ante 1. That may raise Blueprint's learned value, but the agent meets about 23 Blueprint games per +1M steps at the
  parents' rate (1.9 per 1,000 x about 12,000 games), so the forecast is a small or unmeasurable change in buying.
- **OT (buy teacher).** The bank shows buys only, never a keep or a decline. The nearer Stage B guide for a buy-only
  teacher is Kf - base (+0.13, CI -0.14..+0.40), not V (+0.83). The (kept) line is the crux.
- **Count floor.** Plan section 4's (kept) line needs at least 30 Blueprint acquisitions per candidate arm. At the
  parents' rate, 3 copies x 1,000 games give about 6, and the extra block about 6 more. Unless buying changes a lot,
  **O and OT land in HOLD on the plan's count rule.** Section 5.3 proposes a fix for the council.

## 2. Arms (C1: 3 lineages x 1 copy per arm, +1M steps from the shop13c finals)

| Arm | Training | Status |
|---|---|---|
| `P` | shop19 F recipe, no reorder in training | control (approved) |
| `O` | P + the reorder `REORDER_TRAIN` at every shop exit from Ante 1, as a free scripted move | **REQUIRED** (owner, 22 Nov) |
| `OT` | O + the copier teacher (plan section 4) | approved candidate |

- **`REORDER_TRAIN = AO1`** (owner, R2-1 answer A, 24 Nov 2026). The parameter stays named so code and records say
  which reorder ran; AO2 is listed only as the alternative the owner did not pick.
  - `AO1` (**chosen**; the owner's text taken literally): AO VERSION 1's decision rule (`joker_order_rule.py`, score S,
    keys S, P, M, R) run at shop exits of **Antes 1-8**. AO v1's scope today is Antes 3-8 (`joker_order_rule.py:53`),
    so AO1 is a new variant, never built or measured at Antes 1-2. Cost per call about 1 ms. It leaves more copiers
    idle than AO2 (158 vs 41 of 3,236 copier copies on the same Stage B boards; o2 record).
  - `AO2` (not chosen; Stage B's frozen family record, `records/o2.json`): already Antes 1-8; equals AO v1 on boards without a
    copier in Antes 3-8; in Antes 1-2 it moves only copier boards. About 0.6 s per copier board on Linux (code_facts 7);
    an estimated 40-150% slower O and OT lanes, measured at the smoke.
  - Because `AO1` is chosen, Stage B's O2 record ("AO2 replaces AO in evaluation, training, K's ranking and the labels") is
    superseded for Stage C by the owner's decision, and this is logged as an owner amendment. The bank, the probe
    states, the parent-selection rule and Stage B's live-target counts were all made under AO2; section 12 lists what
    that changes.
- **Evaluation:** every C1 copy, P included, is evaluated greedy under the same reorder `REORDER_TRAIN`, at the same
  scope (Antes 1-8), so P, O and OT differ only in training.
- **Keep teaching: open council question K** (section 5.2). This draft adds no fourth arm.
- Seeds: one PPO seed and one training-deal stream per lineage, shared by P, O and OT of that lineage (cross-arm
  pairing), prelisted and unused by any earlier continuation of the shop13c finals (code_facts 2 lists the used ones):
  proposed PPO seed K+80 and prefix `TRAIN{K+80}x`, first-reset numeric deals 81-87 (K = 1, 2, 3). Council confirms.

## 3. The free scripted move (owner's three properties as acceptance tests)

The native training vector has no scripted step today: every `step` costs -0.02, adds one agent step and counts toward
the 600 cap (`native.rs:177-200`, `obscompat.rs:470-479`), and the only training layer that drives scripted steps
(`spectral_layer.py`) pays that cost. The evaluation route's AO already moves jokers with scripted swaps that cost
nothing and do not count toward the cap. Stage C therefore needs:
- a `native/` change: `step_one_scripted(i, a)` (plan section 5), SwapJokersLeft in a shop only, fail-closed;
- the layer `scripts/joker_order_layer.py` (plan section 5);
- a new `balatro_native` module build on the Mac (none is built on either machine today; checked 22 Nov on both), the
  clean-clone regression (AGENTS.md "Tests", `native/` changed), and **training on the Mac only** (Linux has never
  trained on the native route; check G6 never ran, process_facts 1).

Acceptance tests, each a launch blocker:
- **T1 no step penalty:** a reorder-plus-NextRound transition returns exactly the reward of NextRound alone
  (same as the evaluation route on the same live state).
- **T2 not counted toward the cap:** agent-step count, action count and remaining budget after the transition equal
  those of NextRound alone; a multi-swap exit at charged step 599 still lets the 600th agent decision happen.
- **T3 not in PPO's rollout:** the rollout buffer holds one entry for the transition, the NextRound the policy
  sampled, with its log-probability under the original mask; the swaps never appear as actions, observations or
  rewards in the buffer.
- **T4 no reward term:** the reward function's code and its golden records are unchanged with the flag on.
- **T5 same as evaluation:** the whole reorder-plus-NextRound transition equals the Python evaluation route on the
  same live state (game hash, next observation with shop rows, table, mask, reward, counters, table RNG), including a
  reset between `step_async` and `step_wait` and a second env finishing normally (plan section 9).
- **T6 flag off changes nothing:** trainer arguments, manifest and golden records equal today's with the flag off.

## 4. The copier teacher (arm OT)

- Labels load straight from the Kk side files (full observation, mask, table and row per label; code_facts 3). The
  loader recomputes the bank sha256 (1f6f13cf..., recomputed from the files on 21 Nov: equal) and every `obs_sha`
  before the first update, and refuses on any mismatch.
- Per lineage: 452 / 474 / 410 fitting labels; Blueprint 237 / 252 / 260, Brainstorm 215 / 222 / 150. Proposal: fit
  both copiers (Brainstorm's buy alone measured +0.56, CI +0.26..+0.86, in Stage B); every batch holds Blueprint sale
  and buy rows. Council decides.
- Loss: masked cross-entropy of the labelled row over the full saved mask (`lh_teacher`'s v1 loss form), coefficient
  1.0, batch `min(256, n)`, fixed seeded order. **On for updates 1-195, off afterwards**: `lh_teacher` has no off
  switch today, so the build adds one, with a test that no teacher step runs after update 195.
- The +500k milestone file holds the weights after update 195 (code_facts 2); it is the probe checkpoint, bound to its
  sidecar's update count.
- Probe deals 925500-926999 stay held out from fitting and tuning. The 492 valid probe-deal labels are not in the bank.

## 5. Readouts and gates

### 5.1 Mechanism readout first (owner: "first on whether the agent buys and keeps Blueprint")
Each candidate arm (O and OT) is read on its own against the matched P copy of each lineage. **O gets its own verdict;
it is not only a step towards OT.**
- (took) and (stayed) are teacher-probe lines: they apply to OT only.
- For O and OT: (games) Blueprint acquisitions (shop buys and pack picks) and blind entries holding a Blueprint with a
  live target (live under AO1, the reorder the game ran), per 1,000 games, above the matched P copy in each lineage; (kept) at most 25% of the arm's Blueprint
  acquisitions sold within one blind, and at least half of the blind entries that hold a Blueprint hold it with a live
  target; (no collapse) pooled mean blinds at most 0.33 below P's.
- Brainstorm is printed beside every line and never clears or blocks one.

### 5.2 Council question K: how keeping is taught and measured
The bank never shows keeping or declining (0 of 598 eligible Blueprint offers came on a board with nothing to copy;
data_facts 4). Options for the council (none chosen here):
- K0: as approved. Buy teacher only; (kept) measures keeping.
- K1: a keep term in OT's teacher on the same schedule: a loss that lowers the probability of selling a held copier
  whose target is live under AO1, computed on rollout states in shop and pack phases. It is a policy loss,
  never a reward; whether a rule-conditioned loss counts as a teacher under the project's rules is for the council.
- K2: a scripted keep rule (Kk's sale mask) in training and evaluation for a separate arm. Keeping then holds by
  construction, and the arm measures buying only.

Owner input (R2-2 answer A, 24 Nov): he **almost never** sells a Blueprint that copies a strong joker. So keeping is
the target behaviour: in (kept), selling a copier whose target is live under AO1 counts against the arm, and the
council judges K0, K1 and K2 on whether they teach that keeping without a reward term. The choice stays the council's.
Kk-state labels are not usable as they stand: at Kk exits only hashes are saved, and the agent chose with the sale
masked (data_facts 3).

### 5.3 The count floor (proposal for the council)
The (kept) line needs 30 Blueprint acquisitions per arm, which the parents' rate cannot reach in 6,000 games. Proposal:
read the mechanism also **per opportunity**: on every recorded exit with an eligible Blueprint offer (about 37-39 per
1,000 deals per lineage), the share the copy buys, and the fate of each buy. Size the evaluation by an opportunity
count fixed now (for example at least 100 eligible Blueprint offers per arm), drawing further deals from a prelisted
unspent block until the count is met. The council fixes the count, the block and the rule before any C1 readout.

### 5.4 Then blinds (owner: "then on blinds")
- C2 as approved (plan section 6) tests one passing arm against P, 30 new copies, on parent-selected Blueprint
  opportunity deals; it needs the overlap and precision screens.
- The reorder acts in every game, not only on Blueprint deals, so **O's blinds verdict needs ordinary deals as well**.
  Precision on 1,000 ordinary deals: 3 copies per arm read about +/-0.33, 15 copies about +/-0.11 (shop19). For scale,
  AO at test time on fixed agents read +0.31 (entry 47). The council fixes O's blinds design (copies, deals, endpoint)
  before any C1 readout, with the C2 precision freeze below.
- Before any C1 readout the council freezes: the smallest worthwhile conditional gain (planning value +0.30 blinds per
  parent-selected deal), the power method (planning arithmetic: about 0.29 detectable at a training-copy sd of 0.2,
  0.37 at 0.3; data_facts 5), the overlap counting rule, and O's blinds design.

## 6. Code, pins and identities
- The training code (`train_ppo_baseline.py`, native vector, `native/`), the observation code, AO2, K, the recorder and
  `Rebuilt` are byte-identical to the Stage B code 97fa9d015 at today's head. Three pinned files changed for Rounds
  27-29 (`replacement_rule.py`, `rust_scripted_shop.py`, `rust_shop_panel.py`), so Stage B's expected identity fails
  by bytes at head (code_facts 4).
- Proposal: the Stage C build head gets its own expected identities. Before any probe readout, `Rebuilt` at the build
  head must reproduce every saved label's observation sha256, mask and table (1,336 fitting + 492 probe labels) and
  every probe path's sale-to-buy step (116 paths). Any mismatch: rebuild in a job copy at 97fa9d015 instead.
  This rebuild replays the Stage B games as they were played, under AO2 and the Stage B arms, whatever
  `REORDER_TRAIN` is: it proves the saved states, not AO1. Checking the labels under AO1 is council item AO1-carry.
- Every s26 arm is fenced to Stage B deals (`shop26_stage_b.py:59-64`). Stage C adds its own arms and deal permission;
  the Stage B fence stays as it is.
- **Reorder rule (AGENTS.md "Joker reorder: never drop it", owner 22 Nov):** every Stage C evaluation arm sets `ao` or
  `ao2`, P's evaluation included (P differs only in training). An `AO1` arm (AO v1's rule at Antes 1-8) must carry
  `ao=True` with its ante scope as a separate parameter, so `tests/test_ao_rule.py` and `scripts/ao_check.py` pass on
  it; no Stage C arm joins `LEGACY_NO_REORDER_ARMS`.
- **`native/` and Round 30** (amendment A1, `round30/amendment_A1.md`, 23 Nov): Round 30 no longer changes `native/`,
  but its pinned obs v2 digest (`public_view.digest()`) covers `native/crates/balatro_native/src/*.rs` and every
  `V2_SOURCES` file. Round 30 stopped at Stage A (23 Nov) and lifted this hold. Stage C's `native/` change still lands on
  shared branches only after its own clean-clone regression and golden records, and the campaign log is checked first
  for any later experiment that pins the obs v2 digest. The Stage C module build on the Mac comes from that branch, with the clean-clone regression
  and golden records at its head.

## 7. Machines and Mac time
- Training: the Mac only (section 3). Evaluation: the Mac when idle and on charge; Linux as fallback and as the
  identity partner for the evaluation arms (a short Linux-Mac identity on a few deals before Linux plays any counted
  game). Every launch logs `ssh mac uptime` and `pmset -g batt`.
- Other experiments share the Mac (Rounds 29-31 are done; Round 32 is a facts pass on spent deals, 24 Nov). Stage C
  needs about two days of build before any job. Threads take the Mac in turn: each launch writes a `mac-claim` row in
  the campaign log, and no thread starts a Mac job while another's claim is open. Never stop another thread's job.
- Estimated Stage C cost on the Mac: C1 training about 1.5-1.8 h (AO1 costs about 1 ms a call, measured again at the smoke), C1 evaluation about 1.1-1.9 h per
  1,000 games per copy, more if section 5.3 adds deals.

## 8. Deals
C1 evaluation 971000-971999; C1 extra block 973000-973999; C2 parent scan 934000-938999; C2 ordinary block
939000-939999; screen games replay the probe block 925500-926999. All are unspent and unreserved (process_facts 4).
927000-929999 stays unspent. The AO2-vs-AO test (section 10) and any section 5.3 deals take a new block from the unseen
list (for example 944000-949999), reserved at its freeze. Round 30 (DC) stopped at Stage A (23 Nov): 983000-985999 and 953000-955999 are released unplayed;
probe deal 988006 and 980000-980999 are spent. Stage C avoids the spent deals.

## 9. Storage (nothing is removed)
`jobs/shop26/run/out` (3.5 GB) is the only copy of Stage B's games and side files. Stage C needs the Kk side files
(labels, probe paths), the AO2 and scan side files of the probe block (weak-board controls) and the K and AO2
`results.json` rows. Proposal: copy (not move) the whole out to the Mac backup by explicit file list with sha256, and
the side folders (about 117 MB) to the Stage C job copy on the Mac. Finalizing these outs removes the uncompressed
originals, so it waits for the owner's approval with a path list, at Stage C's close-out.

## 10. The AO2-vs-AO test on the current baseline (own file, own freeze)
Owner: "AO2 is NOT going into the baseline until that test passes." It gets its own pre-registration
(`shop26/stageC/ao2_vs_ao_baseline.md`, to draft), frozen on its own, so it neither blocks C1 nor waits for it. Facts
that shape it:
- **The current baseline is LHF2RR78AOa4** (Round 29 HELPS, council PASS r1, d60d5117e; +0.153 blinds per deal
  [+0.108, +0.197] on 980000-980999; wins 8 gained, 7 lost of 3,000 paired games; panel row pending). It replaced
  LH2RR78AOa4. The test is therefore **LHF2RR78AOa4 (AO) against LHF2RR78AO2a4 (AO2)**. If another baseline is adopted
  before this test freezes, the test follows it.
- No `LHF2RR78AO2a4` arm exists. RR's estimator scores boards in AO v1's order, so in such an arm RR would rank trades
  in a different order from the one AO2 plays (code_facts 5). The arm needs code and a decision on RR's order. The
  pinned code admits LHF only on the Round 29 routes, so a fresh LHF evaluation also needs its own admission.
- AO2 differs from AO only on copier boards: about 2.4% of games hold a copier at a shop exit. Stage B's O2 on those
  games was +0.107 blinds (CI -0.116..+0.331), measured on the AO2 arm **without LH or RR**, so it is not evidence about
  the baseline. Over all games that is about +0.003 blinds: **a blinds gain over all games is probably not resolvable.**
- So the design plays only deals where the baseline holds a copier at a shop exit (outside them the two arms are equal
  by construction, proved on a control sample), and its pass rule (for example: idle copiers fall, and a harm bound on
  copier games) and its deal selection are fixed before any game.

## 11. Open items
Owner round 2 is answered (R2-1 A: `REORDER_TRAIN = AO1`; R2-2 A: almost never sells). Council:
- **AO1-carry** (new with R2-1): the bank's 1,336 labels, the 492 probe labels, the 116 probe paths and Stage B's
  "C1: value confirmed" route were all made under AO2, while Stage C trains and evaluates under AO1. Are the labels
  still valid buy targets under AO1 (does the bought copier have a live target under AO1 on the label's board)? Does
  the plan need a label and probe re-check under AO1 as a post-freeze gate before training, and what fails it?
- K; section 5.3's count rule; O's blinds design and the C2 precision freeze; fitting Brainstorm
rows; seeds; the identity route of section 6; the AO2-vs-AO test design.

## 12. Differences from plan v4.1
- Arm O is required and gets its own mechanism verdict (owner, 22 Nov); plan section 4 preferred OT and let O advance
  only on OT's lines.
- The reorder in training runs from Ante 1 (owner). With `REORDER_TRAIN = AO1` (owner, R2-1), training and evaluation use AO1, not
  AO2 as Stage B's O2 record says; the teacher's labels and probe states were made in AO2 games, and the C2 parent rule
  and screens are re-based on AO1. Whether the AO2-made labels, probe states and Stage B's "value confirmed" route
  carry over to AO1, and what check proves it, is council item AO1-carry (section 11).
- AO2 enters no baseline until its own test passes (section 10).
- Training is on the Mac only, after a native module build (none exists today).
