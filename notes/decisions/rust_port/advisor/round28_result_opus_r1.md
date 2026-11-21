VERDICT: AGREE

Blocking items: none.

The result supports the pre-registered route **pilot stop**. The go rule is not met, B1 is not adopted, the baseline
stays LH2RR78AOa4, and Round 29 is LHF. Condition 2 alone settles it: net flips are +1 against a threshold of 10. I
rebuilt every headline number from the raw checkpoints without importing `round28_check.py`. Each one matches the
readout. I found no validity problem that changes the route. The disclosures below should go into the write-up.

Reviewer: Opus seat (claude-opus-5-5), read-only. Scripts are in the session scratchpad. Data:
`jobs/round28/out/stage1{a,b}/ckpt/*.jsonl` (24 files per arm), the Mac records under
`archive/round27/from_mac/{B01..B12,stageA}_treatment/`, and the two Round 27 `floor_stops*.tsv`.

## What I verified

**Completeness and pool.**
- Each arm has 388 games, with no duplicate (copy, deal).
- The game set equals `stage1_list.txt`, which is the 353 pool pairs from the two TSVs plus 35 skip pairs (12/12/11 per
  copy).
- In both arms, every pool pair has an exit-23 RR78 firing that ended `floor`. The 35 skip pairs end
  `cash_joker` 24, `illegal` 5, `swap` 4 and `outcome` 2.
- 1a reproduces the TSV's won/final_blinds on all 353 pool pairs, with 96 pool wins.

**Identity of 1a with the Mac record.**
- I compared `row`, `blinds`, `rr_log`, `events` and `game_end` with NaN-safe JSON, dropping only `*seconds` keys. All
  388 pairs are equal.
- A naive compare flags the field `visits.best_*` as different. Those values are NaN in both records, so the difference
  is an artefact of the comparison.
- I did not compare `hands`, `lh_log`, `ao_log` or `rr_track` against the Mac record. For those streams, and for the
  pins and manifest gates, I rely on the checker's identity-1a PASS (`identity_1a.json`: 388/388, no mismatching
  pairs).

**Gates that I re-derived myself.**
- `rr_log` is equal between 1a and 1b in all 388 games (timing keys removed).
- Blind rows 1-23 are equal in all 388 games, and the Ante 8 Boss key is the same in both arms of every pair.
- The 35 skip pairs are identical end to end in `row` (minus `b1_*`), `blinds`, `events` and `rr_track`.
- Accounting holds in every 1b game: steps = agent + rule swaps + RR rerolls + 2 x RR swaps + B1 rerolls + 2 x B1 swaps.
- No win is recorded at fewer than 24 blinds, and there are 0 dead ends.
- Live checks from `b1_log`, all with 0 failures:
  - Every reroll's debit equals its price, and no reroll leaves dollars below 0.
  - Every trade has `a >= 0` and `dollars_after_trade == a`.
  - Sale credit equals the evaluated sell value, and the live buy price equals the evaluated cost.
- Maximum scripted k at the exit is 5, and no game has more than one trade at exit 23 (RR and B1 together).
- `guard` and `failed` are 0 on all 1,381 B1 eval rows.

**Rule fidelity.**
- `B1_GATES` at 550cda510 (`replacement_rule.py:1648`) runs b1_failure, b1_swap, b1_outcome, b1_guard, cash_joker,
  cap5, floor0, illegal. That is the frozen order in plan section 3.
- The no-offer guard (`no_offer_guard`, line 1384) fires only on gate J (hidden) or Stone suppression. Neither occurred.
  So the 123 `no_offer` looks correctly continued to a reroll.

**Flips, rebuilt per pair.** Exactly three pairs changed their win/loss outcome:

