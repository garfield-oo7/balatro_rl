VERDICT: DISAGREE

# shop26 Stage C pre-registration DRAFT v2: Opus seat, council round 2 (24 Nov 2026)

Reviewed: `rust_port/shop26/stageC_prereg.md` DRAFT v2 at 9fc4b0361, both round-1 reviews, the two AO1-carry scripts
and outputs under `shop26/stageC/facts/`, plan v4.1 and the Stage B code that wrote the labels. I ran three read-only
diagnostics on Linux (at most 2 cores, `nice -n 19`, no games played) on the saved Stage B outputs under
`~/personal_projects/balatro_rl/jobs/shop26/run/out`. Appendix A gives each one. I wrote nothing except this file. I did not run the `benchmark-checklist` or `unslop`
skills on this file; each number names its source or the check that made it.

Two blocking objections. The first is a bug in the new sale re-rank diagnostic: every "same sale under AO1" number in
section 4.1 comes from a truncated candidate set. The second is the bank-source ruling (question 2): I rule for B. The
rest of v2 resolves my round-1 objections. The new points in 5.1 and 5.4 are one-line edits and are not blocking.

## Blocking objections

### R2-B1. The sale re-rank reads action-table rows as joker indices, so 4.1's same-sale counts are wrong

**Defect.** The label recorder stores `alt_sales` as **action-table row indices** of the legal SellJoker rows
(`scripts/shop26_stage_b.py:228`: `alt = [k for k, f in enumerate(tbl) if ... action_type == SELL_JOKER]`). The
re-rank script uses them as **joker indices** (`stageC/facts/scripts/ao1_sale_rerank.py:66`:
`for i in set(l["alt_sales"]) | {sold} if i < len(jk)`). In the shop table the SellJoker rows come after other rows,
so a row index is not the joker's index. Example: deal 923004, lineage s1. `alt_sales` is `[2, 3, 4, 5, 6]`, and the rows are
`[9, 0]` to `[9, 4]`. K's own candidate list at that exit is jokers `0 1 3 4` (`s26_exits.offer_sales`), and
`k_log.n_trades` is 4. The script considered only jokers 3 and 4 (index 2 fails the class filter), so the two
leftmost jokers were never candidates.

**Evidence** (appendix A, check 1). I joined every sale label to K's own `k_log` row for that game:

| Sale labels whose candidate count equals K's `n_trades` | Blueprint | Brainstorm |
|---|---|---|
| As committed (`alt_sales` read as joker indices) | 65 of 474 | 54 of 372 |
| Fixed (row index mapped through the saved table to its joker) | **474 of 474** | **372 of 372** |

No sale state had two copier offers, so the fixed set is K's whole set. Both sanity checks in 4.1 miss the bug:
- "AO2 reproduces the recorded sale on 82 of 82": an argmax stays the argmax on any subset that contains it. The
  recorded sale is always in the set, because the script adds `sold` before filtering.
- "Every recorded sale passes the filter (846 of 846)": this checks the sold joker only, never the other candidates.

So every count in 4.1 that uses the same-sale condition is too high. With the mapping fixed (appendix A, check 2),
the AO2 re-rank reproduces the recorded sale on 166 of 166 sampled sale labels on the full candidate set, so the
fixed run is trustworthy. The corrected counts:

| Blueprint, AO1-consistent (live and same sale) | s1 | s2 | s3 | Floor | v2 says |
|---|---|---|---|---|---|
| Fitting trades | 101 of 130 | 113 of 137 | 114 of 138 | 40 | 103 / 117 / 119 |
| Full-board sale-and-buy pairs | 77 of 99 | 90 of 105 | 98 of 118 | 20 | 79 / 94 / 103 |
| Full-board probe paths | 30 of 36 | 33 of 41 | 33 of 39 | 10 | 31 / 36 / 35 |

- Same sale under AO1: Blueprint fitting 306 of 344, not 322. Blueprint probe 116 of 130, not 122.
- Brainstorm fitting: 258 of 280, not 272.
- Every lineage still clears the floors. The bug changes the numbers to freeze, not whether A is feasible.

