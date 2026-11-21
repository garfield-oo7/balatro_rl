# shop26 Stage C planning: data facts from Stage B's raw outputs

Gathered 21 Nov 2026, about 23:30 SGT, for the Stage C plan. Read-only: no games, no training, no panels,
no `Rebuilt` replays. Sources: `~/personal_projects/balatro_rl/jobs/shop26/run/out/{scan_initial, ao2_initial,
KkAO2_tranche, KkAO2_rest, KfAO2_tranche, KfAO2_rest}` (results.json and side files). Stage B ran at frozen code
97fa9d015. `shop26_readout.py`, `shop26_check.py`, `shop26_stage_b.py` and `copier_trade_rule.py` at this worktree's
HEAD (2f0d27cd5) are byte-identical to 97fa9d015 (`diff` in `scripts/bank_recompute.sh`).

## How the numbers were made

| Step | Command (from the repo root) | Output |
|---|---|---|
| Bank hash | `bash notes/decisions/rust_port/shop26/stageC/facts/scripts/bank_recompute.sh` | `out/bank_recompute.json` (54 s, 4.5 GB peak) |
| Caches | `~/.cache/jdvenvs/py-rust023/bin/python .../facts/scripts/extract.py --out-root ~/personal_projects/balatro_rl/jobs/shop26/run/out --cache CACHE` | one compact per-game cache per out (72 s, 3.4 GB peak); CACHE was the session scratchpad, 8 MB, not kept |
| Items 0-6 | `.../facts/scripts/analyze.py --cache CACHE > .../facts/out/analyze.json` | `out/analyze.json` |
| Follow-ups | `.../facts/scripts/extra.py --cache CACHE > .../facts/out/extra.json` | `out/extra.json` |
| Skip check | `.../facts/scripts/skip_check.py ~/personal_projects/balatro_rl/jobs/shop26/run/out/ao2_initial` | `out/skip_check_ao2.txt` |

The baseline is built as the frozen `shop26_readout.family_rows` builds it: the AO2 game on the union and controls, the
AO26 scan game elsewhere. Intervals use the frozen `shop26_readout.cr1` (mean, CR1 SE clustered by deal). "Fit" is
deals 922000-925499, "probe" is 925500-926999. Lineages s1, s2, s3 are shop13c_s1/s2/s3+ov2.

## 0. Reconciliation with the committed records (all match)

| Committed number (`records/gate.txt`, `bank.txt`, o2 readout) | Recomputed |
|---|---|
| Blueprint-only V +0.832 (SE 0.142, +0.553..+1.111), N 572, G 324 | +0.8322 (0.1418, +0.5532..+1.1112), 572, 324 |
| Kf-base +0.131 (-0.141..+0.403); Kk-Kf +0.701 (+0.529..+0.873) | +0.1311 (-0.1405..+0.4028); +0.7010 (+0.5293..+0.8728) |
| Brainstorm-only V +0.634, Kf-base +0.563, Kk-Kf +0.071 (N 410, G 259) | same to 4 decimals |
| Coverage purchases 130/137/138, pairs 99/105/118, probe paths 36/41/39 | 130/137/138, 99/105/118, 36/41/39 tried (all evaluable per gate.txt) |
| 11 Blueprint trades with no target at exit | 11 |
| 363 AO games that held a copier (O2) | 363 |
| Tranche paired sd per Blueprint game: 2.71 (Kk), 2.27 (Kf) | 2.7075, 2.2735 (N 112) |
| Bank: 1,336 labels, sha256 1f6f13cf34cf8d50e20b55473b33aa40272028997a338927db9610cd850f5400 | **equal** (frozen `bank` command, `out/bank_recompute.json`) |

Clock check: in all 12,104 K-arm recorder rows, the row's `blinds_done` equals the number of blind rows whose
`end_step` is at or before the row's `step`, so blind-recorder steps and the runner's steps are one clock. Every K
game traded (982 of 982), and every Kk trade's label group is flagged valid (0 invalid groups).