| Pair (copy, deal) | Change | Blinds | Ante 8 Boss | Kind | What happened |
|---|---|---|---|---|---|
| s1 964052 | loss | 24 → 23 | The Leaf | exposed | Trade at the first look: sold Scary Face, bought Seeing Double. Boss chips 104,720 → 83,070 |
| s1 964408 | gain | 23 → 24 | The Leaf | exposed | Three B1 rerolls, then sold Swashbuckler, bought Cavendish. Boss chips 97,860 → 142,470 |
| s2 965163 | gain | 23 → 24 | Amber Acorn | reroll-only | Four B1 rerolls, no trade |

- Gains 2, losses 1, net +1. By block: A +1, B 0. By copy: 0 / +1 / 0.
- By kind: exposed (21 pairs) 1 gain and 1 loss; reroll-only (332 pairs) 1 gain; no-step (35 skip pairs) 0.
- No pool pair is no-step: every trigger took at least one B1 step.

**P1 and the sign-flip test.**
- Zero-filled over 1,850 deals (1,250 Stage A + 600 Stage B), per-deal mean over 3 copies.
- P1 = +0.000180, 95% interval [-0.000432, +0.000792]. sd (ddof 1) s1 = 0.0134255. 3 non-zero deals.
- Exact sign-flip: S = 1, m = 3, p = 1.0.
- Harm ending (plan section 8): the upper end +0.00079 is above 0, so there is no harm signal.

**Go rule (plan section 7), checked against the code constants and against my own arithmetic.**
- Thresholds at `round28_check.py:134-135`: 10, 15, 1, 5, 0.01 and 0.0020, 1.10, 7.85, 50, 600, 2000. The plan states
  the same values.
- Sizing: N* = 7.85 x (1.10 x 0.0134255)^2 / 0.0020^2 = 428.0. Rounded up to a multiple of 50 that is 450, so the
  600 minimum applies: N = 600 and N_run = 600.
- Trade projection = trades x N_run / 1,850 = 7, 6, 8 x 600/1850 = 2.27 / 1.95 / 2.59, all below 5.
- Outcome:

| Condition | Value | Result |
|---|---|---|
| 1. All Stage 1 gates | 9 of 9 PASS | PASS |
| 2. Net flips at least 10 | 1 | **FAIL** |
| 3. Trades: 15 pooled, 1 per copy, 5 projected per copy | 21 pooled, 7/6/8 per copy, projected 2.27/1.95/2.59 | **FAIL** (projection only) |
| 4. Scorer failure rate at most 1% | 0 / 5,200 (891 current + 4,309 preflight attempts) | PASS |

go = False, as the readout says.

**B1 counters.** I summed them over the 1b rows; every total equals the readout.

| Counter | Value |
|---|---|
| Firings | 353 |
| Looks (eval rows) | 1,381 |
| B1 rerolls | 1,028 |
| Spend | $7,908 |
| Trades | 21 (5 at the first look, 16 after rerolls) |
| Stops | cap5 162, floor0 170, b1_swap 21 |
| Outcomes | no_pass 1,237, no_offer 123, swap 21 |
| Passing pairs | 29 out of 4,309 preflights |

## Should-fix disclosures for the write-up

1. **cap5 and floor0 are the same limit: cash.**
   - RR78 stops at its $25 floor, so B1 starts with $27 (median; range $6-31) and reroll prices of $6-9. That buys 3-4
     rerolls.
   - In 159 of the 162 `cap5` stops, the cash left was also below the next price. The cap alone ended only 3 loops,
     because RR78 had already used 1-2 of the 5 scripted rerolls.
   - So the stop names split one constraint in two. B1 is a look-budget of 3-4 shelves bought with the agent's last
     ~$25, not an open search. Most forks took 4 looks: 264 of 353.
2. **What B1 cost at the boss.**
   - Mean cash at boss entry fell by $22.6 (median $24).
   - 231 of 353 forks entered the Ante 8 Boss with $0-4, against 0 in the control (control: 323 at $25-34).
   - This spend is the mechanism, not a side effect. With no cash-scaling joker held (the `cash_joker` gate), cash
     reaches the boss fight only through the network's cash input.
