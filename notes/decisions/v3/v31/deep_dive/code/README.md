# v3.1 code and design audit: V31Policy against A2's V3Policy

Date: 16 Dec 2026. Scope: the network and its route only. Training dynamics and game behaviour are covered by two
other audits. Labels: **measured** means a script in this folder computed it. **Inferred** means it follows from
measured numbers. **Guess** means nothing here tests it.

## The goal

v3.1 (`V31Policy`, hand_cap 32) won 80 of 3,000 V3_DEV games; A2 (`V3Policy`, hand_cap 8, same recipe and seeds) won
408. This audit looks for a defect in V31Policy, or for information A2's network gets and v3.1's does not, that would
slow learning.

## The answer in plain language

**No bug was found.**
- The observation reaches the network intact, and every play and discard is scored from the right cards.
- No legal action gets the masked logit.
- The optimizer trains every parameter, and the actor and critic share no gradient.

**Two information gaps remain, both by design. Neither is tested by a training run.**

1. **v3.1's actor reads money, ante, hand levels and the boss weakly.**
   - A2's trunk input contains 11,520 menu numbers that are mostly zero. Its LayerNorm (which rescales the whole input
     vector to unit spread) therefore scales every real feature up by about 3.4. v3.1's scales them down by about 1.2.
   - By the end of training, A2's first trunk layer responds to the `global` vector (money, ante, hands and discards
     left, hand levels, boss effects, tags) 2.8 times as strongly as v3.1's. `hand_summary` gets 2.6 times, `v3` 3
     times. At step 0 the ratio was only 1.5. (measured)
   - The shop head makes it worse. A2's shop head reads the raw `global` vector, joker rows, consumable rows and an
     offer summary directly. v3.1's reads only the trunk's output. (code)
2. **The menus never reach v3.1's trunk, and A2's trunk uses them.**
   - Zeroing the menus in A2's trunk alone changes 29% to 37% of its greedy hand choices: 24% to 32% from the play
     menus, 10% to 12% from the discard menus. (measured)
   - Nothing in v3.1's observation summarises the discard menus. A play slot cannot see how good the best discard is.
     (code)
   - On identical states, v3.1 discards more often than A2 (26% to 34% of hand decisions against 21% to 27%). When no
     play clears the blind, v3.1 also plays a scoring combo with extra cards (free card cycling) less often (4% to 10%
     against 12% to 16%). (measured)
   - v3.1 does not ignore the menus. It plays a clearing hand when one exists 97% to 98% of the time, against A2's 90%
     to 93%, and both rank the scored plays alike. (measured)

**One measured symptom has no consequence found.** v3.1's trunk output (the "latent") grows to 4 times A2's size and
saturates the tanh layers of both heads (most hidden units sit in the flat part of tanh).
- In the shop head, only about 7 of 64 units still separate one item from another, against 17 to 26 in A2.
- But the gradient each shop decision sends to the row weights is as large as A2's. It agrees across decisions as
  much as A2's. v3.1's shop logits separate items more sharply than A2's.
- All three v3.1 copies saturate alike, although their win counts differ (13, 36, 31 of 1,000).
- So it is a symptom, not an established cause. (measured)

The ranked list is in the last section.

## How to rerun

- The job ran commit 50fa836c. `git diff 50fa836c HEAD -- scripts/ native/` is empty, so these probes read the code the
  job ran.
- Python: `~/personal_projects/balatro_rl/.venvs/py-v31run/bin/python`. Run from this folder.
- Set `AUDIT_SCRATCH` to a scratch folder for the collected states. They are not committed.
- Every probe uses at most 2 torch threads.

