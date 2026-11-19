# shop26 facts: how likely is the sampled policy to acquire a copy joker? (19 Nov 2026)

Question: at a shop exit where Blueprint (`j_blueprint`) or Brainstorm (`j_brainstorm`) is on offer and affordable, what
probability does each shop13c final's **sampled** policy (the full masked distribution) put on acquiring it? This decides
whether PPO can explore buying Blueprint in a +1M continuation. Gathered by an Opus 5.5 sub-agent, read-only, 2 cores.

## Method (what was done)
- **States.** Round 24's 8,764 captured rule-R exits (shop21 R arm LH2RAOa4, deals 952000-952449 per copy, Antes 4-6),
  `/home/lostcase/personal_projects/balatro_rl/archive/round24/replay_{952000,c2,c3}/exits/*.json.gz`. R fires after the
  network greedily chose NextRound and before AO (`scripts/rust_scripted_shop.py` `_play_seed`), so each snapshot is the
  state the network saw. 55 exits have a copy joker affordable (`cost <= dollars`): 41 Blueprint offers, 14 Brainstorm
  offers. The counts match `../copy_jokers/exit_offers.out`.
- **Models.** Each exit is read by the copy that played it: `shop13c_s{1,2,3}/final.zip` under
  `~/balatro_backup/from_mac/jru/shop19_work/aov/runs/jackdaw_0.2.3+scoreapi.597d581/`. The sha256 prefixes are
  164f0d2c, e0a25f7e and 68de30e4; the script asserts them. Extra readers: `shop19fa_s1` on copy 1's states and
  `shop19fb_s3` on copy 3's states.
- **Restore.** The eval stack is `evaluate.make_env` with the +ov2 flags (Python route, as `rust_shop_panel.run_job`).
  jackdaw refuses a cross-phase `replace_state`, so the script builds a new `Game` from the snapshot
  (`rust_score.game_from_dict`) and swaps it into the adapter. Then it runs the refresh of
  `native_obs/build/inject_steps.py` `py_refresh`.
  - The shop-phase `global` timing columns ([6]-[9], [13], [14], [18]-[20], [122]-[132], [226], [234]) come from
    obs_compat's last-round record, which is carried state. It is rebuilt from the game's own BlindRecorder row:
    blind key, target, chips, hands and discards at round end, with mult and debuff from jackdaw's `blinds.json`.
    `ObsCompat.installed(record)` installs it.
- **Probes** (copied states only, nothing played on):
  - the masked policy at the exit;
  - for each legal SellJoker, a fresh injection, that sale stepped through the whole stack, and the policy read again.
  - P(acquire offer k) = P(BuyCard k now) + sum over j of P(sell j) x P(BuyCard k | sold j). This is a one-decision
    probability at the exit.

## Restoration checks (`validate.out`, `checks.out`)
| Check | Result |
|---|---|
| Restored argmax = NextRound (the recorded greedy choice), all 8,764 exits | **8,764 / 8,764**; thin-margin exits (P(next) < 0.6): 1,276 / 1,276 |
| Same, with the last-round record left out | 4,021 / 8,764 (the record is essential; with it, the observation is right) |
| Blind row vs snapshot blind states (ante, slot) | 0 mismatches |
| BuyCard row target = offer position: step the row after the top sale, read the new joker | 86 ok, 0 bad |
| Reused stack vs fresh stack, same state | max abs difference in log-prob 0; no step terminated or truncated |

## Findings (`summary.out`; one row per affordable offer at an exit, own copy's model)
| Offer | n | P(acquire) median | mean | max | > 1% | > 0.1% |
|---|---|---|---|---|---|---|
| Blueprint, pooled | 41 | 1.4e-7 | 6.3e-5 | 8.8e-4 | 0 | 0 |
| Blueprint s1 / s2 / s3 | 13 / 14 / 14 | 1.2e-7 / 1.2e-7 / 1.1e-6 | 6.8e-5 / 5.0e-5 / 7.1e-5 | 8.1e-4 / 7.0e-4 / 8.8e-4 | 0 | 0 |
| Brainstorm, pooled | 14 | 1.6e-3 | 0.081 | 0.38 | 5 | 9 |
| Brainstorm s1 / s2 / s3 | 6 / 6 / 2 | 7.5e-5 / 9.4e-3 / 0.18 | 0.031 / 0.097 / 0.18 | 0.19 / 0.38 / 0.36 | 1 / 3 / 1 | 2 / 5 / 2 |
| Other jokers in the same exits (yardstick) | 31 | 1.7e-4 | 0.022 | 0.47 | 5 | 11 |

The decomposition shows where Blueprint is blocked:
| Quantity at copy-joker exits | Blueprint (41) | Brainstorm (14) | other jokers (31) |
|---|---|---|---|
| Full board | 39 / 41 | 14 / 14 | n/a |
| P(NextRound) at exit, median | 0.89 | 0.73 | n/a |
| P(Reroll) at exit, median (max) | 0.08 (0.49) | 0.02 (0.32) | n/a |
| Total P(SellJoker) at exit, median (max) | 1.5e-3 (0.21) | 1.7e-2 (0.51) | n/a |
| P(buy it \| slot just freed), after the top sale, median (max) | **2.5e-4** (2.1e-2) | **0.49** (1.0) | 0.040 (1.0) |
| Log-prob gap, buy row vs best action after the top sale, median (closest) | **-8.0 nats** (-3.6) | 0.0 (0.0) | -2.5 (0.0) |
| Free-slot exits: P(buy Blueprint now) | 8.1e-4, 7.0e-4 (2 exits) | n/a | n/a |

