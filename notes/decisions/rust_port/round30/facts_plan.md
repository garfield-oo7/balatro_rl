# Round 30 Stage F: facts plan and go-forward rule (v3, FROZEN 23 Nov 2026)

Written 23 Nov 2026 by the Round 30 thread, from the lever council PASS r2
(`advisor/round30_lever_{sol,opus}_r2.md`). v2 applies the plan council r1 blocking items (Sol S1-S4 and Opus B1-B3,
`advisor/round30_factsplan_{sol,opus}_r1.md`) and their should-fix items; the change list is in section 7. v3 applies
the r2 items (section 8). Plan council PASS r3 (Sol r3 and Opus r3 AGREE). This plan is frozen (sha256 and a log row)
after the Sol + Opus plan council and **before any F1, F2, F4 or Track S output is
read**. Every later change is a dated amendment row written before it takes effect.

## 0. What Round 30 is

**DC** is a scripted test-time rule. It buys the Director's Cut voucher ($10) when the shop offers it and the agent
keeps $25 after paying, then uses the voucher's $10 boss reroll at the Ante 8 Boss blind select when the boss shown is
on a frozen list of deadly bosses. It buys at shop visit entry, before the network and RR act. The arm is LHF2RR78DCAOa4 against the baseline LHF2RR78AOa4 (the three shop13c
finals, obs v2, greedy). Everything else, AO included, is unchanged; the arm never buys Retcon. Stage F decides from
records and engine probes whether DC is worth a spent-deal Stage A. It plays no agent game that counts as evidence.
A short Track S traces the Ante 7-8 losses in parallel.

Why DC: the deal fixes which boss a game meets (Round 29 boss list, 6,239 of 6,239 agree), and Ante 8 Boss win rates
differ widely by boss. In the 3,000 LHF-world Stage B games: Verdant Leaf 40/71, Cerulean Bell 36/58, Crimson Heart
16/74, Amber Acorn 10/78, Violet Vessel 3/60 (Sol r2 and Opus r2 recomputed; the thread reproduced the control-world
table). The council's sizing target is **+0.5 points of win rate** (Opus r2 central +0.45, range +0.3 to +0.6). How
often a game owns Director's Cut is not measured; F1 and F4 measure it.

**Disclosure.** While checking premises, the Opus plan seat read the shop19 probe records (the F1 validation block,
932000-932299, below) and reported Director's Cut in 109 of 1,800 (deal, ante) cells seen, on 93 of 300 deals, at
the antes those games reached. This is the validation block, not the candidate block, and no gate below reads it.

## 1. What "no games" means here

- Allowed: reading archived records; building no-play lists by stepping the engine without an agent (as
  `scripts/boss_list.py` does); engine-level probes on one deal outside every verdict and reserved block. Probes are
  mechanism checks, never evidence for or against DC.
- Not allowed in Stage F: any agent game under a DC rule, any game on the candidate block, any training, any change
  to `native/` or to a frozen route, arm or baseline file.

## 2. Track D: DC feasibility

**Definitions.** "Ante" of a shop visit is `round_resets.ante` at that visit (as shop19's `money.md` defines it). Ante
k's voucher is the one in the shop during Ante k (drawn at the end of the Ante k-1 Boss, or at the run start for
k = 1); a DC bought in an Ante 8 shop can be used at the Ante 8 Boss select. "Visit entry" is the first shop state of a
visit, where the recorder writes `visits[].dollars_in`.

**F1. The no-play voucher list.**
- *Content.* For each deal and Antes 1-8, the voucher in the shop when no voucher is redeemed, no blind is skipped and
  no Voucher Tag fires. Two independent methods, as for the boss list: (i) the engine's own draw (`jackdaw-core`
  `pools.rs` draw with the `Voucher<ante>` key and its numbered `_resample` keys, at reset and at `end_round_final`),
  and (ii) a replica from the seed string, which must model the pool's prerequisites and its exclusion of a voucher
  already in the shop (`pools.rs:238-244`). Record the engine provenance of each method (crate commit; wheel sha256)
  and of the validation records (jackdaw 0.2.3 macOS wheel, sha256 cded1ff5...).
