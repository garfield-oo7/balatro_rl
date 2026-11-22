# Round 30 Stage F: facts plan and go-forward rule (DRAFT v1, not frozen)

Written 23 Nov 2026 by the Round 30 thread, from the lever council PASS r2
(`advisor/round30_lever_{sol,opus}_r2.md`; campaign log row "Round 30 lever council PASS r2"). This plan is frozen
(sha256 and a log row) after a Sol + Opus plan council and **before any F1, F2 or Track S output is read**. Every later
change is a dated amendment row written before it takes effect.

## 0. What Round 30 is

**DC** is a scripted test-time rule. It buys the Director's Cut voucher ($10) when the shop offers it, then uses the
voucher's $10 boss reroll at Ante 8 when the boss shown is on a frozen list of deadly bosses. The arm is LHF2RR78DCAOa4
against the baseline LHF2RR78AOa4 (the three shop13c finals, obs v2, greedy). Everything else, AO included, is
unchanged. Stage F decides from records and engine probes whether DC is worth a spent-deal Stage A. It plays no agent
game that counts as evidence. A short Track S traces the Ante 7-8 losses in parallel.

Why DC: the deal fixes which boss a game meets (Round 29 boss list, 6,239 of 6,239 agree), and Ante 8 Boss win rates
differ widely by boss. In the 3,000 LHF-world Stage B games: Verdant Leaf 40/71, Cerulean Bell 36/58, Crimson Heart
16/74, Amber Acorn 10/78, Violet Vessel 3/60 (Sol r2 and Opus r2 recomputed; the thread reproduced the control-world
table, Leaf 38/57, Bell 35/55, Heart 16/62, Acorn 12/71, Vessel 3/55). The council's sizing target is **+0.5 points of
win rate** (Opus r2 central +0.45, range +0.3 to +0.6). How often a game owns Director's Cut is not measured; F1
measures it.

## 1. What "no games" means here

- Allowed: reading archived records; building no-play lists by stepping the engine without an agent (as
  `scripts/boss_list.py` does); one-deal engine path probes (F2) on a deal outside every verdict and reserved block.
  Probes are mechanism checks, never evidence for or against DC.
- Not allowed in Stage F: any agent game under a DC rule, any game on a candidate fresh block, any training.

## 2. Track D: DC feasibility

**F1. The no-play voucher list.** For each deal and Antes 1-8, the voucher each ante's shop offers when no voucher is
redeemed, no blind is skipped and no Voucher Tag fires. Two independent methods, as for the boss list: the engine's
own draw (`jackdaw-core/src/pools.rs`, the `Voucher<ante>` key and its `_resample` key) and a replica from the seed
string. Built for 980000-980999 (spent; joins to the Round 29 records) and for one candidate fresh block of at least
3,000 deals, chosen by the same unused-block scan as `round29/facts/data_facts.py` and recorded unreserved (the DC plan
reserves it at its freeze).
- **Validation (must be exact).** Against the shop19 money-facts probe records on the Mac,
  `~/personal_projects/balatro_rl/archive/jru/shop19_work/money/full2/games/*.json.gz` (shop13c_s1-s3+ov2, arm AO,
  deals 932000-932299, 900 games; each game's `probe` lists every shop visit's offers, vouchers included). Every
  (deal, ante) a probe game reached must match the list in both methods. Any mismatch: DC stops at F1 until explained.
- **Assumption checks**, each reported with its count: (a) no RedeemVoucher row in the 3,000 Round 29 Stage B control
  games and the 1,282 LHF games (the recorder logs every selected shop action; `rust_scripted_shop.py` event
  recorder and its RedeemVoucher mapping); (b) no skipped blind; (c) no Voucher Tag taken. A count above zero is
  reported and the list marked inexact for those games.
- **Ownership estimate.** Join F1's offers on 980000-980999 to each LHF-world game's recorded cash at its shop visits
  of the offering ante. DC is owned by the Ante 8 Boss when some visit in an ante that offered it had at least
  **$35** (the $10 price keeps RR78's $25 floor). Report also the $10 version, descriptive only.

**F2. The RerollBoss path.** On one probe deal outside every verdict and reserved block, through the production route
the DC arm would use (the panel controller, not `compat_env.py`, which skips action type 21):
1. RerollBoss is not legal without Director's Cut or Retcon, and is legal with Director's Cut at blind select.
2. $10 is debited exactly once; a second reroll in the same ante is not legal (`boss_rerolled`).
3. The new boss comes from `get_new_boss` (least used, `'boss'` stream; `select.rs:122-129, 161-201`).
4. The new boss shows in obs v2 and in the blind recorder's row for that blind (`blind_key`, target).
5. Each step is cited line by line against the game's Lua (`button_callbacks.lua:2718-2797`,
   `common_events.lua:2338-2383`). The live lockstep vetoes RerollBoss (`jackdaw docs/live.md:261`), so this check is
   engine against Lua source, disclosed as such.