| Script | What it does | Output |
|---|---|---|
| `common.py` | Shared helpers: the run's env stack (`kl_analysis/probe.py`), model paths, a step-0 model built as the trainer builds it, and the derived A2 observation of a hand_cap=32 state | |
| `collect.py KIND SEED STEPS` | 8 envs x 1,000 steps of each final's own sampled play on AUDIT deals, always on a hand_cap=32 env (A2 reads the derived hand_cap=8 obs). 8,000 decisions per copy, seeds 1-3 | scratch `.npz` |
| `probe_config.py` | Parameter groups, optimizer coverage, init gains per Linear, actor/critic gradient isolation | `data/config.json` |
| `probe_align.py` | `hand_refs` against the live action table, row order, menu placement, the cards a play removes, and the derived A2 obs against a real hand_cap=8 env in lockstep | `data/align.json` |
| `probe_keys.py` | Center-key decoding of the keyed sets, padded rows, what `pack_card` holds in packs | `data/keys.json` |
| `probe_terms.py SEED` | Per phase: logit scale, legal actions at NEG, entropy. Each head's terms and saturation, the pooling, and the trunk's input mix. Run at step 0, 1M, 10M and the final | `data/terms_s1.json` |
| `probe_units.py SEED` | Hidden units per decision that still separate slots or rows, mean tanh slope, latent size (7 checkpoints) | `data/units_s{1,2,3}.json` |
| `probe_grad.py SEED` | Shop head, by ante: logit spread across rows, units, per-decision gradient size and agreement into the row and context weights | `data/grad_s{1,2,3}.json` |
| `probe_critic.py` | The critic's input mix | `data/critic.json` |
| `probe_drift.py` | How far each parameter moved from step 0 | `data/drift.json` |
| `probe_choice.py SEED` | Hand choices against the menu, both finals on both state sets; menu ablations | `data/choice_s{1,2}.json` |
| `probe_clear.py SEED` | What each final plays when a play clears the blind (scored combos only, no credit for supersets) | `data/clear_s{1,2}.json` |

## 1. Information parity

What each actor reads, from the code and checked on live states:

| Information | A2 (`V3Policy`) | v3.1 (`V31Policy`) |
|---|---|---|
| `global` (235: phase, money, hands and discards left, ante, hand levels, vouchers, boss effects, tags, discard pile, best-hand scalars) | flattened into the trunk; also raw in the shop head context (`shop_head.py:134-141`) | trunk only (`v31_policy.py:135`) |
| `v3` (185: next and current boss, offered tags, unseen-deck enhancement counts, most-played hand) | trunk | trunk |
| `hand_summary` (61: best lower and upper score / need, per hand type, deck tallies; no discard-menu summary) | trunk | trunk |
| `entity_counts` | trunk, raw | trunk, raw; also masks the pooling |
| hand cards | 8 rows flattened; slot head on 8 cards or fewer | up to 32 rows, set MLP pooled by sum, max and attention; hand head on any hand size |
| jokers (8 x 15, key in column 0, position in column 9) | flattened; key embedding (8 wide) pooled in the shop context and the critic | set MLP with a 32-wide key embedding, pooled |
| consumables (4 x 7) | flattened; raw in the shop context | set MLP with key embedding and slot position |
| shop_item (10 x 9) | flattened; offer pool in the shop context | set MLP with key embedding, pooled |
| pack_card (5 x 15) | flattened | pooled through the hand_card MLP |
| play menus (`menu`, `menu_high`, `menu_hidden`) | trunk (all 2,304 x 3), the menu bias, slot head input | the menu bias and the hand head input, each slot's own values only |
| discard menus (`menu_discard`, `menu_discard_ratio`) | trunk (all 2,304 x 2), the menu bias, slot head input | the menu bias and the hand head input, each slot's own values only |
| shop rows (`shop_refs`) | shop head; critic sum and max | shop head (context: latent only); critic sum and max |
| `hand_refs` | not in the space | hand head only |

The gaps are the two menu rows and the `global` row: v3.1 sees menus only slot by slot, and its shop head reads
`global` only through the trunk.

Checks on live states (measured, `data/align.json`, `data/keys.json`):

- **Lockstep.** 1,500 steps with the same random actions on a hand_cap=32 env and a hand_cap=8 env with the same
  deals. The derived A2 observation equals the real one in every key at every step, and the masks agree. 78 steps had
  more than 8 cards. So both policies were compared on identical information.
- **`hand_refs`.** Checked against the live table on 5,903 hand states: 2.34M play/discard rows, 0 mismatches. 0 legal
  plays or discards lack a row. Hand row k carries position k in its column 12 (0 mismatches).