- **At these exits Blueprint is blocked twice.** The network rarely sells, and with a slot freed it still ranks
  Blueprint about 8 nats (a factor of about 3,000) below its best action. The best action is mostly Reroll, NextRound,
  another buy or opening a pack. Brainstorm, by contrast, is the network's top choice once a slot is free (median
  gap 0), so only the sale stands between the network and Brainstorm.
- **A plain +1M continuation moved Blueprint in one of two copies.** These are the same states, and each reader uses
  its own top sale. Paired log10 P(buy Blueprint | top sale):
  - shop19fa_s1 vs shop13c_s1: median shift +1.49 (n 13, range +0.16 to +2.07). Blueprint P(acquire): mean 3.2e-3, max
    4.0e-2, 1 exit above 1%, 2 above 0.1%. The parent on the same states: mean 6.8e-5, max 8.1e-4, none above 0.1%.
    The child's mean rests mostly on one exit.
  - shop19fb_s3 vs shop13c_s3: median shift -0.10 (n 14, range -8.5 to +3.6). P(acquire): mean 1.8e-4, max 2.5e-3,
    against the parent's 7.1e-5 and 8.8e-4.
  - The parent played these states, not the child.
- **Selection.** The network bought Blueprint 0 times in these 8,764 visits (F4 item 1; no `BP net buy` key in
  `../copy_jokers/exit_offers.out`). The 41 exits are therefore every final-roll affordable Blueprint offer in these
  1,350 games, with nothing selected out. Brainstorm is different: the network took 7 of the 21 final-roll affordable
  Brainstorm offers (8 net buys at Antes 4-6, 5 of them after a sale in that visit; `extras.out` b). Those 7 states are
  not in the table, so the Brainstorm rows are **censored low**.
- **Another arm, for context** (`extras.out` a). The 4 greedy Blueprint buys in the shop13c own-shop panel (900 games,
  deals 100000+) came after a SellJoker in the same visit in 3 cases (Antes 3-5); the fourth was at Ante 2 with no
  sale first.

## What it implies for about 9,000 training games (+1M steps)
Three separate figures; they do not add up to one estimate.
1. **The late full-board route** (Antes 4-6, at the exit decision).
   - Offer rate: 41 affordable Blueprint offers on the final roll in 1,350 games = 0.030 per game. This is a lower
     bound: it counts the final roll only, Antes 4-6 only, and greedy rerolls (sampled play rerolls more: median
     P(Reroll) 0.08 at these exits).
   - Each copy-joker exit has a median of 1 network decision on its final roll (mean 1.75 over all 55 exits,
     `extras.out` c). The per-decision P(acquire) has mean 6.3e-5.
   - So for the shop13c parents: 9,000 x 0.030 x 1.75 x 6.3e-5 = **about 0.03 sampled Blueprint acquisitions**. Ten
     times more offers gives about 0.3. **On this route the parents will not explore Blueprint.**
   - At shop19fa_s1's mean (3.2e-3, resting on one exit) the same product is **about 1.5**; at shop19fb_s3's mean
     (1.8e-4) it is about 0.09.
   - Brainstorm on the same route (parents): 14 offers in 1,350 games x 1.75 x 0.081 = about 13 in 9,000 games. This
     leaves out the states where the network buys it outright.
2. **Per decision with a slot free** (Antes 4-6).
   - P(buy Blueprint) after the top sale: median 2.5e-4, mean 2.3e-3, max 2.1e-2. Over all sales: median 5.4e-4,
     mean 3.0e-3, max 2.7e-2.
   - At the 2 free-slot exits it is 8.1e-4 and 7.0e-4.
   - After the top sale, Brainstorm gets 0.49 (median) and other jokers 0.04.
3. **Not measured here: sampled play at Antes 1-3 and in states where buying is the greedy choice.**
   - The recorded greedy rate is 0-2 Blueprint buys per 1,000 games for each shop19 copy (AO arm) and 4 in 900 for the
     shop13c own-shop panel (F4). Scaled to 9,000 games, that is about 0-18 and about 40.
   - A greedy count is neither a floor nor a ceiling for sampled play: context, not an estimate.

## Caveats
- One or two decisions deep at the exit: no earlier decisions or rolls, no Buffoon packs, no Antes 1-3 or 7-8. The
  1.75 multiplier assumes the other final-roll decisions look like the exit state.
- The last-round record leaves out out-of-round hand and discard changes from d_size jokers bought or sold earlier in the
  visit (obs_compat rule H), and a boss disabled by Luchador. The 8,764 / 8,764 argmax agreement bounds the effect.
  With the record left out, Blueprint P(acquire) would read median 1.7e-3 (`summary.out`): a broken observation that
  makes the network sell at 4,328 exits where it chose NextRound.
- Brainstorm n = 14 is small (copy 3: 2 exits). The states come from arm LH2RAOa4 (LH plays hands from Ante 4, AO
  orders jokers); in training the network plays its own hands, so board and money at a given ante differ.

## Files and commands (this folder; nothing committed)
- `taskset -c 0,1 ~/.cache/jdvenvs/py-rust023/bin/python buy_probability.py probes.jsonl --validate 300 --extra` (26 s),
  and the same with `probes_norecord.jsonl --norecord`. `validate.py` gives `validate.out` (all exits, 2 min 46 s);
  `checks.py` gives `checks.out`. `summarize.py` gives `summary.out` and `extras.py` gives `extras.out`
  (`python3 -I`, records only).