6. Every reader of the no-play boss list (the LHF admission and screens, the round29 check gates, `boss_list.py
   --check`) is listed with what a rerolled Ante 8 boss does to it. A reader that would mis-gate a rerolled game is
   recorded as a build item for the DC plan, not a stop.
Any failure of items 1-5: DC stops at F2.

**F3. The deadly list, frozen here.** Ante 8 only: **Violet Vessel, Amber Acorn, Crimson Heart**. Source: Round 27
(966000-966599) and Round 29 Stage B (980000-980999) records; the 300-deal panel is never used to pick or tune the
list. Wall, Needle and Water at Antes 5-7 are out: a reroll there advances the shared `'boss'` stream and re-draws
every later boss, the Ante 8 one included (`rng.rs` `seed()`, `select.rs` `get_new_boss`), which breaks the deal-fixed
Ante 8 comparison and spends $10 while shops still follow. Re-adding them needs its own amendment and council.

**F4. Headroom (Sol's gate quantity).** Gross Ante 8 headroom on 980000-980999, LHF world, in points of win rate:
(100 / 3,000) x the sum over games that reach the Ante 8 Boss facing a listed boss and own DC under F1's $35 rule, of
(that boss's loss rate minus the mean loss rate of the four other showdown bosses), the rates taken from the Round 27
and Round 29 Stage B LHF-world pools. In-sample; reported beside the held-out Round 27 version.

## 3. Track S: the bounded Ante 7-8 trace (Linux, at most one working day)

One joined readout and one mechanism brief, on Round 29 Stage B (LHF world and control world, each named): the Ante 7
Big Blind and Ante 8 losses with clears in the denominator; entry hands, discards, cash, board and its changes, the
highest hand score against the target; the preceding Ante 6-7 shop decisions with their recorded RR evaluations.
Unknowns (no offer menu, no pre-action snapshot) are counted, not guessed. It is a description, not a cause.

## 4. Go-forward rule (frozen with this plan)

1. **DC goes to a Stage A plan** (spent deals 980000-980999 reused as the control after an identity check on the new
   route; its own plan council and freeze) when all hold:
   - F1 validation exact; F1 assumption counts reported;
   - Director's Cut offered at some Ante 1-8 on at least **25%** of the candidate block's deals;
   - F4 headroom at least **+0.3 points** under the $35 rule;
   - F2 items 1-5 pass;
   - the honesty ruling recorded (done: Sol r2, Opus r2, five conditions in `round30_lever_opus_r2.md`) and the owner
     told in plain words (the thread's reply of 23 Nov).
   DC does not wait for Track S.
2. **Defaults the Stage A plan starts from** (its council may change them, with reasons logged): at most 4 active Mac
   hours; stop if fewer than 30 rerolls per copy, or if the 95% upper end of the paired blinds difference through
   Ante 4 is below zero, or if the measured spread and timing cannot give 80% power for +0.5 points within 16 active
   Mac hours of fresh play (Sol r2; Opus r2's 30-hour ceiling is on record as the alternative). Primary of any fresh
   test: the deal-paired win difference, the mean of the three copy differences per deal, interval across deals; wins
   by final boss with rerolled games shown separately; never buys Retcon; AO in both arms; a Round 30 LHF admission.
3. **Track S yields a Round 31 candidate** only for a public-trigger action that recurs in all three copies with
   exposure times plausible effect of at least +0.3 points inside about 1,000 deals. Otherwise it closes as a facts note
   for shop26 Stage C and the learning lane.
4. **If DC stops** at F1, F2 or F4, Round 30 closes with its facts and the Mac time goes to a Track S candidate that
   passed rule 3, else back to shop26 Stage C.

## 5. Costs, machines, storage

Linux only; no Mac games. F1 lists: minutes per 1,000 deals (the boss list's method). F2: one probe deal. Track S: at
most one working day. Reading the shop19 probe records needs the 36 Mac files copied to Linux by explicit list with
sha256 (about 3.6 MB), or the check run on the Mac by ssh (a read, not a training or evaluation job). Disk: under
100 MB of lists and readouts, all in git except copies of archived records under `/tmp` or the job folder.

## 6. Build

Code (F1 lists, F2 probe, F4 and Track S readouts) is written on branch `round30` by Opus 5.5 high children under
pstack poteto-mode, with tests for the list methods and the probe. No change to any frozen route, existing arm or
baseline file. Outputs under `notes/decisions/rust_port/round30/facts/`.