- **Played cards.** In 402 random plays and discards, the cards that left the hand were exactly the rows `hand_refs`
  names, every time.
- **Menu placement.** Menus sit only on play rows (`menu`, `menu_high`) and discard rows (`menu_discard*`). 98% of
  play rows have a zero menu by design: only the "structural" combos are scored (`hand_combos.structural_combos`),
  about 4 per state.
- **Center keys.** Joker, consumable and shop_item column 0 decodes to whole ids (largest error 1.5e-5 x 299), so
  `round(x * 299)` picks the right embedding row. Padded entity rows are all zero.
- **Pack rows.** In the pack phase, 93% to 97% of `pack_card` rows are face-down rows that carry only "face down" and
  the position. Arcana, Celestial and Buffoon contents are not in `pack_card` for either policy; both see them only
  through the shop rows. This is the same for both, so it is no gap between them.

Nothing is dropped, mis-sliced or wrongly masked. **Severity: fine.**

## 2. Action logits

Code read: `v31_policy.py:233-262`.
- The hand head scores populated `hand_refs` rows in the hand phase, as menu bias plus head, in place of `action_net`.
- The shop head scores populated shop rows, and every other index gets NEG.
- Other actions use `action_net(latent)` plus the menu bias.

Measured on 400 decisions per phase, s1, at step 0, 1M, 10M and final (`data/terms_s1.json`):

- No legal action ever has a logit at NEG, in any phase, for either policy.
- At step 0, v3.1's hand logits are exactly the menu bias (spread 0.06). The shop logits are all 0 (uniform), as
  designed.
- At the final, legal logits are large in both policies but finite and comparable: hand range 35 (A2 27), shop 37
  (28), blind select 33 (19). Both can express sharp preferences (hand max probability 0.57 against 0.55).
- `shop_head.out.bias` stays exactly 0 in both. All legal shop actions are rows, so a shared constant cancels in the
  softmax. Fine.
- Menu weights at the final (low, high, hidden, discard_p, discard_ratio): v3.1 0.96, 0.90, 0.14, 0.82, 0.65. A2 0.41,
  0.38, 0.13, 0.33, 0.10.

**Severity: fine.**

## 3. Trunk input: the plain keys are read weakly (design gap; measured)

`probe_terms.trunk_mix` takes the first trunk layer after LayerNorm. For each input block it reports the RMS of that
block's contribution to the layer's pre-activation, per unit, and the block's share of the total.

| | LayerNorm input std | `global` RMS (share) | `hand_summary` | `v3` | pooled sets / raw entity rows | menus |
|---|---|---|---|---|---|---|
| A2 actor, step 0 | 0.297 | 1.17 (81%) | 0.19 (2.2%) | 0.09 (0.5%) | (raw rows 10%) | 0.13 (1.0%) |
| v3.1 actor, step 0 | 1.38 | 0.80 (33%) | 0.11 (0.6%) | 0.09 (0.4%) | 64% | - |
| A2 actor, final | 0.297 | 6.06 (64%) | 1.72 (5.2%) | 0.59 (0.6%) | (raw rows 27%) | 1.16 (2.4%) |
| v3.1 actor, final | 1.16 | 2.18 (23%) | 0.65 (2.1%) | 0.20 (0.2%) | 74% | - |
| A2 critic, final | 1.02 | (74%) | (8.2%) | (1.7%) | 13% | - |
| v3.1 critic, final | 1.06 | (71%) | (3.1%) | (0.3%) | 25% | - |

- **What.**
  - A2's actor LayerNorm divides by 0.297, because the 11,520 menu inputs are mostly zero. Every real feature
    therefore enters its first layer 3.4 times larger. v3.1's divides by about 1.2.
  - At step 0 the response to `global` differs only by 1.5 times (0.80 against 1.17), because A2's ortho-initialised
    weights are spread over 12,439 inputs.
  - By the final, A2's response grew 5 times and v3.1's 2.7 times. A2's trunk now reacts 2.8 times as strongly to
    `global` as v3.1's.
