# shop19 facts: what the late surplus money could buy (deals 932000-932299)

Facts only. Nothing was trained and no rule was designed or run. The last section names the spends these facts support
or do not support, with rough exposure counts.

Every measured number below comes from `notes/decisions/rust_port/shop19/facts/out/money.txt`, except the game
rules labelled as such and the shop17 comparison figures. That file is the output of
`scripts/shop19_money_facts.py summarize` (file sha256 0ed29294..., commit e90e90f), run on the Mac over
the 900 games in `~/jru/shop19_work/money/full2/games/` (raw data kept on the Mac, 4 MB). A second run of the summary
gave the same bytes (sha256 acbbc904...). Section numbers in brackets, such as [1a], point to the sections of
`money.txt`.

## What was played

- **Agents.** shop13c_s1, s2 and s3 (+ov2), the fixed finals, with test-time arm AO (the joker-order rule only), as in
  shop17 and shop18. The model files were copied from `~/jru/shop13_run` and their sha256 matched the pins 164f0d2c,
  e0a25f7e and 68de30e4 before each job (`out/money_status.txt`).
- **Deals.** 932000-932299, 300 per copy: 900 games. No game on these deals had been played before. The script
  refuses any deal outside 932000-932999. No panel deal and no reserved block was played or read.
- **Command.** `bash notes/decisions/rust_port/shop19/facts/money_games.sh full` in the scratch clone
  `~/jru/shop19_work/money/build` at 0d2bb84, 6 workers, 632 s (07:25:41 to 07:36:13 UTC, 15:25 to 15:36 SGT,
  15 Nov 2026). It runs `shop19_money_facts.py play --agents shop13c_s{1,2,3}+ov2 --arm AO --first 932000 --n 300
  --chunk 25 --workers 6`, then `summarize --dir full2 --out out/money.txt`. The summary was rerun at e90e90f to add
  the Planet-match lines in [2a]. Only the summary code changed, so no games were replayed.
- **How the offers were recorded.** The existing records (results.json, blinds.csv, shop events) do not hold what
  the shop offered at each step, the hand levels, the consumables or the agent's legal actions. The script drives
  `rust_shop_panel.run_job` itself (the production path for arm AO) and replaces only the outermost
  `HandEventWrapper` with a subclass. Before each step passes through unchanged, the subclass reads the decision's
  snapshot and the agent's mask. Existing scripts and outputs are untouched.
- **Results.** Mean blinds beaten 14.370 (14.360 / 14.323 / 14.427 per copy), 16 wins (3 / 3 / 10). This sample is
  not a result.

### Checks

- **Probe on vs off.** On deals 932000-932009 (30 games), the plain `rust_shop_panel.py --arms AO` and the probe
  produced the same games: rows, events, hand events, blind, hand and game-end streams, ao_log and identity.
  0 differences (`out/money_smoke_check.txt`). The smoke ran 15 jobs on 3 workers, so each worker process played
  several jobs.
- **Inside the 900 games** (`money.txt`, header lines):
  - The probe's shop visits match the shop controller's visits in 900 / 900 games, with 0 mismatches of ante or
    entry dollars.
  - The probe's target of every buy, open, redeem, pick, sell and use step matches the shop event log: 13,513 /
    13,513.
  - The dollars after every shop buy, redeem, open and reroll equal the dollars before minus the recorded cost:
    13,102 / 13,102.
- **Matches shop17** [0]:
  - Median dollars at visit entry, Antes 4-8: $50 / $71 / $92 / $111 / $142.5 here, $48 / $70 / $91 / $108 / $134 in
    shop17.
  - Rerolls per visit: 0.43-0.71 here, 0.43-0.68 in shop17.
  - Joker buys per visit: 0.34 falling to 0.09 here, 0.36 to 0.10 in shop17.
  - Agent shop joker buys, all antes: sold within 1 blind 4%, within 3 blinds 10%, ever sold 31%, held to the end
    62%. shop17 measured 4% / 11% / 32% / 60%. This confirms that the blinds-held definition here is the same as
    shop17's.
- **A first full run was discarded.** It ran at 2f98a50 and its probe rows were wrong. A worker process that ran a
  second job subclassed the already-patched wrapper, so each row was recorded twice. The summary's own check caught
  it: 3,371 / 13,513 targets agreed. The games themselves were unaffected. The data stays on the Mac
  (`~/jru/shop19_work/money/full/`, `money_nested_INVALID.txt`) and no number here comes from it. The fix is
  in 0d2bb84, and the summary now exits with an error when any check fails.