3. **B1 changed the boss fight far more often than it changed the outcome.**
   - Boss chips differ in 96 of 353 forks: all 21 exposed pairs (11 up, 10 down) and 75 of the 332 reroll-only pairs
     (31 up, 44 down). The median chip ratio is 0.976.
   - Only 3 of those 96 changed win/loss.
   - The reroll-only changes come with an identical board and boss. Only 1 reroll-only fork held Flash Card. So nearly
     all of the 75 come from the agent playing the boss differently at a different cash level.
4. **The reroll-only gain (s2 965163) is not a shop effect.**
   - Both arms entered Amber Acorn with the same five jokers. The control had $30, B1 had $0.
   - The control then played four High Card hands at mult 11-15, for 947 chips in total. B1 played Pair hands at mult 81
     and scored 104,580.
   - I did not trace the first differing network decision. By elimination (same board, no Flash Card, Bull or
     Vagabond, cash the only public difference) this is the cash input changing hand play, against a control fight
     that was badly played. This flip should be reported as noise from the hand-play policy, not as evidence for B1.
5. **What the 21 trades bought.**
   - Mostly cheap swaps of common jokers. Swashbuckler appears 3 times as a buy and 3 times as a sale. The rest:
     Misprint, Half, Even Steven and others, with one Blueprint, one Brainstorm and one Cavendish.
   - 7 of the 21 trades came at The Vessel, a 300,000 target that these boards almost never reach.
   - Realised boss chips rose in 11 trades and fell in 10. The trade that lost a win (964052) had passed R's score check
     with r = 0.217, so one boss sample can contradict the check.
6. **Condition 3 failed only through the projection.**
   - The pooled (21 of 15) and per-copy (at least 1) parts pass.
   - The projection uses N_run = 600, the minimum. N_run is that low only because s1 is tiny, and s1 is tiny because
     flips were rare. At N_run = 2,000 the projection would be 7.6 / 6.5 / 8.6 and would pass.
   - This does not change the route, because condition 2 fails on its own. It should still be stated so a reader does
     not take "trades FAIL" to mean B1 rarely trades.
   - Likewise, "power at 2000 = 1.000" in `sizing.json` comes from the same tiny s1 and says nothing about B1.
7. **Wording (plan section 8).** Report this as a descriptive result on spent deals: "net flips +1 (2 gained, 1 lost),
   P1 +0.00018 [-0.00043, +0.00079], sign-flip p 1, block A +1, block B 0". Never write "B1 does not work". The
   campaign-log row as written complies.

## Nothing justifies another route

- No harm signal.
- No gate failure, and no live-check or guard anomaly.
- Identity, firing and prefix all hold on the parts I rebuilt.
- The single net flip comes from a reroll-only game whose channel is hand-play variance.

Running Stage 2 would need a reading of the go rule that the frozen plan does not allow.

## What this teaches later rounds (no design)

- At blinds_done 23, the agent holds about $25 after RR78. That buys 3-4 extra shelves, and about 1 shelf in 66 offers
  a trade that R's check passes (21 trades in 1,381 looks).
- The 21 trades swapped common jokers of similar value. Over 353 forks they moved the boss outcome by one game each way.
- The larger, untargeted effect was the agent's boss play changing with its cash level: 96 changed fights against 3
  changed outcomes. That is the network's cash input acting as a nuisance variable, not a lever.
- A last-shop cash lever has very little room on these boards. LHF, which acts on the boss fight itself, targets where
  the outcomes are decided.

## Nits

- `sizing.json` lists Stage 2 deals 977000-977600, a smoke range and Mac hours even though go = False. That is correct
  as a frozen record, but a reader could take it as a schedule. The write-up should say no Stage 2 runs.
- The readout's per-copy line prints copy 3 as "+0.00000 [+0.00000, +0.00000]". That is right for zero non-zero deals,
  but it reads better as "no non-zero deals".
- The stop names "cap5" and "floor0" in the readout will mislead unless disclosure 1 sits next to them.