- **Where.** `v31_policy.py:134-146` (trunk input), `v3_policy.py:140-145` (one LayerNorm over the whole concatenation).
- **Why it may matter.** (inferred)
  - Adam moves each weight by about the learning rate whatever the gradient size. A weight on an input 3.4 times
    smaller therefore changes the layer's output 3.4 times more slowly per update.
  - Both critics settled on the same mix (71% to 74% `global`), so the gap is on the actor side only.
  - Money and ante reach v3.1's shop choices only through this weaker path, because its shop head context is the latent
    alone (`v31_policy.py:260`). A2's shop context adds the raw `global`, the joker and consumable rows and the offer
    pool (`shop_head.py:134-141`).
- **Fit with the curves.** On the 200-game curve evaluations (`jobs/*/run/eval/curves`):
  - At 5M, v3.1 beat more blinds than A2 in two of three copies (13.1 and 13.3 against 9.2 to 10.8).
  - From 15M, A2 wins 10 to 36 of 200 per copy, and v3.1 0 to 9.
  - v3.1 s2 beats more blinds than any A2 copy at the final (16.0), yet wins 7 of 200.
  - v3.1 therefore falls short in the late antes, where the joker build and the economy decide the game. That fits a
    weak read of money and ante, but does not prove it. (curves measured; the link inferred)

## 4. Menus: A2's trunk uses them, v3.1 cannot (design gap; measured)