Definitions:
- A **visit** starts at the first shop step after a blind. Its ante is `round_resets.ante` there, as the shop
  controller counts it.
- **Surplus** is dollars minus the interest cap. The cap was $25 at every one of the 5,993 Ante 4+ visits [0].
- An **offer** is one shop card, pack or voucher (one sort_id) shown at any shop step of the visit. A reroll shows
  new offers.
- **Surplus-affordable** means the offer's cost is at most the surplus at some shop step of the visit.
- **Unbought** means the agent did not buy, open or redeem the offer in that visit.

## 1. What the surplus could buy at Ante 4+ visits

**Money** [0]. Median dollars at entry and median surplus, by ante:

| Ante | Visits | $ at entry | Surplus | Surplus > 0 | Board full at entry |
|---|---|---|---|---|---|
| 4 | 2,396 | 50 | 25 | 91% | 90% |
| 5 | 1,930 | 71 | 46 | 97% | 91% |
| 6 | 1,049 | 92 | 67 | 99% | 95% |
| 7 | 444 | 111 | 86 | 95% | 97% |
| 8 | 174 | 142.5 | 117.5 | 100% | 97% |

Per copy, the median surplus at Ante 4+ entry is $44 / $40 / $36 [1b].

**Unbought surplus-affordable offers** [1a]. Share of Ante 4+ visits with at least one such offer, by kind (5,993
visits, pooled over the three copies):

| Kind | Share of visits | Such offers (per visit) | Price, median | Action legal for the agent [1i] |
|---|---|---|---|---|
| Voucher | 90% | 5,412 (0.90) | $10 | 5,412 / 5,412 |
| Joker | 85% | 10,598 (1.77) | $5 | 1,547 / 10,598 (15%): the board is full |
| Standard pack | 46% | 3,285 | $4 | 3,285 / 3,285 |
| Arcana pack | 46% | 3,219 | $4 | 3,219 / 3,219 |
| Celestial pack | 45% | 3,171 (0.53) | $4 | 3,171 / 3,171 |
| Tarot | 33% | 2,372 (0.40) | | 2,351 / 2,372 (99%) |
| Planet | 26% | 1,783 (0.30) | $3 | 1,756 / 1,783 (98%) |
| Buffoon pack | 14% | 846 | $4 | 846 / 846 |
| Spectral pack | 8% | 488 | $4 | 488 / 488 |

Offers per visit are the offer counts of [1c]-[1f] and [1i] divided by the 5,993 visits.

The shares rise with the ante. At Ante 8, 100% of visits have such a voucher, 97% a joker and 53% a Celestial pack.
Per copy and ante, the three copies are close; the full table is in `money.txt` [1b]. Examples at Ante 4+:
- voucher: s1 92%, s2 91%, s3 88%;
- Celestial pack: 46% / 45% / 44%;
- any Planet: 20% / 31% / 27%.

- **Jokers** [1c]. 92% of Ante 4+ visits start with a full board (median 5 jokers held). Only 15% of the 10,598
  unbought surplus-affordable joker offers had a free slot (or were negative) at a step where the agent could pay
  for them. For the rest, a buy needs a sale first.
- **Planets** [1d]. 7% of the unbought surplus-affordable Planets (120 / 1,783) are for the hand the agent plays
  most. That hand is Two Pair at 2,215 Ante 4+ visits, Pair at 2,055, High Card at 1,509 and Straight at 147. The
  unbought ones are mostly for hands it rarely plays: Three of a Kind 267, Full House 249, Flush 239, Straight
  Flush 227, Four of a Kind 226. A consumable slot was free for 98% of them, and BuyAndUse needs no slot.
- **Vouchers** [1e]. All 16 vouchers on offer appear, each 198-423 times across visits. A voucher stays in the shop
  for the whole ante, so the counts repeat across that ante's visits. Examples: Reroll Surplus, Wasteful (+1
  discard), Seed Money (interest cap $50), Telescope, Grabber (+1 hand), Paint Brush (+1 hand size), Planet
  Merchant, Overstock, Clearance Sale.