## 1. Bank composition

The bank holds fitting deals only, so the 1,336 labels have no probe split. The 492 valid labels on probe deals sit in
the Kk side files outside the bank. Each stratum's labels are its own copier's (K bought Blueprint in every
Blueprint-only game and Brainstorm in every Brainstorm-only game; no game was in "both").

| Copier | Decision type | Fit trades | Fit labels (bank): sale + buy | Probe trades | Probe labels (not in bank) |
|---|---|---|---|---|---|
| Blueprint | direct_free | 61 | 0 + 61 | 37 | 0 + 37 |
| Blueprint | sale_free | 22 | 22 + 22 | 14 | 14 + 14 |
| Blueprint | sale_full | 322 | 322 + 322 | 116 | 116 + 116 |
| Brainstorm | direct_free | 27 | 0 + 27 | 11 | 0 + 11 |
| Brainstorm | sale_free | 28 | 28 + 28 | 7 | 7 + 7 |
| Brainstorm | sale_full | 252 | 252 + 252 | 85 | 85 + 85 |
| **Total** | | 712 | **1,336** (749 Blueprint, 587 Brainstorm) | 270 | 492 |

No trade was a direct buy on a full board (`direct_full` is 0). Per lineage, bank labels are: s1 Blueprint 107 sale +
130 buy, Brainstorm 97 + 118; s2 Blueprint 115 + 137, Brainstorm 108 + 114; s3 Blueprint 122 + 138, Brainstorm 75 + 75.
Every sale label saves its legal SellJoker rows, K's own row included: 1 to 7 (median 5, 846 sale labels incl. probe).

**What K sold** (all 982 trades, Kk and Kf identical): for Blueprint 427 class S and 47 class D; for Brainstorm 333
S and 39 D. The most-sold keys for Blueprint were Odd Todd 26, Hanging Chad 25, Ice Cream 21, Scary Face 21, Blue Joker
19, Mad 19 (full list `analyze.json` `1_bank.sold_by_K`).

**Copy target at exit** (`exit_target_key`, after K's trade and AO2's reorder; "compat" = key in `jor.COMPAT`):

| Copier | Fit: compat / none | Probe: compat / none |
|---|---|---|
| Blueprint | 400 / 5 | 161 / 6 |
| Brainstorm | 307 / 0 | 103 / 0 |

No exit target was a non-COMPAT key. The 11 no-target Blueprint trades: 5 on fitting deals are in the bank (1
direct_free, 1 sale_free, 3 sale_full; 9 labels); the 6 on probe deals are all sale_free, outside the bank. Two kinds
(`extra.json` `bp_no_target_trades`, boards read from the next blind's entry board):
- **Blueprint alone after K's sale (4, all probe, not in the bank):** deal 925527 in all three lineages (sold
  Fibonacci) and 926222 s1 (sold Abstract Joker). Nothing was left to copy.
- **A copyable joker held, Blueprint left rightmost at exit (7: the 5 fitting ones and 926367 s1, s2):** AO2 did not
  move it. 922796 and 924154 are `protect_live` full boards; 925027 and 926367 are `baseline_best` two-joker boards
  (Superposition or Mail-In Rebate + Blueprint, both in `jor.COMPAT`); 922632 (Baseball held) and 925090 (7 jokers) have
  no AO2 row, as AO's no-op reasons apply.

So the bank holds no example of buying a copier onto a board with nothing to copy; its 5 no-target cases are
order failures at exit, and they are labelled as buys like the rest.

AO2 at K's exit (Kk, the `ao2_log` row at K's step plus K's steps): Blueprint 204 baseline_best, 256 changed, 78
single_candidate, 26 margin_refused, 2 protect_live, 6 no AO2 row; no row flagged `unsupported`. Brainstorm: 191 / 119 /
35 / 36 / 27 / 2.