`probe_choice.py`: hand decisions with 8 cards or fewer (so A2's slot head is on) and at least one scored legal play,
about 2,600 to 3,100 per state set. Both finals score the same states.
- "Menu" is `obs["menu"]`, the lower-bound score divided by the chips needed, clipped to 3.
- A **superset play** is an unscored play (menu 0) whose cards contain a scored combo: the same scoring cards plus
  extras. It is credited with the best menu it contains.

| s1 (s2) | v3.1 on own states | A2 on v3.1's states | v3.1 on A2's states | A2 on own states |
|---|---|---|---|---|
| greedy discards | 34% (26%) | 27% (21%) | 29% (26%) | 23% (23%) |
| can clear: greedy plays a clearing hand (credited) | 98% (97%) | 93% (90%) | 97% (97%) | 92% (91%) |
| regret of greedy plays (1 - credited menu / best) | 0.08 (0.06) | 0.14 (0.11) | 0.05 (0.07) | 0.13 (0.11) |
| cannot clear: greedy is a superset play (free cycling) | 4% (10%) | 12% (16%) | 4% (10%) | 15% (14%) |
| rank correlation of logit and menu over scored plays | 0.70 (0.67) | 0.75 (0.68) | 0.66 (0.67) | 0.65 (0.68) |
| zero all menus: greedy changes | 72% (72%) | 80% (84%) | 75% (70%) | 84% (83%) |
| zero A2's trunk menus only: greedy changes | | 29% (34%) | | 37% (34%) |
| ... play channels only | | 24% (31%) | | 32% (29%) |
| ... discard channels only | | 10% (11%) | | 12% (10%) |

- **What.**
  - A2's trunk sees every slot's menus, and uses them: they change a third of its hand choices, mostly through the play
    channels, about a tenth through the discard channels.
  - v3.1's latent has no menu at all. `hand_summary` gives it the best play's score, but nothing in v3.1's observation
    summarises the discard menus. When v3.1 scores a play, it cannot weigh it against the odds of the best discard.
  - On the same states v3.1 discards 3 to 7 points more often than A2, and cycles cards with superset plays less.
- **What it is not.** v3.1 follows the menu scores at least as well as A2. When a play clears the blind, it plays one
  97% to 98% of the time, against 90% to 93%, with lower regret and the same rank correlation.
- **Where.** By design: `v31_policy.py:25-27` and build plan section 3 ("No `menu*` ... key enters a trunk").
- **Why it may matter.** (inferred) Late-ante bosses such as The Needle (one hand) and The Water (no discards) turn on
  exactly this play-or-discard choice.

## 5. The latent grows and saturates both heads: measured, no consequence found

`probe_units.py` (hand decisions with 8 cards or fewer, 300 per checkpoint) and `probe_grad.py` (shop and pack
decisions, 200 per ante group).
- A unit "separates" a decision's rows when its tanh output varies across them (std above 0.05).
- The tanh slope is 1 - tanh², averaged over rows and units.

| step | v3.1 latent RMS | A2 latent RMS | v3.1 hand units / slope | A2 hand units / slope | v3.1 shop units / slope | A2 shop units / slope |
|---|---|---|---|---|---|---|
| 0 | 0.68 | 0.66 | 56 / 0.35 | 63 / 0.83 | 63 / 0.80 | 55 / 0.66 |
| 0.54M | 2.28 | 1.94 | 42 / 0.18 | 48 / 0.58 | 40 / 0.34 | 35 / 0.33 |
| 1M | 1.96 | 1.81 | 44 / 0.25 | 40 / 0.47 | 35 / 0.29 | 32 / 0.28 |
| 3M | 2.32 | 1.78 | 40 / 0.19 | 35 / 0.36 | 24 / 0.19 | 24 / 0.18 |
| 10M | 4.76 | 1.69 | 22 / 0.08 | 25 / 0.20 | 11 / 0.08 | 20 / 0.15 |
| 20M | 6.69 | 1.72 | 15 / 0.05 | 32 / 0.25 | 7 / 0.05 | 22 / 0.16 |
| 30M | 6.31 | 1.53 | 17 / 0.06 | 41 / 0.33 | 7 / 0.05 | 24 / 0.17 |

The table is s1. At the final, s2 and s3 give v3.1 21 to 23 hand units and 7.6 to 8.7 shop units, against A2's 40 to 45
and 17 to 23 (`data/units_s{2,3}.json`, `data/grad_s{2,3}.json`).

- **What.**
  - The per-decision context term `ctx(latent)` reaches RMS 21 in the hand head and 15 in the shop head at the final,
    against a per-row term of 3.1 and 0.8. In A2 the context term is 2.9 (slot head) and 3.8 (shop head).
  - Where: `v31_policy.py:192-194` (`_score`), `v31_policy.py:247` (hand head), and the trunk, `v3_policy.py:140-166`,
    which ends in SiLU with no normalisation. A2 has the same layout. Only its latent stays small. Why v3.1's grows is
    not established.
- **The functional tests do not show a deficit** (`data/grad_s{1,2,3}.json`, final, ante 1-4 and ante 5 and up):
  - Shop logits separate items more sharply in v3.1: a spread of 13.0 to 14.7 across a decision's rows, against 9.4
    to 12.0.
  - The per-decision gradient into the row-side weights is the same size: 5.7 to 11.9 in v3.1, 7.5 to 13.3 in A2. The
    larger output weights downstream make up for the flat tanh.
  - The agreement of those gradients across decisions is the same: 0.12 to 0.18 in v3.1, 0.15 to 0.19 in A2.
  - Late antes look like early antes in both.
  - The three v3.1 copies saturate alike (7 to 9 shop units) but win 13, 36 and 31 of 1,000, so saturation does not
    order them.
- **Severity:** design gap, a symptom only. Worth a LayerNorm on the latent if the network is rebuilt anyway. It is not
  shown to slow learning.

## 6. Smaller findings

- **The hand head starts a third saturated** (design gap, early only; measured).
  - At step 0 the per-slot term has RMS 2.27, against 0.40 for A2's slot head.
  - The cause is `enc`: it sums up to five LayerNorm'd 64-wide card encodings through a default-initialised Linear,
    giving RMS 2.1 on its own (`v31_policy.py:209-213, 244-247`).
  - 33% of units start saturated (A2: 0.002%), and the mean slope is 0.35 against 0.83.
  - This adds to the zero-init lag that `kl_analysis/README.md` measured. That lag closed by about 700k steps.
- **Attention pooling is a mean pool in practice** (minor; measured).
  - The learned queries start at zero and end with norms of 0.19 to 0.68.
  - The attention weights stay within 2% of uniform in every set (relative entropy at least 0.98).
  - The attention pool therefore equals sum / count, which the sum pool and `entity_counts` already carry.
- **Other encoder checks** (fine).
  - Masked rows are excluded by filling, never by multiplying (`v31_policy.py:94-102`).
  - LayerNorm runs over each row's 64 features, never across rows (`:89-91`).
  - Consumable slot position is an input (`:129-131`).
  - Key embeddings are N(0,1) and 32 wide. The actor's moved 12% from their start; A2's 8-wide ones moved 31%. 26 of
    300 rows never moved in either run (keys never seen), which also confirms that the rebuilt step-0 model is the
    run's own init (`data/drift.json`).
- **Critic** (fine; measured).
  - It sees the same information as A2's critic: plain keys, pooled sets and pooled shop rows, and no menus in either.
  - Gradient isolation holds on real decisions. The value loss reaches only `vf_features_extractor`,
    `mlp_extractor.value_net` and `value_net`. The log-probability reaches only actor modules. A2 is the same
    (`data/config.json`).
- **Optimizer and init** (fine; measured, `data/config.json`).
  - One Adam group: lr 3e-4 to 3e-5, eps 1e-5, as A2. All 84 parameters are in it once (A2: 34 of 34), and none is
    frozen.
  - As loaded: `V31Policy`, [256, 256], SiLU, separate extractors, `ortho_init=True`. The manifest's
    `"activation": "tanh"` is a stale CLI default that the v3 policies override.
  - SB3's orthogonal init reaches the same kinds of layer in both:
    - gain √2 on every set MLP Linear, the critic's `shop_row` and the trunk Linears;
    - 0.01 on `action_net`;
    - 1 on `value_net`.
  - The heads keep PyTorch's default init with a zero output layer, in both.
  - 1.64M parameters against 2.16M. Most of the difference is A2's 12,439-wide first trunk layer.

## Findings ranked by how likely each is to explain the slow learning

| # | Finding | Where | Severity | Evidence |
|---|---|---|---|---|
| 1 | The actor trunk reads `global`, `hand_summary` and `v3` weakly: 2.6 to 3 times less response than A2 by the final. The shop head context is the latent only, while A2's also reads raw `global`, jokers, consumables and offers. v3.1 falls short in the late antes, where economy and build decide. | `v31_policy.py:134-146, 260`; `v3_policy.py:140-145`; `shop_head.py:134-141` | design gap | measured response; cause of the win gap inferred |
| 2 | No menus in the trunk, and no discard-menu summary anywhere. A2's trunk menus drive a third of its hand choices, a tenth from discard menus. v3.1 discards more and cycles cards less on identical states. | `v31_policy.py:25-27` (by design) | design gap | measured use and behaviour; effect on wins inferred |
| 3 | Latent grows to 4 times A2's size and saturates the hand and shop heads. Row gradients, their agreement and the logit spread match A2's, and saturation does not order the three copies. | `v31_policy.py:192-194, 247`; `v3_policy.py:140-166` | symptom | measured; no consequence found |
| 4 | Hand head starts 33% saturated. | `v31_policy.py:209-213, 244-247` | design gap, early only | measured |
| 5 | Zero-init hand head with no per-slot `action_net` term: almost no hand-play change in the first updates, closed by about 700k (`kl_analysis`). | `v31_policy.py:254-256` | design gap, early only | measured earlier |
| 6 | Attention pooling stays uniform. | `v31_policy.py:94-102` | minor | measured |
| - | Observation, `hand_refs`, slicing, masking, NEG, optimizer, init, actor/critic isolation | | fine | measured |

## What this does and does not show

- It shows that the code is correct. It also shows where v3.1's network sees less than A2's: the plain keys at a lower
  scale, no raw context in the shop head, and no menus in the trunk.
- It does not show that findings 1 or 2 caused the win-rate gap. That needs a run. Two cheap tests, each a single
  change to v3.1:
  - give the shop head A2's context (raw `global`, joker and consumable rows, offer pool) and scale the flat keys
    before the trunk LayerNorm;
  - add a pooled summary of the five menu channels (max and mean over play and over discard slots) to the trunk input.
- Which one matters more is a guess.
- **Sample limits.** Each state set is one final's own sampled play: 8 games side by side for 1,000 steps (8,000
  decisions) on AUDIT deals. Only deals that reach the late antes add late-ante states, so those are a minority. The
  ante 5 and up groups in `probe_grad.py` have 200 decisions each.