- **Rerolls** [1g]. 0.53 rerolls per Ante 4+ visit (median 1, mean spend $2.66). 45% of visits have no reroll even
  though the surplus at entry covers one. The surplus at entry would pay a median of 5 rerolls before reaching the
  cap.

## 2. Purchases that need no joker slot

**What the agent buys** [2a]. Per visit, Ante 4-8:
- Planet: 0.087 / 0.095 / 0.131 / 0.092 / 0.098;
- Tarot: 0.013-0.023;
- Celestial pack: 0.002-0.008;
- any pack (the five families summed): about 0.020 / 0.031 / 0.027 / 0.013 / 0.029 (Buffoon 0.007-0.015);
- voucher: 0.000.

**No game redeemed a voucher**, at any ante, in 900 games [2c]: the voucher is legal at every Ante 4+ visit where
one is affordable [1i]. Per copy, the Ante 4+ Planet buys per visit are 0.156 / 0.044 / 0.093. Copy s3 opened no
pack other than Buffoon (0.011 per visit) and bought no Tarot at Ante 4+ [2a].

"Legal" means the agent's own mask allowed the action. For arm AO the policy acts on that mask unchanged and
greedily: `ShopController.restrict` returns the mask as it is when the arm has no money rule
(`scripts/rust_scripted_shop.py` lines 684-690), AO has no AF step, and the model call is
`model.predict(obs, action_masks=m, deterministic=True)` (line 1219). The probe reads the same
`env.action_masks()` that `_play_seed` passes in. So the agent saw a legal voucher redeem and chose not to take it.

**The agent buys the right Planet when it is offered** [2a]. Of the 302 Planet offers at Ante 4+ visits for the
most-played hand, it bought 172 (57%). Of the 2,193 offers for other hands, it bought 415 (19%). The constraint is
supply: the most-played hand's Planet appears at only about 5% of late visits (302 offers in 5,993 visits).

**Hand levels stay low** [2b]. Level of the most-played hand at visit entry:
- Level 1 at 80% / 74% / 73% / 75% / 80% of visits at Antes 4-8; median level 1 at every ante.
- Level 3 or more at 10% of Ante 6-8 visits; the maximum is 6.
- Per copy at Ante 6+: mean level 1.62 / 1.22 / 1.33; level 1 at 64% / 83% / 77% of visits.

Over a whole game, the agent used a median of 1 Planet (mean 1.24), and 40% of games (358 / 900) used none [2c].
The most-played hand ends the game at a median level of 1 (mean 1.43; 1.53 for games ending at Ante 6+).

**Bought consumables are used, not hoarded** [2d, 2e]:
- All 944 bought Planets were used, a median of 0 blinds after the buy. The agent always used BuyCard, never
  BuyAndUse.
- Tarots: 86 used and 28 held to the end of the game. The most-held key is Judgement.
- Consumable slots were full at 1% of Ante 4+ visits. The agent held a median of 0 consumables at the end of a game.
- Spectral cards used: 0 [2c].

## 3. Does a late joker buy stay on the board?

[3] "Within k" means sold by the agent after at most k blind entries since the buy. "Cond. within 3" counts only
buys followed by at least 3 blind entries: late buys have few blinds left, so "held to end" is censored.

| Joker acquisitions | n | Sold within 1 | Within 3 (cond.) | Ever sold | Gone without sale | Held to end |
|---|---|---|---|---|---|---|
| Agent shop buys, Ante 4+ | 1,726 | 7% | 11% (13% of 1,316) | 15% | 6% | 79% |
| per copy s1 / s2 / s3 | 575 / 602 / 549 | 7% / 9% / 6% | 10% / 13% / 10% | 13% / 17% / 14% | | 81% / 75% / 80% |
| Agent shop buys, all antes | 5,904 | 4% | 10% (11%) | 31% | 7% | 62% |
| Agent Buffoon-pack picks, Ante 4+ | 51 | 20% | 27% (29% of 34) | 33% | 2% | 65% |
| shop17 OSAO rule buys, all antes (shop17 diagnosis.md follow-up 3) | 939 | 30% | 52% | 67% | | 33% |

The agent keeps what it buys late: 79% of its Ante 4+ joker buys stay to the end, and 7% are sold within a blind.
shop17's rule-bought jokers were sold within a blind 30% of the time. A median of 5 blinds follows an Ante 4+ buy.

## 4. Which spends the facts support, what they do not show, and exposure

### Exposure