## 2. Keeping under Kf and Kk

Definitions follow the frozen STOP branch (`k_copier_removed`, `k_removed_sold`). Delta = blinds done at removal minus
blinds done at K's buy, the same definition as the shop21 `rao_track` reference (50% of rule-bought Blueprints sold
within one blind = agent shop sale with delta at most 1; reproduced 14 of 28 from
`data/shop21_rao_952000/shop_baseline/*LH2RAOa4/rao_track.csv`). A same-shop sale cannot occur after K: K trades at
the agent's NextRound, and NextRound is played at once with no policy call, so the first decision with the copier held
is in the next blind. A sale during that blind would count as delta 0; none occurred.

**Kf, Blueprint-only stratum (572 trades)**

| Fate of K's Blueprint | Games |
|---|---|
| Sold by the agent, delta 1 (the first shop after the buy; 220 shop, 1 pack_opening) | 221 |
| Sold, delta 2 / 3 / 4 / 5 / 6 / 7 / 8 / 9-14 | 51 / 40 / 20 / 23 / 21 / 12 / 10 / 7 |
| Removed by the engine (not a sale), or on the final transition | 0 |
| Held to game end: lost in the first blind after the buy (blinds after buy 0) | 40 |
| Held to game end: lost later (blinds after 1 / 2 / 3 / 4 / 5 / 6+) | 11 / 12 / 19 / 19 / 14 / 46 |
| Held to game end: won | 6 |

So 405 of 572 (71%) were sold, all voluntarily; **221 of 572 (39%) within one blind**, 221 of the 532 that reached the
next shop (42%). Every sale was in a shop phase.

| Lineage | Trades | Sold | Sold within one blind |
|---|---|---|---|
| s1 | 185 | 115 (62%) | 33 (18%) |
| s2 | 195 | 179 (92%) | **155 (79%)** |
| s3 | 192 | 111 (58%) | 33 (17%) |

Fit 284 of 405 sold, probe 121 of 167. In 365 of the 405 sale visits the agent bought a joker after the sale in the
same visit (393 joker buys: class S 242, D 82, E 20, R 19, G 10, U 8, C 7, N 3, another copier 2); it re-bought the
joker K had sold 6 times (`extra.json`).

**Kf, Brainstorm-only (410 trades):** 137 sold (33%), 26 within one blind (6%); 2 of the sales were in
`selecting_hand` (during a blind, delta 3 and 21), the rest in shops; 0 engine removals; 273 held to end, 22 of them
won. By lineage sold / within one blind: s1 77 / 17 of 160, s2 52 / 7 of 148, s3 8 / 2 of 102.

**Kk:** `kk_lifts` 0 and `k_copier_removed` 0 in all 982 games: the mask never had to be lifted and the engine never
removed a bought copier. `kk_masked_steps` was above 0 in all 982 games (median 46 masked agent steps per game, 46,313
in all): the copier's SellJoker row was legal, and masked, at many steps of every game.

**Where Kk - Kf sits.** In every Kf game where the agent did not sell the copier (167 Blueprint, 273 Brainstorm), the
Kf game equals its Kk game: same `s26_final_hash`, same blinds. So all of Kk - Kf comes from the games where Kf sold:

| Stratum | Kf sold games | Kk - Kf on those games | Kk - Kf on kept games | Share-weighted (= the gate's Kk - Kf) | Wins Kk / Kf / base |
|---|---|---|---|---|---|
| Blueprint | 405 | **+0.990** (+0.753..+1.228, G 257) | 0 exactly | +0.701 | 36 / 19 / 17 |
| Brainstorm | 137 | +0.212 (-0.113..+0.536, G 106) | 0 exactly | +0.071 | 35 / 28 / 20 |

Wins are counts, descriptive only.

## 3. Keep states already on disk

What is saved:
- At every recorded exit (a greedy shop NextRound of Antes 1-8 with a copier offered or held), the side file holds
  the pre-exit game snapshot `d` and the rebuild state (table generator state, pickled ObsCompat, step cap, step
  count, agent steps). The exit row holds sha256s of the observation, mask and action table only. The mask hashed
  there is the env's `action_masks()`, taken before the controller's and Kk's restrictions.
- Full observation, full agent mask, action table and label row exist only in the Kk label records, at K's own two
  steps (sale, buy). The agent's action probabilities are not saved anywhere. No state between exits is saved.
- So "is the copier's SellJoker row in the saved mask at this exit" is **not recorded**. The nearest evidence:
  `kk_masked_steps` > 0 in every Kk game (above), and the copier carries no Eternal sticker in any snapshot (0 of
  3,951 + 2,713 Kk and 1,224 + 2,039 Kf). Reading the row at a given exit needs a `Rebuilt` replay, not done here.

**Kk: exits after K's trade with the bought copier held** (bought sort id found among the snapshot's jokers):

| Copier | s1 fit / probe | s2 fit / probe | s3 fit / probe | Snapshots | Games with at least one |
|---|---|---|---|---|---|
| Blueprint | 862 / 389 | 958 / 444 | 949 / 349 | 3,951 | 530 of 572 |
| Brainstorm | 812 / 290 | 759 / 195 | 481 / 176 | 2,713 | 388 of 410 |

These are keeps under the Kk mask: the agent chose NextRound with the copier's sale removed from its options, so they
are not free keep decisions.

