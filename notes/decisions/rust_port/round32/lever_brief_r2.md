# Round 32 choice-of-lever council: brief round 2 (both seats)

Written 24 Nov 2026 by the Round 31 close-out thread. Round 1 (`round32/lever_brief.md`): both seats AGREE that Round
32 is a shop-records facts pass on spent deals, but scope it differently, and Opus marked three objections blocking
(O1 the pass must not centre on joker offers before the Ante 7-8 Bosses; O2 the light offer log is not enough; O3 an
on/off identity check on this route first). Read both round 1 notes:
`advisor/round32_lever_sol_r1.md` and `advisor/round32_lever_opus_r1.md` (root
`/home/lostcase/.t3/worktrees/balatro_rl/round31-notes`, branch `round31`).

**Checked by the coordinator.** Sol's sample rule reproduces (1,004 games, 418 deals, 324 / 321 / 359 by copy). Opus's
Round 29 counts reproduce from the world's event streams: Tarot buys 430, Planets bought 3,033 and used 3,262, no
voucher redeemed, Antes 4-7 shop spend per game $63.1 on rerolls and $14.9 on jokers. Sol's finding that RR78's reroll
callback (`rr_step`, `scripts/rust_scripted_shop.py:2045`) records events but never calls the offer logger holds.

## The synthesis (agree or replace, item by item)

1. **The lever.** Round 32 is a facts pass, no verdict: it observes the baseline LHF2RR78AOa4 (AO v1) on spent deals
   and ranks shop and economy levers for the next lever council. Nothing new acts in the games.
2. **Sample (Phase 1).** Every copy on the 500 deals with the smallest SHA-256 of `round32-shop-records-v1:<deal>`,
   plus every other copy-deal that reached the Ante 8 Boss in the Round 29 world (all 236 losses there and all 105
   wins): **1,655 games on 599 deals (544 / 542 / 569 by copy)**. Rates over all games weight the Ante 8 extras so the
   500-deal sample stands alone; Ante 8 cells are reported exactly. Extension to all 1,000 deals only if a class's
   Phase 1 estimate lands within +/-30% of the floor (item 9). This merges Sol's design (hash sample + every Ante 8
   arrival) with Opus's size (half the block).
3. **Antes.** Log every shop and pack decision in Antes 1-8. Read out Antes 2-8, each Boss and Big Blind loss cell
   separately (Ante 5-6 Bosses, Ante 7 Big and Boss, Ante 8 Boss), with clears and wins as the comparison.
4. **Records per shop or pack decision** (the union of both notes; reads only, no valuation and no game call during
   play): the shelf at entry, after every reroll **including RR78's** (`rr_step`), at the network's proposed exit and
   after the last scripted reroll or trade; pack contents at pack decisions; offer identity (key, set, cost, sort_id,
   edition, stickers) and how each offer left (bought, rerolled, exit); cash, spendable cash, sale values, interest
   cap and interest paid at cash-out, reroll price and free rerolls; the ordered board with editions and live
   counters; the deck summary (count by enhancement, edition and seal); hand levels for the 12 hand types;
   consumables held; vouchers owned; the action taken and its decision point (network, R, RR/RR78, AO) with why each
   scripted rule stopped; every pair R scored at an exit (sell, buy, mean_old, mean_new, r, lb); enough menu
   information to tell engine-illegal from wrapper-masked from rule-excluded.
5. **Identity before any record is read.** (a) Archive replay: every Phase 1 game equals its archived Round 29 world
   record on every stream (played pairs against the LHF file, zero-fill pairs against the control file, per
   `data/round29_lhf_980000/README.md`). (b) On/off at the build head: 30 hash-chosen pairs on Linux, log on and log
   off, per-step engine hash trace equal, every stream equal with only declared logging and timing fields removed;
   the 30 must cover a network buy, a network reroll, an RR78 reroll ending without a trade and one followed by a
   trade, pack actions, real AO swaps, an Ante 8 loss and a win, and both archive source types; repeated on the Mac if
   production runs there. (c) Coverage: every shop decision with a shelf has offer rows, every pack decision has
   content rows, bought rows match BuyCard events one to one, every RR78 reroll has its shelf.