The table counts Ante 4+ visits, and the games among 900, where the spend was surplus-affordable and not taken by the agent
in that visit [4]. The counts do not test legality, but [1i] shows that vouchers, packs and Planets were legal almost
always; jokers were legal only with a free slot, which the joker row requires. 805 of 900 games reach an
Ante 4+ visit.

| Candidate spend | At the visit's first shop step | At its last shop step (after the agent's actions) | At any step |
|---|---|---|---|
| Planet of the most-played hand | 82 visits, 76 games | 79 visits, 73 games | 118 visits, 102 games |
| Any Planet | 1,106, 577 | 1,020, 566 | 1,554, 663 |
| Celestial pack | 2,689, 732 | 2,604, 719 | 2,691, 732 |
| Voucher (see the note below the table) | 5,397, 755 | 5,160, 738 | 5,412, 756 |
| Joker into a free slot (or negative) | 317, 233 | 90, 67 | 1,106, 563 |
| Tarot or Spectral | 1,461, 636 | 1,323, 620 | 1,989, 703 |

A voucher stays in the shop for the whole ante, so one voucher is counted at each of that ante's visits. A rule
redeems it once, so the visit count overstates how often such a rule would fire. The distinct (copy, deal, ante)
count was not computed; the game count stands.

The first such visit falls at Ante 4 in most games: for vouchers 717 of 755 games, for Celestial packs 614 of 732.
The per-copy counts are close; they are in `money.txt` [4].

### What the facts support as candidates for a fixed-checkpoint test-time rule

1. **Vouchers.** This is the cleanest gap. Vouchers are legal and affordable from the surplus at 90% of Ante 4+
   visits, and the agent never redeems one. A rule such as "redeem the shop's voucher when money is at least
   $25 + $10" would change about 755 of 900 games, starting at Ante 4. It needs no joker slot and no sale. By the
   Balatro rules (game knowledge, not measured here; whether jackdaw 0.2.3 implements each voucher was not
   checked), several vouchers bear directly on scoring:
   - Grabber: +1 hand per round.
   - Wasteful: +1 discard.
   - Paint Brush: +1 hand size.
   - Telescope: Celestial packs always contain the Planet of the most-played hand.
   - Planet Merchant: more Planets in the shop.

   Others would change little or nothing for this agent. Reroll Surplus and Clearance Sale make rerolls and shop
   prices cheaper. Seed Money raises the interest cap to $50, which would also move the surplus line. Magic Trick
   puts playing cards in the shop. Hieroglyph sets the ante back by 1 but costs a hand every round, so it may hurt.
2. **Celestial packs.** The agent opens almost none late (0.002-0.008 per visit), while one is surplus-affordable
   at 45% of Ante 4+ visits. Exposure is about 730 games. The records do not show what an unopened pack contained,
   so how often it would hold the most-played hand's Planet is unknown.
3. **Planet of the most-played hand.** The direction is sound, but the exposure is small. The agent already buys
   57% of these offers, and the offer is rare (about 5% of late visits). Buying the rest would change about 75 of
   900 games. On its own, this rule cannot lift the most-played hand above level 1 in most games.

The facts do not support:
- **Buying more jokers late.** 92% of boards are full. A free slot exists for 15% of the affordable jokers, and at
  the visit's last step only 90 visits in 67 games have one. shop17's rule-bought jokers added no next-blind score
  and were sold quickly.
- **Planets for hands the agent rarely plays.** These are most of the unbought Planets.

### What the facts do not show

- **No effect on score.** No spend was played, so nothing here says that a voucher, a pack or a Planet would beat
  more blinds. By the game rules (not from `money.txt`), a level-2 Pair adds +15 chips and +1 Mult, which is small against the shortfall factor of 1.32 per
  hand that shop17 measured.
- **The agent's reaction.** A rule changes the money, the hand size, the hands per round and the consumables the
  agent sees. The fixed policy may then play differently, for example by spending less or selling differently.
  The facts cannot predict this.
- **Which voucher matters.** The counts per key say which vouchers are offered, not which would help. Some would
  plausibly hurt or do nothing.
- **Pack contents.** The contents of unopened Celestial, Arcana and Standard packs are not recorded.
- **Interest.** Every spend above is from money above the $25 cap, so it does not lower interest. The money spent
  is still lost to later shops.
- **Not a result.** These 300 deals are an exploratory sample.