**Kf: keeps without the Kk mask** (bought copier held at a later exit; the sale row's legality there is not recorded either):

| Copier | s1 fit / probe | s2 fit / probe | s3 fit / probe | Snapshots | Games with at least one |
|---|---|---|---|---|---|
| Blueprint | 393 / 183 | 41 / 14 | 435 / 158 | 1,224 | 309 of 572 |
| Brainstorm | 526 / 194 | 575 / 131 | 448 / 165 | 2,039 | 362 of 410 |

**Kf states before a voluntary sale.** The state at the sale itself is never saved (snapshots exist only at exits,
and the sale happens before the exit of that shop). Of the 405 Blueprint sales, 221 (all the delta-1 sales) have no
saved post-trade snapshot at all; 184 have at least one earlier free-keep exit (600 snapshots in all). Brainstorm: 26
with none, 111 with at least one (426 snapshots).

## 4. The agent's own copier behaviour without K

Events cover shop and pack phases only and carry no step, so the clock is the shop visit (NextRound events before the
action). NextRound events equal `shop_visits` in all 15,000 scan games and all 1,629 AO2 games (`extra.json`), and no
AO2 game skipped a blind (`blind_index` runs 1, 2, 3, ... in all 1,629, `scripts/skip_check.py`, `out/skip_check_ao2.txt`; the scan was not checked for skips), so blinds
done at a shop event = shop visits before it + 1. Acquisitions are BuyCard and PickPackCard events of a
copier; each is matched to the next shop SellJoker of the same key, else followed on the blind-entry and blind-end
boards. No copier appeared on a board without an acquisition event, and no copier sale lacked one. Every acquisition
was the agent's own (rule field empty).

| Per 1,000 games (15,000 games) | AO (scan AO26) | AO2 family |
|---|---|---|
| Blueprint shop buys / pack picks | 0.93 / 1.00 (14 / 15) | 0.93 / 1.00 (14 / 15) |
| Brainstorm shop buys / pack picks | 18.2 / 4.27 (273 / 64) | 18.2 / 4.27 (273 / 64) |
| Blind entries holding Blueprint / with a live target | 16.9 / 15.9 | 16.2 / 15.9 |
| Blind entries holding Brainstorm / with a live target | 198.7 / 189.2 | 203.2 / 201.3 |

Live target = `jor.assignment` on the entry board's order gives a target whose key is in `jor.COMPAT`. Blueprint
acquisitions by lineage (shop + pack): s1 14, s2 6, s3 9; Brainstorm s1 43, s2 107, s3 187.

Fates of the agent's own copiers (AO2 family): Blueprint 29 acquired, 11 sold in a shop (delta 0: 2, delta 3-9: 9),
18 held to game end; **sold within one blind 2 of 29** (both bought and sold in the same visit). Brainstorm 337
acquired, 58 sold in a shop (2 within one blind), 3 removed off the shop events (a blind-phase sale or a destruction,
not separable), 276 held to end. The AO family is within one or two games of these.

**Exits with a copier on offer** (AO2 family, 1,259 exits; 11 also held a copier). Every recorded offer is one the
agent left in the shop: the row is written at the agent's greedy NextRound with the copier still on offer. Offers the
agent bought, or rerolled away before leaving, never appear in these rows.

| Offer | When in the game | K's test | Count |
|---|---|---|---|
| Blueprint | first eligible exit | eligible direct / sale | 98 / 474 |
| Blueprint | after the first eligible exit | eligible direct / sale | 1 / 25 |
| Blueprint | before the first eligible exit | no_cash / no_sale_candidate | 7 / 3 |
| Blueprint | game with no eligible exit | no_cash / no_sale_candidate | 107 / 13 |
| Brainstorm | first eligible exit | eligible direct / sale | 38 / 372 |
| Brainstorm | after the first eligible exit | eligible direct / sale | 2 / 12 |
| Brainstorm | before the first eligible exit | no_cash / no_sale_candidate | 5 / 2 |
| Brainstorm | game with no eligible exit | no_cash / no_sale_candidate | 94 / 6 |

No offer was ineligible for `hidden`, `stone` or a pre-flight failure. AO family: the same within one exit.

**Candidate decline contexts.** An order-free lower bound: offered exits where the board (from the side snapshot) holds
no `jor.COMPAT` joker other than copiers, so no order can give the copier a target. Blueprint: **0 of 598** eligible
exits, 9 of 130 ineligible exits; Brainstorm: 0 of 424 eligible, 1 of 107 ineligible. This bound misses sale-funded
trades that sell the only other joker (4 of the 11 no-target trades in section 1) and boards whose targets the scorer
cannot value. For the latter, no frozen field covers offered-only boards; the held-copier boards of
the scan carry AO2's shadow status: baseline_best 1,572, changed 750, single_candidate 457, margin_refused 329,
protect_live 50, excluded (baseball 38, gt6 19, lt2 17, dagger 4); `ao2_unsupported` was empty on every row. So the
data hold almost no natural "decline" examples for K's eligible offers.

## 5. C2 power inputs (Blueprint-only stratum, AO2 family)

| | All (N 572, G 324) | s1 (185) | s2 (195) | s3 (192) |
|---|---|---|---|---|
| Base blinds mean / sd | 16.01 / 3.91 | 15.71 / 3.89 | 15.98 / 3.83 | 16.31 / 4.02 |
| sd of Kk - base | 3.22 | 3.75 | 2.45 | 3.38 |
| sd of Kf - base | 3.07 | 3.49 | 2.54 | 3.14 |
| sd of Kk - Kf | 2.09 | 1.85 | 2.54 | 1.77 |

The full block's paired sds (3.22, 3.07) are larger than the tranche's (2.71, 2.27, N 112). Fit vs probe: base mean
16.23 vs 15.46, base sd 3.97 vs 3.72, Kk - base sd 3.12 vs 3.46. Brainstorm-only for reference: base sd 3.66, Kk - base
3.09, Kf - base 2.91.

**Intra-deal correlation across lineages.** Blueprint-only deals by how many lineages share them: 150 in one lineage,
100 in two, 74 in all three. One-way ANOVA ICC by deal over the 174 deals with two or more lineages (422 games):
base blinds **0.60** (within-deal mean square 6.00, so within-deal sd 2.45), Kk - base 0.08, Kf - base 0.13. The deal
explains most of the spread of base blinds and little of the K effect.

**Counts for list sizing** (the C2 parent rule = the first eligible exit is Blueprint-only under AO2):

| Lineage | Fit 922000-925499 | **Probe 925500-926999** | All 5,000 | Per 1,000 deals (all / probe) |
|---|---|---|---|---|
| s1 | 130 | **55** | 185 | 37.0 / 36.7 |
| s2 | 137 | **58** | 195 | 39.0 / 38.7 |
| s3 | 138 | **54** | 192 | 38.4 / 36.0 |

A 5,000-deal C2 scan (934000-938999) should give about 185-195 parent-selected deals per lineage. The AO family's own
strata give 185 / 196 / 192.

Planning arithmetic, not a frozen method (the council freezes that): if each C2 copy plays a list of about 190 deals
and its per-game noise around the deal effect has sd 2.45 (an assumption: the within-deal sd above was measured across
lineages, not across copies of one lineage), the game noise in a copy's mean is about 0.18 blinds. With 5 copies per
arm per lineage and equal lineage weights, the SE of B from game noise alone is about 0.065, and the 80%-power
detectable gain at t(24) is about 0.19 blinds. Training-copy sd tau adds to each copy's variance: tau 0.2 gives about
0.29, tau 0.3 about 0.37 (formula: 2.92 x sqrt((0.18^2 + tau^2) x 2/5 / 3)).

## 6. Per-lineage contrasts (descriptive; each deal one game within a lineage)

| Stratum, lineage | N | V Kk - base | Kf - base | Kk - Kf |
|---|---|---|---|---|
| Blueprint s1 | 185 | +0.83 (+0.28..+1.37) | +0.24 (-0.27..+0.74) | +0.59 (+0.32..+0.86) |
| Blueprint s2 | 195 | +0.86 (+0.51..+1.20) | -0.13 (-0.49..+0.23) | +0.98 (+0.63..+1.34) |
| Blueprint s3 | 192 | +0.81 (+0.33..+1.29) | +0.29 (-0.16..+0.74) | +0.52 (+0.27..+0.77) |
| Brainstorm s1 | 160 | +0.71 (+0.18..+1.23) | +0.66 (+0.18..+1.13) | +0.05 (-0.18..+0.28) |
| Brainstorm s2 | 148 | +0.61 (+0.19..+1.03) | +0.44 (+0.05..+0.83) | +0.17 (-0.00..+0.34) |
| Brainstorm s3 | 102 | +0.56 (-0.09..+1.21) | +0.60 (-0.06..+1.25) | -0.04 (-0.10..+0.02) |

V is alike in all three lineages; the split between buying and keeping is not. s2, which sells 79% of K's Blueprints at
the first shop, gets nothing from the buy alone and the most from the keep.

## Caveats

- All of this is the fixed shop13c parents under a scripted trade. It describes what these agents do with a copier K
  forced on them; it does not say what a trained policy would do or gain.
- "Sold within one blind" counts agent sales with delta at most 1. Under Kf a same-shop sale is impossible by
  construction (delta 0 could only come from a sale in the next blind; none occurred), while the agent's own buys can
  be sold in the same visit (2 Blueprints were). The 40 Blueprint games lost in the
  first blind after the buy are censored for this count (they are in the 572 denominator; the 532 denominator drops them).
- The natural-acquisition timeline uses event order, not steps. Sales during a blind are invisible in the events; the
  board check catches a copier gone from a blind board but cannot tell a blind-phase sale from a destruction.
- The decline-context count is a lower bound and ignores which joker a sale-funded trade would sell (4 of K's
  Blueprint trades sold the board's only other joker).
- The ICC and the sds come from three lineages on one block; a C2 list on a new block may differ. Wins are counts only.
- The SellJoker legality at individual Kk exits, observations at exits, and the agent's action probabilities are not
  on disk. Getting them needs `Rebuilt` replays or new games, which this note did not run.