6. **Phase 0 (no games, Linux, before the freeze).** The joins existing records allow (cash flow, reroll spend, R
   per-exit headroom, hand types, Planet and Tarot use), the mask check, and the class definitions and floors frozen
   in the pre-registration before Phase 1 data exist.
7. **Analysis priority (O1).** All offer classes are recorded and ranked. The pre-registration names first the
   hand-level and deck-building classes (Planets, Tarots, Celestial, Arcana and Standard packs, vouchers) and the
   reroll economy ($63 of about $81 per game in Antes 4-7), then economy obstacles (cash, slot, menu), then joker
   trades, which are reported against R's existing per-exit headroom (Opus note, item 1) rather than centred.
8. **Phase 2 (capped same-state estimate)** only for classes that pass item 9's exposure gate after Phase 1: the
   Round 24 clear-the-target estimator from the cloned shop state under a fixed public policy, each qualifying action
   applied on the clone against no action, at two horizons (the next boss and the following ante's boss); the second
   horizon is used only after its AUC against recorded outcomes reaches 0.70; the direction reproduced on a held-out
   bank of public draws; at most 600 qualifying states before losing cells and 600 matched states before clears,
   stratified by copy, timed on the first 20; the live game and every RNG unchanged around each estimate
   (`isolation_state` assert); unknown values reported with a most-favourable sensitivity, never as zero.
9. **The floor for a lever to go to a plan.** E >= **0.363 win-rate points** (Round 30's frozen floor,
   `round30/facts/trackS.md` section 4; about 10.9 wins per 3,000), with E = sum over losing cells of (qualifying games
   before the cell / games) x f_save (Phase 2's *mean* rise in clear chance) x conversion (half the archived
   survivors-to-win fraction, 1 at the Ante 8 Boss). The class must recur in all three copies and on at least 10
   distinct deals. Report E undiscounted and at a larger discount, and every triggered winner the change could weaken;
   decline when plausible losses among winners erase the gain or missing coverage could explain the signal.
10. **Costs and caps.** Phase 1 (identity batch plus 1,655 games) at most **6 active Mac hours** (22 Linux hours as
    fallback); Phase 2 at most **6 active Mac hours**; reprice after the identity batch and stop at 1.5 x a forecast;
    at most 1 GB of outputs per machine beyond the job copy. Mac power rule applies.
11. **Stop rules.** Any identity mismatch in 5(a) or 5(b) stops the pass (log off, find the cause, read nothing); a
    coverage failure stops that field's analysis until fixed; a resume under different capture flags or models
    refuses; an `isolation_state` assert stops Phase 2; if no class passes item 9's gate, the pass closes after Phase 1
    with "nothing to act on" and the records published.
12. **After.** The next lever council gets one row per class (exposure by copy and cell, Phase 2 effect, E, winners at
    risk, pilot cost) and picks at most one lever for a spent-deal paired pilot with an early harm stop; a fresh test
    only on the pilot's go gates, on **983000-985999** (guard lifted for exactly that range in that lever's own
    reviewed build). The fixed 300-deal panel stays the headline.

## Your task

For each of items 1-12: **AGREE**, or give replacement text and say whether your objection is blocking. Recompute any
number you rely on. If you agree with every item (replacements only where non-blocking), the council passes.

**Limits.** Read-only: no code edits, no commits, no games, no Mac access; at most 2 cores of small diagnostics;
scratch only under `/tmp/round32_lever_<seat>/`.

**Output.** Sol: `.../notes/decisions/rust_port/advisor/round32_lever_sol_r2.md`; Opus:
`.../notes/decisions/rust_port/advisor/round32_lever_opus_r2.md` (root as above; do not commit). End with one line
`VERDICT: AGREE` (no open blocking objection) or `VERDICT: DISAGREE` (listing the blocking items).
