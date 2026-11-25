# Round 33 choice-of-lever council: brief round 2 (both seats)

Written 26 Nov 2026 by the Round 33 thread. Same rules as round 1 (`round33/lever_brief.md`; read it again for the
constraints, the reading list and your limits). Each seat now reads the other seat's round 1 note and votes on the
synthesis below. Advisor round before this brief: the built-in advisor tool (Fable).

Round 1 notes:
- Sol: `notes/decisions/rust_port/advisor/round33_lever_sol_r1.md`. Lever: teach the learned shop R's current-shelf
  joker upgrades; first a no-training shadow replay of 900 spent Stage C P games (slot-1 copy per lineage, 300 deals
  each, 200 fit + 100 probe) at Ante 4-6 exits. Kill: fewer than 180 of 900 copy-deals with a legal passing sale-and-buy
  pair, or any lineage under 30 fit or 15 probe positives.
- Opus: `notes/decisions/rust_port/advisor/round33_lever_opus_r1.md`. Lever: RRL, a +1M-step PPO continuation of the
  shop13c copies with RR78 acting at the network's exits inside training; first the acting arm RR78AO1C on the 15 P
  copies x 939000-939999, then a 3-lane RRL pilot. Kills K0 (prefix identity, RR78 acts in under 25% of a copy's games,
  the layer adds more than 4 s per training game), K1 (pilot mean RRL minus P at or below 0.00), K2 (no behaviour
  change).

## What the coordinator checked (against the files)

- shop21 Stage A (`rust_port/shop21/results/stageA/stageA_readout_v2.txt`): RAO minus AO +0.313 blinds (CI +0.181 to
  +0.445, descriptive), R's first swaps in 130 of 450 games, 152 executed swaps. Confirmed.
- shop25 Stage A (`rust_port/round25/stageA/readoutA.txt`): games rerolled 117 + 117 + 104 = 338 of 450; mean Ante 6
  shop-entry cash 88.2 / 87.1 / 79.8 (RAO) against 48.1 / 47.7 / 46.0 (RRAO); RR stops are mostly the $25 floor
  (2,059 of 2,976). Confirmed.
- Opus's build premise at `2c897faea`: `scripts/joker_order_layer.py` reads the native snapshot (`_vec.snapshot(i)`,
  checked equal to the evaluation route's `Game.to_dict()` by Stage C test T7) and plays moves through
  `NativeVecEnv.step_one_scripted`; `replacement_rule.evaluate`/`preflight` score each trade on a throwaway
  `rs.game_from_dict(d)`. Confirmed as stated; not tested for RR's move set.
- Exposure: Sol 84.9% of P games (5+ jokers, $25, no agent trade, Antes 4-6) and Opus 84.4% ($30 cut) are independent
  recomputes that agree. Neither is a pass rate: C2-O saved no shelves.

## Corrections carried from round 1 (both seats)

1. **934000-938999 is reserved, not played**: it was held for Stage C's conditional C2 parent scan, which never ran
   (C1 closed that route). The round 1 brief wrongly called it spent. Keep it off-limits until a ledger check.
2. **922000-926999 was spent by Stage B** (Stage C replayed parts of it by design).
3. **Round 32's records**: RR78 makes one passing trade and ends that visit's search (or stops on a guard, cap or
   floor), so a different passing trade can remain after it; passing trades are not zero "by construction" as the
   round 1 brief said. Sol's wording stands: every Round 32 snapshot is shaped by LHF and earlier RR78 firings, so the
   records cannot say what the learned shop missed without those rules. They are still not the input.

## The disagreement, stated

Both seats want a learned-shop lever built on R/RR. They differ on how it reaches the headline:
- **Opus's point against the teacher:** in LHF2RR78AOa4, RR78 already makes R/RR's trades at every Ante 4-8 exit, so a
  network taught those trades adds about nothing to the headline stack. Sol's own note agrees ("learning trades the
  baseline already takes creates no automatic gain") and routes the teacher through a learned-only AO1C test first.
- **The point against RRL (coordinator, from both notes):** no measurement sizes it. The nearest analogue (AO1 inside
  training, Stage C O) was null, plain continuations have been flat, and Opus's own forecast is 0 to +0.2 blinds
  against a 0.21 detection limit, one-in-four for +0.21. Its first step costs about 12 Mac hours, and K1 at a true
  effect of zero passes half the time, so a pilot pass carries little information.
- **Against both:** neither central forecast clears its own detection limit (Sol's favourable case +0.173 against 0.166
  at 24 copies per arm; Opus 0 to +0.2 against 0.21 at 15). Sol's 180-of-900 kill is label support only; it passes at
  exposures where Sol's best case only touches the limit. That is Round 32's mistake in a new form: a gate that cannot
  stop a lever whose effect cannot be detected.