- *Blocks.* (a) 932000-932299 (validation); (b) 980000-980999 (spent; joins to the Round 29 records); (c) the
  **candidate block 983000-985999** (3,000 deals). Before F1 runs, a pre-read check confirms (c) is unplayed: no
  data, run folder, archive or campaign-log row on either machine names a deal in it as played or reserved (the
  `round29/facts/data_facts.py` scan method). If any is, (c) becomes 953000-955999, checked the same way; if both
  fail, F1 stops and the plan is amended. The block is recorded unreserved; the DC plan reserves it at its freeze.
- *Validity (all must hold, else F1 FAILS).*
  1. Engine and replica agree on every (deal, ante) of all three blocks.
  2. Against the shop19 money-facts probe records on the Mac,
     `~/personal_projects/balatro_rl/archive/jru/shop19_work/money/full2/games/*.json.gz` (shop13c_s1-s3+ov2, arm AO,
     900 games; each game's `probe` has one row per shop step, with the shop's offers): for every recorded shop visit,
     the voucher at visit entry equals the list for its (deal, ante). A missing or unreadable record, or any mismatch,
     is a failure. Report the cells checked per ante (the late antes rest on few cells: the probe games reached Ante
     7 on about 96 deals and Ante 8 on about 45).
  3. Round 29 Stage B records: exactly the expected 3,000 control and 1,282 played LHF game keys, each with complete,
     readable blind and shop-event streams. Missing, duplicate, malformed or unverifiable records fail F1.3. Each
     blind sequence is checked from Ante 1 Small through its recorded terminal fight and reconciled to the game
     outcome; zero skipped blinds and zero RedeemVoucher events are required. Zero skipped blinds also rules out a
     Voucher Tag: on the Red Deck a tag comes only from skipping a blind (`select.rs:79-89`; the Anaglyph Deck path,
     `tags.rs:327-333`, does not apply, and Diet Cola's Double Tag only copies a later tag). Offers, skips, tags and
     redemptions are still logged live in both arms in Stage A.
  After an F1 failure, DC resumes only through a dated amendment that explains the cause and an exact re-validation of
  the rebuilt list.
- *Share.* The share of candidate-block deals where Director's Cut is offered at some Ante 1-8.

**F2. The RerollBoss path, at engine level.** No production route can issue RerollBoss today: the native action
table drops action type 21 (`native/crates/balatro_native/src/table.rs:33-34, 144-146`; `compat_env.py` likewise), and
the scripted rules act only by table index. So items 1-5 run on a jackdaw `Game` for one probe deal outside every
verdict and reserved block, put into state by a snapshot edit (as `boss_list.py`'s engine method does), with action
type 21 checked against jackdaw-env's own mask and step:
1. With no Retcon and `bankrupt_at = 0` (the engine compares cash above the bankruptcy floor, `select.rs:132-134`):
   RerollBoss is refused without Director's Cut, and refused with Director's Cut but less than $10; it is legal with
   Director's Cut and at least $10 at blind select with the Boss on deck.
2. A real offered Director's Cut is redeemed through RedeemVoucher: ownership set, $10 debited once.
3. The reroll debits $10 exactly once, sets `boss_rerolled`, and a second reroll in the same ante is refused.
4. The new boss is the next least-used eligible showdown boss drawn from the shared `'boss'` stream
   (`select.rs:110-129, 161-201`), and the upcoming boss shown at blind select changes to it.
5. Each step is cited line by line against the game's Lua: `button_callbacks.lua` 2784-2798 (button gate) and
   2800-2853 (reroll body), and `common_events.lua` 2338-2383 (`get_new_boss`). (jackdaw's doc comment on
   `reroll_boss`, `select.rs:110`, cites 2718-2765; the lines above are the ones checked against the extracted Lua.) The live lockstep vetoes RerollBoss
   (jackdaw `docs/live.md:261`), so this is engine against Lua source, disclosed as such.
Any failure of items 1-5: DC stops at F2.

Recorded for the DC plan, not F2 failures:
6. **Build item: a scripted-only RerollBoss route** (never in the network's mask; the greedy policy's table and mask
   unchanged), with normal step accounting, cache refresh and recording. It changes `native/`, so it needs the
   clean-clone regression. RerollBoss is issued only with the Boss on deck (`action.rs:474-479` also allows it with
   Small or Big on deck). Its smoke checks: a real Director's Cut bought by the scripted layer through its table
   index (ownership bit set, $10 debited once, event logged); then, at Ante 8 with the Boss on deck: the shown boss changes at blind select;
   after selecting it the blind recorder has the new `blind_key` and its normal target; obs v2's blind-effect block
   (boss flag, mult, debuffs; `observation.rs:723-736`; obs v2 has no boss-key channel) matches the new boss.
7. **Readers.** Every reader of the no-play boss list (LHF admission and screens, the round29 check gates,
   `boss_list.py --check`) and of the live boss (`Valuation.target = boss_target(raw)`, `rust_scripted_shop.py:575`,
   read by the shop valuations at `:769` and `:807`) is listed with what a rerolled Ante 8 boss does to it. The Ante 8
   shops value against the boss shown before the reroll.
8. **Owned-voucher input (descriptive).** Obs v2 sets one bit per owned voucher (`observation.rs:714-721`, global
   [90:122]); the network has likely never seen it set. On a sample of recorded decision states, count how often each
   copy's greedy action changes when the Director's Cut bit is set. The DC plan decides whether the bit stays visible,
   and says why.

**F3. The deadly list, frozen here.** Ante 8 only: **Violet Vessel, Amber Acorn, Crimson Heart**. Source: Round 27
(966000-966599) and Round 29 Stage B (980000-980999) records; the 300-deal panel is never used to pick or tune the
list. Wall, Needle and Water at Antes 5-7 are out: a reroll there advances the shared `'boss'` stream and re-draws
every later boss, the Ante 8 one included, which breaks the deal-fixed Ante 8 comparison and spends $10 while shops
still follow. Re-adding them needs its own amendment and council. The reroll happens once, at the Ante 8 Boss blind
select after the last Ante 8 shop.

**F4. Headroom (the gate quantity), exact definition.**
- *World.* The Round 29 Stage B LHF world on 980000-980999: the played LHF game where Round 29 played one, else the
  named control fill (`data/round29_lhf_980000/README.md`). 3,000 games, all in the denominator.
- *Purchase.* A game buys DC at the entry of its first shop visit, over all antes whose F1 voucher is Director's Cut,
  whose `dollars_in` is at least $35 (a later visit in the same ante qualifies after an earlier visit below $35). The
  live DC rule uses the same trigger: it buys at visit entry, before the network and RR act. A game with a missing visit or blind record counts as not buying (counted and reported).
- *Reroll.* A buying game rerolls when it reaches the Ante 8 Boss, the boss is on the F3 list, and its recorded cash
  at that blind's entry (`blinds[].entry_dollars`) is at least $20 (the $10 reroll plus the $10 the purchase removed
  from the baseline path).
- *Loss rate* of a boss: non-wins over arrivals at the Ante 8 Boss with that `blind_key`, a dead end or truncation
  counted as a loss.
- *Value per reroll.* The listed boss's loss rate minus the equal-weighted mean loss rate of the four other showdown
  bosses (the engine draws uniformly among the least used; at Ante 8 the current boss is the only one used).
- *Two versions.* (a) in-sample: boss loss rates estimated in the same LHF world; (b) cross-block sensitivity: boss
  loss rates from the Round 27 LH2RR78AOa4 games on 966000-966599, applied to the same Round 29 exposure set (Round 27
  has no LHF world and helped pick the list, so it is a sensitivity, not held-out).
- *Gate value* = the **smaller** of (a) and (b), in points of win rate: 100 x (sum of the value per reroll over
  rerolling games) / 3,000, unrounded.
- *Report* purchase-qualified and reroll-qualified counts by copy, boss and purchase ante; the predicted rerolls per
  copy (used by the Stage A stop rule); the share of games that buy at any ante (they carry the purchase cost and the
  divergence noise); and, descriptively, the $10-buy version.
- F4 is a gross scenario under baseline play: it ignores the purchase's cost and any change in play after it.

## 3. Track S: the bounded Ante 7-8 trace (Linux, at most one working day)

One joined readout and one mechanism brief, on Round 29 Stage B (LHF world and control world, each named): the Ante 7
Big Blind and Ante 8 losses with clears in the denominator; entry hands, discards, cash, board and its changes, the
highest hand score against the target; the preceding Ante 6-7 shop decisions with their recorded RR evaluations.
Unknowns (no offer menu, no pre-action snapshot) are counted, not guessed. It is a description, not a cause.

**Candidate rule (mechanical).** Track S names a Round 31 candidate only if all hold:
1. one executable public trigger (a condition the rule can read at decision time) and one action, both defined in
   writing, for one named blind and one named world;
2. each game counted once, at its first observed qualifying decision, per copy over all 3,000 games of the named
   world; losses and clears counted separately; games where the records cannot tell stated separately; the trigger
   occurs in all three copies;
3. a conservative estimate E (points of win rate) = 100 x (qualifying losses x f_save x w - qualifying clears x
   f_risk x w) / 3,000, where f_save is the assumed extra-clear fraction, f_risk the assumed fraction of baseline
   clears put at risk (each justified separately, with its basis), and w the win rate observed downstream of the same
   blind's clears in the same world. If the records cannot support f_save and f_risk, Track S closes as a facts note;
4. E is at least +0.3 points and (2.8 x 0.041 / (E / 100))^2 <= 1,000 (0.041 is the Round 29 deal-level spread of the
   win difference, a fixed, optimistic planning value); the 0.073 (Round 27) sensitivity is reported beside it. A
   later pilot estimates the spread for its own design.
A Sol + Opus council judges the basis of f_save and f_risk before the candidate advances. Otherwise Track S closes as
a facts note for shop26 Stage C and the learning lane.

## 4. Go-forward rule (frozen with this plan)

1. **DC goes to a Stage A plan** (spent deals 980000-980999 reused as the control after an identity check on the new
   route; its own plan council and freeze) when all hold:
   - F1 validity 1-3 hold;
   - Director's Cut offered at some Ante 1-8 on at least **25%** of the candidate block's deals;
   - the F4 gate value is at least **+0.3 points**;
   - F2 items 1-5 pass;
   - the honesty ruling recorded (done: Sol r2, Opus r2, five conditions in `round30_lever_opus_r2.md`) and the owner
     told in plain words (the thread's reply of 23 Nov 2026).
   DC does not wait for Track S.
2. **Defaults the Stage A plan starts from** (its council may change them, with reasons logged):
   - at most 4 active Mac hours;
   - stop if any copy rerolls fewer than half the count F4 predicts for that copy on the Stage A deals, or zero times;
   - stop if the 95% upper end of the paired difference in blinds beaten before the Ante 8 Boss (0-23) is below zero;
   - stop if the measured deal-level spread and timing cannot give 80% power, at the smaller of +0.5 points and the F4
     gate value, within 16 active Mac hours of fresh play (Sol r2; Opus r2's 30-hour ceiling is on record);
   - carried requirements: archive replay identity on a sample of the new control route; treatment prefix identity up
     to the first DC purchase; full identity on a random sample of screened-out deals played in both arms (or the
     unscreened paired test priced under the same budget); population weights restored for screened zeros; deals with
     a DC offer and an unlisted boss included, to measure the purchase cost; live logging of offers, skips, tags and
     redemptions; RedeemVoucher on `v_retcon` masked in the DC arm (Retcon enters the pool once DC is redeemed);
     purchase ante, post-purchase cash, interest and later RR opportunities reported; both the original and the
     selected Ante 8 boss and the reroll step logged; the boss-list diagnostic allows the logged Ante 8 substitution
     while the progression, target and win-accounting gates stay; a Round 30 LHF admission; AO in both arms.
   - Primary of any fresh test: the deal-paired win difference, the mean of the three copy differences per deal,
     interval across deals; wins by final boss with rerolled games shown separately.
3. **Track S** advances a Round 31 candidate only by section 3's rule.
4. **If DC stops** at F1 (validity, or a share below 25%), F2 or F4, Round 30 closes with its facts and the Mac time
   goes to a Track S candidate that passed section 3, else back to shop26 Stage C.

## 5. Costs, machines, storage

Linux only; no Mac games. F1 lists: minutes per 1,000 deals (the boss list's method). F2: one probe deal. Track S: at
most one working day. The shop19 probe records (36 files, about 3.6 MB) are copied to Linux by explicit list with
sha256, or the check runs on the Mac by ssh (a read, not a training or evaluation job). Disk: under 100 MB of lists
and readouts, in git, except copies of archived records under the job folder.

## 6. Build

Code (F1 lists, F2 probe, F4 and Track S readouts) is written on branch `round30` by Opus 5.5 high children under
pstack poteto-mode, with tests for the list methods and the probe. No change to `native/`, any frozen route, existing
arm or baseline file. Outputs under `notes/decisions/rust_port/round30/facts/`.

## 7. Changes from v1 (plan council r1)

- F1: fixed candidate block 983000-985999 with a pre-read unplayed check and a fallback (Sol S1); validation block
  932000-932299 added to the build list, cells per ante reported, every check a pass/fail, Voucher Tag "not
  established" and carried live (Sol S1; Opus should-fix 1, 5); "ante" defined; engine provenance recorded; replica
  models the in-shop exclusion (Opus should-fix 2-4); share below 25% is an F1 stop (Sol S1).
- F2: engine level, since no production route has RerollBoss; the scripted-only route is a DC-plan build item with a
  smoke, not an F2 failure (Opus B1, Sol S2); cash refusal, real DC redemption, Lua lines 2784-2798 and 2800-2853;
  obs v2 checked through the blind-effect block (Sol S2, Opus should-fix 6); live-boss readers; owned-voucher bit
  check (Opus should-fix 6, 7).
- F4: one world, purchase at visit entry with $35, reroll needs $20 at Ante 8 Boss entry, equal-weighted
  replacements, the smaller of in-sample and the Round 27 cross-block sensitivity gates, per-copy predicted rerolls
  (Sol S3, Opus B3).
- Stage A defaults: reroll stop at half of F4's prediction (Opus B2); harm on blinds before the Ante 8 Boss; power at
  the smaller of +0.5 and F4; Retcon masked; screen-negative sampling and the other carried items (Sol should-fix,
  Opus should-fix 8-11).
- Track S: a mechanical candidate rule with a named estimate, judged by a council (Sol S4, Opus should-fix 12).

## 8. Changes in v3 (plan council r2)

- F1.3: exact game keys, complete streams, full blind-sequence reconciliation; missing or unverifiable records fail
  (Sol r2 S1, text as proposed).
- Track S: one blind and one world, each game counted once, f_save and f_risk separately, a fixed power check at the
  0.041 spread with the 0.073 sensitivity (Sol r2 S4, text as proposed).
- F4 and section 0: "first qualifying shop entry" for both the rule and the calculation; F2.1 no Retcon and
  `bankrupt_at = 0` (Sol r2 clarifications).
- Opus r2 K1 (the open spread in Track S rule 4) is closed by the fixed 0.041 check, which makes the binding floor
  E >= +0.363 points at 1,000 deals.
- Opus r2 should-fix: Voucher Tag established by zero skips (Red Deck); F4 purchase sentence and section 0 say the
  arm buys at visit entry; item 6 smoke adds a scripted Director's Cut purchase and Boss-on-deck-only rerolls; F4
  loss rate defined.