**Change that resolves it.**
- Fix the script: `alt_j = [table[k][1] for k in alt_sales if table[k][0] == SELL_JOKER]`.
- Make two hard checks part of the committed script:
  1. On every sale label, the candidate count equals `k_log.n_trades` for that game.
  2. On the full candidate set, the AO2 re-rank reproduces the recorded sale on every sale label, or on a stated
     sample of at least 80, with 100% agreement.
- Under A, re-derive every count in 4.1 from the fixed script and freeze those counts.
- Under B (my ruling, R2-B2), delete the same-sale numbers from 4.1, or label them "AO2 bank, historical".

### R2-B2. The bank source: rule for B, the AO1 re-scan, and write B so that it can run

**Defect.** The draft proposes A. A filters the AO2 bank on two conditions: the copier is live under AO1, and K
ranked in AO1 order picks the same sale. Neither condition tests whether the trade **pays** under AO1. Plan 3.5 made
the Stage B gate a spending gate in the reorder used for everything after it ("One reorder is used for everything
after this point", `shop26_plan.md:153`). The owner changed that reorder to AO1 after the gate passed, so the gate
no longer covers the world OT trains in. The new facts show how much changed:
- **Idle copiers.** 50 of 405 fitting Blueprint trades leave the Blueprint idle under AO1. Under AO2 it is 5
  (`out/ao1_carry.txt`).
- **Different targets** (appendix A, check 3). On 353 fitting Blueprint trades the copier is live under both rules.
  On 88 of them AO1 gives it a different target from the one it had at the AO2 exit (`k_log.exit_target_key`,
  written after the reorder at `rust_scripted_shop.py:2208-2216`). On the probe paths it is 47 of 144. Typical
  moves are from Blue Joker, Banner, Ice Cream or Misprint to a plain Mult joker such as Half Joker, Abstract Joker
  or Gros Michel.
  - At Antes 3-8, AO2 departs from AO v1's order by its protect-live rule (keep the live order) or when its
    estimator beats AO v1's order by its margin (`joker_order_rule.py:599-640`). So there, AO1's target is one that
    AO2 chose to move away from. I did not split these by AO2's status. That is 68 of 298 fitting trades and 33 of
    109 probe trades at Antes 3-8.
  - At Antes 1-2, AO2 kept non-copier boards in the live order, so a changed target there carries no such meaning.
    Its value is unmeasured. That is 20 of 55 fitting and 14 of 35 probe trades.
- **Different sales.** With the bug fixed, AO1-ranked K picks a different sale on 38 of 344 Blueprint fitting sale
  trades (R2-B1).

Taken together, the trades on which AO1 repeats the AO2 trade exactly (same sale, live, same target) are 265 of
405 fitting Blueprint trades (65%; 77 / 95 / 93 by lineage). They are 265 of the 328 trades A would fit (81%). For
the other 63, A has no value evidence at all.

A stricter A, which adds a same-target filter, would still clear the floors: fitting 77 / 95 / 93, full-board pairs
58 / 79 / 82, full-board probe paths 20 / 23 / 28 (appendix A). It does not change my ruling. Even on same-target
trades, V was measured in AO2 games, and those games took different paths from Ante 1 (orders at Antes 1-2, cash,
later shops). Also, V is a stratum average, and a subset chosen after the fact has no measured V of its own. The
ruling rests on plan 3.5 tying the spending gate to the training reorder, and on V being unmeasured in AO1 games,
not on the 65%. If Sol rules A in round 2, that stricter A (live, same sale, same target, counts from the fixed
script) is the form I could accept in round 3.

B is cheap next to what it guards. It costs about 2-2.5 Mac h plus a readout (`stageC_prereg.md:161-166`). OT's own
C1 slice costs about the same (three of nine lanes, and three of nine copies' evaluation, section 7). C2 on OT costs
much more. P and O need not wait. B is also the more conservative of the two options. Under the Autonomy rule, the
conservative option is the one taken if the seats still disagree after round 3.

What B can change, stated plainly: under plan 3.5 only a point estimate of V at or below zero stops OT. An interval
that spans zero takes the "value not confirmed" route, and C1 still runs. A coverage shortfall after the one extension
holds OT. B also gives an AO1-native bank: AO1 states at Antes 1-2, and AO1's sales and targets.

**Change that resolves it.** Replace "Proposal A (this draft)" with B as the bank source, and add these rules to B's
paragraph in 4.1:
> "B (council r2). The three parents re-scan 922000-926999 under AO1 (Antes 1-8), with the shadow recorder. The
> Blueprint-only stratum is selected as in plan 3.4. The one extension, 927000-929999, is decided by plan 3.4's counts
> alone, with one family: the extension is added if the AO1 scan has fewer than 150 Blueprint-only eligible games in
> total, or any lineage has fewer than 40 in its fitting range. Kk+AO1 and Kf+AO1 play the selected deals with K ranking in AO1 order. Plan 3.5's coverage and V rules decide
> OT's route mechanically: coverage missing after the extension gives HOLD for OT; V for Blueprint at or below zero
> gives STOP for OT; otherwise OT runs, reported as 'value confirmed' or 'value not confirmed'. **AO1-live filter,
> frozen before the re-scan:** a trade's labels enter the bank only when the bought copier, on the post-trade board
> ordered by AO1, resolves to a `COMPAT` target (the rule of `ao1_carry.py`). Coverage (plan 3.6 floors: 40 fitting
> Blueprint trades, 20 full-board pairs, 10 full-board probe paths per lineage) counts filtered trades only. The bank
> and probe manifest are hashed, with the original fit/probe split. The Stage B bank and its outcome stay historical,
> and V (+0.83) is called an AO2 number."

Add two scheduling rules to section 6:
- "OT's three lanes start after B's route is recorded. P and O start without waiting. Lanes are matched by lineage,
  seeds and machine (the Mac), not by wall time. Training is deterministic given seeds, so a later OT wave changes
  nothing."
- "No C1 readout of any arm opens before B's route is recorded in the campaign log."

In section 8, move 927000-929999 from "not used by Stage C" to "reserved for B's one extension", and reserve it
in the freeze row with the other blocks.

Remove A from section 11 and section 13's open item. Under B, R2-B1's fix still matters: if anyone cites the
same-sale numbers, they must come from the fixed script.

## Non-blocking points

1. **Brainstorm's count.** Section 4.1 says "272 of 280 sale trades and every direct trade live (305 of 307 live)".
   That mixes two measures: 305 of 307 is the live count. With the fix, the trades meeting both A conditions are 285
   of 307 (258 sale trades and 27 direct). The point is moot under B.
2. **C2-O and the conditional C2 share P's new copies** (`stageC_prereg.md:270-271`). If the conditional C2 needs
   n > 5 copies per lineage, say which P copies C2-O uses. I suggest the first five lanes per lineage by seed-table
   order, fixed at the freeze.
3. **Holm.** The C2-O sensitivities (+0.24 and +0.13) and the conditional C2's n-sizing are computed at two-sided 5%.
   Under Holm the first test runs at 2.5%. Either size both at 2.5%, or state that power is lower when both tests run.
4. **Decision table precedence** (5.1). Say that the rows are read in this order: HARM, then HOLD for insufficient
   evidence, then the rest from top to bottom. As written, "(no collapse) fails" and "(games) passes" can both match
   one arm.
5. **C2-O spend.** O is expected to change buying little (section 1). C2-O detects about +0.24 at the conservative copy
   sd, and costs about 12 Mac h. The owner asked for O's blinds verdict, so it stays. Print the forecast beside the
   cost in the freeze so that the owner sees the likely answer, "unresolved", before the spend.
6. **Section 1's forecast** should add the target-change fact (R2-B2), with its ante-band split.
7. **Section 7** says about 18,000 games for B; 4.1 says about 15,000 scan games plus about 3 x 1,000 K-arm games.
   These agree. Add the extension's 9,000 scan games as a possible extra.

## Answers

### 1. Are my round-1 blocking objections resolved?

- **B1 (AO1-carry): resolved in design, not in numbers.** v2 adopts the AO1-live filter and adds a same-sale
  condition. The live half is correct: `ao1_carry.py` gives the same counts as my round-1 run, and check 3's
  join to `k_log` gives the same live counts again (it uses the same AO1 logic, so it is not independent).
  The same-sale half rests on the buggy script (R2-B1). Under B the live filter must be written into B's text before the re-scan (R2-B2); v2's B paragraph does not carry it.
- **B2 (share bought zero by construction): resolved.** An opportunity is now the first shop decision at which an
  eligible offer is visible (5.3), and its fate is followed by sort id. In round 1, I proposed a buy-rate condition
  for (games). Sol's point stands: each policy changes which offers it sees, so the rate stays descriptive. I accept
  that. The fixed two-block sample replaces my count trigger (question 3).
- **B3 (two definitions of kept): resolved.** The gate counts all voluntary sales within one blind, by the
  blinds-completed clock. The live-sale share is descriptive, from a snapshot taken at each SellJoker of a held
  copier (5.1).

My round-1 non-blocking points 1-11 are all carried (T7, T8, weak boards under AO1, the AO1 probe-block scan,
agreement by ante band, the manifest search on both machines, the deal re-check, saved-observation probes, the Lab
check).

### 2. The bank source

**B.** The reasons are in R2-B2:
- Plan 3.5 ties the spending gate to the reorder used in training, and the owner has since changed it to AO1.
- The value-relevant shifts are now measured. 12% of fitting Blueprint trades leave the copier idle. A quarter of
  the trades that stay live get a different target. AO1-ranked K picks a different sale on 38 of 344
  Blueprint fitting sale trades, not 22.
- B is cheap next to OT's C1 and C2 cost, and P and O need not wait.

**The new diagnostic.**
- `ao1_carry.py`: method sound; counts reproduce exactly.
- `ao1_sale_rerank.py`:
  - The K logic is sound. It calls K's own `choose`, patches `family_order` to AO v1's target at every ante, and
    uses K's own sale filter. The estimator is deterministic.
  - The candidate set is wrong (R2-B1). The corrected counts are in appendix A, check 2.
  - Both of its sanity checks would pass even with the bug.
  - One known limit is harmless here: it ranks only the recorded copier offer's trades. No sale state held a second
    copier offer.

### 3. The merged choices

- **Both C1 blocks always (Sol), not a count-triggered extra block (my round 1): agree.**
  - The parents' rate gives about 12 Blueprint acquisitions in 6,000 copy-games, so my trigger would almost surely
    have fired anyway.
  - A fixed sample removes any dependence on outcomes.
  - The cost is the second 9,000 games, about 1.1-1.9 Mac h.
- **C2-O as O's blinds verdict, run whenever O shows no collapse: agree.**
  - The owner made O required and ordered "mechanism first, then blinds" without making the first a gate on the
    second.
  - The reorder can change training beyond Blueprint, so an ordinary-deal test fits O.
  - My checks:
    - 30 lanes minus 6 cells gives 24 residual df.
    - SE = s x sqrt(2/15), with s the copy-mean sd at 2,000 deals: sqrt(0.237^2 - 0.0119 + 0.0119 / 2) = 0.224 at the
      upper end.
    - So the 80%-power detectable difference is (2.064 + 0.857) x 0.082 = 0.24. At the point value it is 0.13. The
      draft's numbers are right.
  - Add non-blocking points 2, 3 and 5.
- **Conditional C2 precision screen, Sol's formula, tau 0.25 binding, n from 5 to 10: agree.**
  - I checked the formula. The cell mean of n copies has variance v_K / n. The lineage difference then has variance
    2 v_K / n. The equal-lineage mean gives SE^2 = 2 sum v_K / (9n), with 6n - 6 df. This matches line 284.
  - v_K = tau^2 + s_delta,K^2 / (2 m_K) is right, because both arms play the same list, so the deal main effect
    cancels and s_delta carries the copy-by-deal part.
  - Two worked cases at m_K = 190:
    - s_delta = 3.46 (the within-deal sd 2.45 times sqrt 2): n = 6 passes (0.296).
    - s_delta = 4.87 (the ordinary paired sd): n = 8 is needed (0.293).
  - The 30-paired-deal minimum is reachable: the probe-block lists held 54-58 deals per lineage under AO2
    (data_facts 5).
  - Under B, the list sizes come from the AO1 scan, as the draft already says.

### 4. New defects in v2

- R2-B1 (the re-rank bug) is new in v2 and blocking.
- B's paragraph lacks the AO1-live filter and the extension rule, and nothing records B's route before C1 readouts
  open (R2-B2's change).
- The remaining new points are non-blocking: 1-4 and 7 above.
- I found no other new defect. The native contract (section 3), the admission route (section 6), seeds, deals,
  machines and storage read correctly. The 22 Nov owner text is carried verbatim. No reward term enters any arm. AO2
  enters no training or evaluation in Stage C, and every arm keeps a reorder.

## Appendix A: diagnostics (read-only, Linux, at most 2 cores, `nice -n 19`)

The scripts sit in this session's scratchpad, which is not durable. Check 2 is the committed `ao1_sale_rerank.py` plus
the one-line fix below. Checks 1 and 3 join each Kk side file's labels to the same game's `k_log` row, as described.
The planning thread should commit its own versions with the hard checks of R2-B1.

**Check 1: candidate sets against K's own log.** For every Kk sale label (`pair_valid`), join to the game's `k_log`
row (`KkAO2_*/ckpt/*.jsonl`, outcome `trade`). Compare the candidate count (K's sale filter applied to the candidate
indices) with `k_log.n_trades`, once with `alt_sales` read raw and once mapped through the label's saved table
(`table[k][1]` where `table[k][0] == 9`). Result: raw 65 / 474 and 54 / 372; mapped 474 / 474 and 372 / 372; sale
states with more than one copier offer 0.

**Check 2: the re-rank with the fixed candidate set.** `ao1_sale_rerank.py` with one change:
`alt_j = [int(l["table"][k][1]) for k in l["alt_sales"] if int(l["table"][k][0]) == 9]`, used in place of
`l["alt_sales"]`; AO2 sanity on every 5th file; run in two shards by file index.
- AO2 sanity on the full set: Blueprint 91 of 91, Brainstorm 75 of 75.
- Same sale under AO1:
  - Blueprint fitting 306 of 344, probe 116 of 130.
  - Brainstorm fitting 258 of 280, probe 81 of 92.
- Joined with the AO1-live flag (as in `ao1_carry.py`):
  - AO1-consistent fitting Blueprint trades 101 / 113 / 114.
  - Full-board pairs 77 / 90 / 98.
  - Full-board probe paths 30 / 33 / 33.
- Live, same sale and the same target as AO2:
  - Fitting 77 / 95 / 93, for 265 of 405 in all.
  - Full-board pairs 58 / 79 / 82.
  - Full-board probe paths 20 / 23 / 28.
- The `alt_raw_differs` counter shows the raw and mapped sets differ on every sale label.

**Check 3: AO1 target against AO2's recorded exit target.** For each Kk buy label, the AO1 target key is computed as
in `ao1_carry.py`. The AO2 target key is `k_log.exit_target_key`, the bought copier's target on the board as the blind
starts, after AO2 fired (`rust_scripted_shop.py:2208-2216`). Blueprint fitting: AO1 live 355, AO2 live 400, both live
353; same key 265, different key 88. Blueprint probe: 144 / 161 / 144; same 97, different 47. Brainstorm fitting:
305 / 307; same 212, different 93. Brainstorm probe: 103 / 103; same 55, different 48. By ante band, Blueprint
trades live under both rules, with a different target: fitting Antes 1-2 20 of 55, Antes 3-8 68 of 298; probe
Antes 1-2 14 of 35, Antes 3-8 33 of 109.

The key string comparison is safe: the recorded AO2-live count (400 of 405) matches `data_facts.md` section 1.