## The synthesis to vote on (S1-S4)

**S1. Round 33's committed unit is a no-training Step 1 on spent deals 939000-939999, Stage C's P copies, one route
build, two runs:**
- **(a) Shadow run (Sol):** AO1C replay that never acts, identical to the C2-O record throughout (full comparison
  against the archive's events, visits, AO log, blinds, hands, game end; timing fields dropped). At every Antes 4-8 shop
  exit, before AO1, R's current-shelf check in shadow on the policy's real mask; record the first legal passing
  sale-and-buy per copy-deal, per ante, and every exit's result. Allocation: Sol's (slot-1 copy per lineage, 300 deals
  each, hash-ordered 200 fit + 100 probe), plus the count over Antes 7-8 as a readout.
- **(b) Acting run (Opus):** arm RR78AO1C (AO1C plus `rr78=True`, R/RR unchanged, before AO1) on all 15 P copies x
  1,000 deals; prefix-identical to C2-O up to RR78's first action. Readouts: RR78 act rate, trades and rerolls per copy,
  RR78AO1C minus AO1C per copy (the learned-only ceiling an R/RR teacher could reach if it learned RR78 perfectly), the
  copy sd in this stack, RR's seconds per game.
- Identity on/off on a few games per lineage on the run host before (a) and (b); a stable host id pinned (process rule
  5). Cost caps to be set by the seats (Sol: 0.5 active Mac h for (a); Opus: about 2.5 Mac h for (b)).
- Why two runs: an acting run matches the record only up to RR78's first action (usually a reroll), so it cannot give
  the shadow label count; the shadow run cannot give the ceiling or the copy sd.

**S2. Routing rule, written now, read after Step 1 (no lever spend before it):**
- **The teacher stops** if (a) gives fewer than 180 of 900 positive copy-deals or any lineage under 30 fit / 15 probe
  (Sol's kill), **or** the pooled (b) ceiling RR78AO1C minus AO1C over the 15 copies is below +0.30 blinds (Opus's
  rank-2 kill: even a 70% capture of the ceiling would sit below the 0.21 detection limit). Each seat: accept, or give
  your number with its reason.
- **RRL stops** on K0 from (b) (prefix identity fails, or RR78 acts in under 25% of any copy's games). **Opus must say
  what else in Step 1 could stop RRL** (for example a ceiling below some number: if RR78 barely changes how AO1C games
  go, there is little for training to adapt to), or say plainly that nothing in Step 1 can and defend the pilot as the
  first real gate.
- **If both survive, the order.** Each seat names which goes first and why (RRL has the headline route; the teacher is
  cheaper to screen and answers the owner's learned-only question).
- **If neither survives,** Round 33 closes with Step 1's facts and the next lever goes to a new council.

**S3. Each seat states, for its own lever, at its own central forecast (not the favourable case):** the copies,
deals and Mac hours needed to detect it at 80% power; and the Step 1 number below which that cost is unaffordable
(a cap of about 30 Mac hours for the lever's verdict stage is the coordinator's suggestion; argue for another). If the
central forecast cannot be detected at any affordable size, say so; that lever is then a facts step only.

**S4. Corrections 1-3 above are adopted.** The pre-registration rechecks the deal ledger (939000-939999 facts only;
927000-929999 unspent and unreserved per the Stage C freeze receipt; 944000-949999 held for AO2 vs AO; 981000-982499
reserved for Round 29; 983000-985999 and 953000-955999 released but guarded in code).

## If round 3 still splits

Fixed now, before any vote: **the more conservative text is S1 + S4 alone** (Step 1, no training committed), with the
routing (S2) and the lever choice going to a new council on Step 1's numbers.

## What each seat writes

1. Answer the other seat's strongest point by name (Sol: Opus's "the teacher adds nothing to the headline"; Opus: "no
   measurement sizes RRL; the pilot passes half the time at zero").
2. S1-S4, one paragraph each: accept, or replacement text.
3. The S3 numbers for your lever.
4. Anything in the other seat's note you checked and found wrong, with the file.

Output, by absolute path:
- Sol: `/home/lostcase/.t3/worktrees/balatro_rl/round33-1f71c1ca1ad317c3/notes/decisions/rust_port/advisor/round33_lever_sol_r2.md`
- Opus: `/home/lostcase/.t3/worktrees/balatro_rl/round33-1f71c1ca1ad317c3/notes/decisions/rust_port/advisor/round33_lever_opus_r2.md`

End with exactly one line `VERDICT: AGREE` (with S1-S4 as written, or with only non-blocking wording notes) or
`VERDICT: DISAGREE` (with your replacement text for each item you block), then one line `ORDER: <teacher first | RRL
first | neither>` with a one-sentence reason.
