# v3.1 code and design audit: V31Policy against A2's V3Policy

Date: 16 Dec 2026. Scope: the network and its route only. Training dynamics and game behaviour are covered by two
other audits. Labels: **measured** means a script in this folder computed it. **Inferred** means it follows from
measured numbers. **Guess** means nothing here tests it.

## The goal

v3.1 (`V31Policy`, hand_cap 32) won 80 of 3,000 V3_DEV games; A2 (`V3Policy`, hand_cap 8, same recipe and seeds) won
408. This audit looks for a defect in V31Policy, or for information A2's network gets and v3.1's does not, that would
slow learning.

## The answer in plain language

No bug was found. The observation reaches the network intact. Every play and discard is scored from the right cards.
No legal action gets the masked logit. The optimizer trains every parameter, and the actor and critic share no
gradient.

There are three design differences, though, and one grows during training:

1. **v3.1's trunk output grows large, and it saturates both action heads.**
   - v3.1's trunk output is the 256-number "latent" that feeds every head. Its typical size (RMS) rises from 0.7 at
     step 0 to 6.3 at 30M. A2's stays between 1.5 and 1.9. (measured)
   - Both heads add a projection of the latent to each row's hidden layer before a tanh. A large latent pushes most
     tanh units into their flat region, and there they give every row of a decision the same value.
   - At 20M, about 7 of the shop head's 64 hidden units still tell one shop row from another. In A2 the number is
     14 to 24. For the hand head the numbers are 15-21 against A2's 32-41. (measured, seeds 1 and 2)
   - The gradient that reaches the per-row weights is 2.4 to 6 times smaller than in A2. (measured: mean tanh slope)
   - The two runs look alike up to about 3M steps and split between 3M and 10M. That is just before A2's win rate
     starts to climb (after 10M) while v3.1's stays flat. (measured for the head numbers and the curves; the link
     between them is inferred)
2. **The actor reads money, ante, boss and hand levels weakly.**
   - In A2, 11,520 mostly-zero menu numbers sit in the trunk's input. Their LayerNorm scales the remaining inputs up
     by about 3.4.
   - v3.1's trunk input is mostly pooled entity features, and its LayerNorm scales the plain keys (`global`, `v3`,
     `hand_summary`) down by about 1.2.
   - The result: `global` gives 23% of v3.1's first-layer signal against 64% to 81% in A2. (measured)
   - v3.1's shop head also gets the latent only. A2's shop head also reads the raw global vector, joker rows,
     consumable rows and offers directly. (code)
3. **The menus stay out of v3.1's trunk by design, and A2's trunk does use them.**
   - Zeroing the menus in A2's trunk input alone changes 29% to 37% of A2's greedy hand choices. (measured)
   - v3.1 still follows the menu scores more closely than A2. When some play clears the blind, v3.1 plays a scored
     clearing play 97% to 98% of the time, and A2 60% to 75%.
   - A2 often plays a superset of the clearing combo instead, the combo plus extra cards (18% to 30%). v3.1 almost
     never does (0.4% to 1.2%). (measured)
   - So v3.1's hand play does not lack menu use. It differs in style. Whether the extra-card plays matter is a question
     for the game-behaviour audit.

Ranked by how likely each is to explain the slow learning, see the final section.

## How to rerun

The job ran commit 50fa836c. `git diff 50fa836c HEAD -- scripts/ native/` is empty, so these probes read the code the
job ran. Python: `~/personal_projects/balatro_rl/.venvs/py-v31run/bin/python`, run from this folder, with
`AUDIT_SCRATCH` set to a scratch folder for the collected states (they are not committed).

| Script | What it does | Output |
|---|---|---|
| `common.py` | Shared helpers: the run's env stack (`kl_analysis/probe.py`), model paths, a step-0 model built as the trainer builds it, and the derived A2 observation of a hand_cap=32 state | |
| `collect.py KIND SEED STEPS` | 8 envs x 1,000 steps of each final's own sampled play on AUDIT deals (8,000 decisions each, s1 and s2), always on a hand_cap=32 env. A2 reads the derived hand_cap=8 obs | scratch `.npz` |
| `probe_config.py` | Parameter groups, optimizer coverage, init gains per Linear, actor/critic gradient isolation | `data/config.json` |
| `probe_align.py` | `hand_refs` against the live action table, row order, menu placement, the cards a play removes, and the derived A2 obs against a real hand_cap=8 env in lockstep | `data/align.json` |
| `probe_keys.py` | Center-key decoding of the keyed sets, padded rows, what `pack_card` holds in packs | `data/keys.json` |
| `probe_terms.py SEED` | Per phase: logit scale, legal actions at NEG, entropy; each head's terms and saturation; pooling; the trunk's input mix (step 0, 1M, 10M, final) | `data/terms_s1.json` |
| `probe_units.py SEED` | Hidden units per decision that still separate slots or rows, mean tanh slope, latent size (7 checkpoints) | `data/units_s{1,2}.json` |
| `probe_critic.py` | The critic's input mix | `data/critic.json` |
| `probe_drift.py` | How far each parameter moved from step 0 | `data/drift.json` |
| `probe_choice.py SEED` | Hand choices against the menu, both finals on both state sets; menu ablations | `data/choice_s{1,2}.json` |
| `probe_clear.py SEED` | What each final plays when a play clears the blind | `data/clear_s{1,2}.json` |

## 1. Information parity

What each actor reads, from the code and checked on live states (measured where marked):

| Information | A2 (`V3Policy`) | v3.1 (`V31Policy`) |
|---|---|---|
| `global` (235: phase, money, hands and discards left, ante, hand levels, vouchers, boss effects, tags, discard pile, best-hand scalars) | flattened into the trunk; also raw in the shop head context (`shop_head.py:134-141`) | trunk only (`v31_policy.py:135`) |
| `v3` (185: next and current boss, offered tags, unseen-deck enhancement counts, most-played hand) | trunk | trunk |
| `hand_summary` (61: best lower and upper score / need, per hand type, deck tallies) | trunk | trunk |
| `entity_counts` | trunk, raw | trunk, raw; also masks the pooling |
| hand cards | 8 rows flattened; slot head on 8 cards or fewer | up to 32 rows, set MLP pooled by sum, max and attention; hand head on any hand size |
| jokers (8 x 15, key in column 0, position in column 9) | flattened; key embedding (8) pooled in the shop context and critic | set MLP with a 32-wide key embedding, pooled |
| consumables (4 x 7) | flattened; raw in the shop context | set MLP with key embedding and slot position |
| shop_item (10 x 9) | flattened; offer pool in the shop context | set MLP with key embedding, pooled |
| pack_card (5 x 15) | flattened | pooled through the hand_card MLP |
| menus (5 x 2,304) | trunk (all 11,520), the 5-weight bias, slot head input | the 5-weight bias and hand head input, per slot only |
| shop rows (`shop_refs`) | shop head; critic sum and max | shop head (context: latent only); critic sum and max |
| `hand_refs` | not in the space | hand head only |

Checks on live states (measured, `data/align.json`, `data/keys.json`):

- Lockstep: 1,500 steps with the same random actions on a hand_cap=32 env and a hand_cap=8 env with the same deals.
  The derived A2 observation equals the real one in every key at every step, and the masks agree. 78 steps had more
  than 8 cards. So both policies were compared on identical information.
- `hand_refs` against the live table on 5,903 hand states: 2.34M play/discard rows, 0 mismatches. 0 legal plays or
  discards without a row. Hand row k carries position k in its column 12 (0 mismatches).
- 402 random plays and discards: the cards that left the hand are exactly the rows `hand_refs` names, every time.
- Menus sit only on play rows (`menu`, `menu_high`) and discard rows (`menu_discard*`). 98% of play rows have a zero
  menu by design: only the "structural" combos are scored (`hand_combos.structural_combos`), about 4 per state.
- Center keys: joker, consumable and shop_item column 0 decodes to whole ids (largest error 1.5e-5 x 299), so
  `round(x * 299)` picks the right embedding row. Padded entity rows are all zero.
- `pack_card` rows in the pack phase are 93-97% face-down rows (only "face down" and the position). Arcana, Celestial
  and Buffoon contents are not in `pack_card` for either policy. Both see them only through the shop rows.
  (measured; same for both, so no gap between them)

Nothing is dropped, mis-sliced or wrongly masked. **Severity: fine.**

## 2. Action logits

Code read: `v31_policy.py:233-262`. The hand head scores populated `hand_refs` rows in the hand phase as menu bias plus
head, in place of `action_net`. The shop head scores populated shop rows, and every other index gets NEG. Other
actions use `action_net(latent)` plus the menu bias.

Measured on 400 decisions per phase, s1, at step 0, 1M, 10M and final (`data/terms_s1.json`):

- No legal action ever has a logit at NEG, in any phase, for either policy. No legal play or discard lacks a row.
- At step 0, v3.1's hand logits are exactly the menu bias (spread 0.06). The shop logits are all 0 (uniform), as
  designed.
- At the final, legal logits are large in both policies but finite and comparable: hand range 35 (A2 27), shop 37
  (28), blind select 33 (19). Both can express sharp preferences (hand max probability 0.57 against 0.55).
- `shop_head.out.bias` stays exactly 0 in both. All legal shop actions are rows, so a shared constant cancels in the
  softmax. Fine.
- Menu weights at the final (low, high, hidden, discard_p, discard_ratio): v3.1 0.96, 0.90, 0.14, 0.82, 0.65; A2 0.41,
  0.38, 0.13, 0.33, 0.10.

**Severity: fine.**

## 3. Encoders, pooling and the heads

### Finding A: the latent grows and saturates both heads (design gap; measured)

`probe_units.py`: hand decisions with 8 cards or fewer (300 per checkpoint) and shop/pack decisions (400), s1. Seed 2
gives the same picture (`data/units_s2.json`).

A unit "separates" the rows of a decision when its tanh output varies across them (std above 0.05). The "tanh slope" is
1 - tanh² averaged over rows and units. It scales every gradient that reaches the per-row weights.

| step | v3.1 latent RMS | A2 latent RMS | v3.1 hand units / slope | A2 hand units / slope | v3.1 shop units / slope | A2 shop units / slope |
|---|---|---|---|---|---|---|
| 0 | 0.68 | 0.66 | 56 / 0.35 | 63 / 0.83 | 63 / 0.80 | 55 / 0.66 |
| 0.54M | 2.28 | 1.94 | 42 / 0.18 | 48 / 0.58 | 40 / 0.34 | 35 / 0.33 |
| 1M | 1.96 | 1.81 | 44 / 0.25 | 40 / 0.47 | 35 / 0.29 | 32 / 0.28 |
| 3M | 2.32 | 1.78 | 40 / 0.19 | 35 / 0.36 | 24 / 0.19 | 24 / 0.18 |
| 10M | 4.76 | 1.69 | 22 / 0.08 | 25 / 0.20 | 11 / 0.08 | 20 / 0.15 |
| 20M | 6.69 | 1.72 | 15 / 0.05 | 32 / 0.25 | 7 / 0.05 | 22 / 0.16 |
| 30M | 6.31 | 1.53 | 17 / 0.06 | 41 / 0.33 | 7 / 0.05 | 24 / 0.17 |

- **What:** the per-decision context term `ctx(latent)` reaches RMS 21 in the hand head and 15 in the shop head at
  the final. The per-row term is 3.1 and 0.8. In A2 the context term is 2.9 (slot head) and 3.8 (shop head).
  (`data/units_s1.json`)
- **Where:** `v31_policy.py:192-194` (`_score`, `tanh(inp(x) + ctx(latent)[b])`), `v31_policy.py:247` (hand head),
  and the trunk, `v3_policy.py:140-166`, which ends in SiLU with no normalisation before the heads. A2 has the same
  head layout and the same trunk code. Only its latent stays small.
- **Why it matters (inferred):** a saturated unit adds the same value to every row of a decision, so it cannot help
  choose between them. It also passes almost no gradient to the row features. By 10M, v3.1's shop head chooses
  between items with about half the units A2 has (11 against 20), and with half the gradient slope (0.08 against
  0.15). By 20M it is a third (7 against 22). That would make the shop learn which items are worth buying more slowly.
  The split begins between 3M and 10M. On the 200-game curve evaluations (`jobs/*/run/eval/curves`), v3.1 beat more
  blinds than A2 at 5M in two of three copies (13.1 and 13.3 against 9.2 to 10.8), and both won almost nothing up to
  10M. From 15M, A2 wins 10 to 36 games in 200 per copy while v3.1 wins 0 to 9. v3.1 s2 even beats more blinds than
  any A2 copy at the final (16.0) but wins 7 of 200: v3.1 falls short in the late antes, where the joker build bought
  in the shop decides the game. (curves measured; the link to the shop head inferred)
- **Why the latent grows:** not established. The width (256 against 128), the wider first layer and the large
  blind-select logits (|65| against |19|, `action_net` from the same latent) are candidates. (guess)
- The first trunk layer moved about as far from its start as A2's did (`data/drift.json`), so the growth sits in how
  the dense, informative 1,446-wide input drives it, not in one runaway weight. (inferred)

### Finding B: the hand head starts a third saturated (design gap; measured)

At step 0 the hand head's per-slot term has RMS 2.27 against 0.40 for A2's slot head. The term `enc` sums up to five
LayerNorm'd 64-wide card encodings (each of unit scale) through a default-initialised Linear, giving RMS 2.1 on its
own. The result is that 33% of the hand head's units are saturated before training (A2: 0.002%), and the mean slope is 0.35
against 0.83. (`data/terms_s1.json`, `data/units_s1.json`)
Where: `v31_policy.py:209-213, 244-247`. It slows the hand head's first updates on top of the zero-init effect that
`kl_analysis/README.md` measured. That gap closed by about 700k steps. **Likely a small, early effect.** (inferred)

### Finding C: attention pooling is a mean pool in practice (design gap, minor; measured)

The learned queries start at zero, as designed. At the final their norms are 0.19-0.68, and the attention weights stay
within 1-2% of uniform entropy in every set: the relative entropy is at least 0.98, and at least 0.98 at the 10th
percentile too. The attention pool therefore equals sum / count. The sum pool and `entity_counts` already carry
that. It costs little and loses nothing. (`data/terms_s1.json` "pooling")

### Other encoder checks (fine; measured or code)

- Padded rows reach no output. Fill-masking is used in `pool` (`v31_policy.py:94-102`). Padded rows are zero in the
  data, and the P1 tests cover changes to them.
- LayerNorm sits on each row's 64 features, never across the row axis (`v31_policy.py:89-91`).
- Key embeddings are N(0,1), 32 wide. The actor's moved 12% from their start (A2's 8-wide ones moved 31%). 26 of 300
  rows never moved in either run (keys never seen), which also confirms that the rebuilt step-0 model is the run's
  own init. (`data/drift.json`)
- Consumable slot position is an input (`v31_policy.py:129-131`). Few states hold a consumable (164 rows in 8,000
  decisions).

## 4. Trunk and critic inputs

### Finding D: the actor trunk reads the plain keys at a quarter of A2's scale (design gap; measured)

`probe_terms.trunk_mix` gives each input block's share of the first trunk layer's pre-activation, after LayerNorm:

| | LayerNorm input std | `global` | `hand_summary` | `v3` | pooled sets | menus |
|---|---|---|---|---|---|---|
| A2 actor, step 0 | 0.297 | 81% | 2.2% | 0.5% | (raw rows: 10%) | 1.0% |
| A2 actor, final | 0.297 | 64% | 5.2% | 0.6% | (raw rows: 27%) | 2.4% |
| v3.1 actor, step 0 | 1.38 | 33% | 0.6% | 0.4% | 64% | - |
| v3.1 actor, final | 1.16 | 23% | 2.1% | 0.2% | 74% | - |
| A2 critic, final | 1.02 | 74% | 8.2% | 1.7% | 13% | - |
| v3.1 critic, final | 1.06 | 71% | 3.1% | 0.3% | 25% | - |

- **What:** A2's actor LayerNorm divides by 0.297, because the 11,520 menu inputs are mostly zero, so every real
  feature enters its first layer 3.4 times larger. v3.1's divides by about 1.2. The `global` vector (money, ante,
  hands and discards left, hand levels, boss effects) enters v3.1's actor at about a quarter of A2's scale, and its
  share stayed low through training (33% to 23%).
- **Where:** `v31_policy.py:134-146` (trunk input), `v3_policy.py:140-145` (LayerNorm over the whole concatenation).
- **Why it matters (inferred):** Adam moves each weight by about the learning rate, so a feature 4 times smaller needs
  weights 4 times larger to have the same pull. That takes longer to learn. Both critics settled on the same mix (71%
  to 74% `global`), so the gap is on the actor side only.
- Together with the shop head's context (latent only; A2's also reads raw `global`, joker rows, consumable rows and
  the offer pool), money and ante reach v3.1's shop choices only through this weak path. (code + measured)

### Critic (fine; measured)

- The critic sees the same information as A2's critic: plain keys, pooled sets and pooled shop rows, with no menus in
  either.
- Gradient isolation on real decisions holds. The value loss reaches only `vf_features_extractor`,
  `mlp_extractor.value_net` and `value_net`. The log-probability reaches only actor modules. A2 is the same.
  (`data/config.json`)

## 5. Optimizer and init (fine; measured, `data/config.json`)

- One Adam group, lr 3e-4 at the start and 3e-5 at the final, eps 1e-5, betas (0.9, 0.999), as A2.
- All 84 parameters are in the optimizer once (A2: 34 of 34). None is frozen.
- Policy settings as loaded: `V31Policy`, net_arch [256, 256], SiLU, `share_features_extractor=False`,
  `ortho_init=True`. The manifest's `"activation": "tanh"` is a stale CLI default that the v3 policies override.
- SB3's orthogonal init reaches the same kinds of layer in both:
  - gain √2 on every set MLP Linear (actor and critic), the critic's `shop_row` and the trunk Linears;
  - gain 0.01 on `action_net`;
  - gain 1 on `value_net`.
- The heads are built after SB3's `_build`, so they keep PyTorch's default init in both policies, with the output
  layer at zero.
- 1,639,968 parameters against 2,157,188. The difference is mostly A2's 12,439-wide first trunk layer (1.6M).

## 6. Do the finals' hand choices track the menu? (measured, `data/choice_s{1,2}.json`, `data/clear_s{1,2}.json`)

Hand decisions with 8 cards or fewer and at least one scored legal play. About 2,600-3,100 per state set. Both finals
score the same states. "Menu" is `obs["menu"]`, the lower-bound score / chips needed, clipped to 3.

| s1 (s2) | v3.1 on own states | A2 on v3.1's states | v3.1 on A2's states | A2 on own states |
|---|---|---|---|---|
| greedy plays (vs discards) | 66% (75%) | 73% (79%) | 71% (74%) | 77% (77%) |
| greedy play is the top-menu play | 51% (56%) | 45% (45%) | 55% (52%) | 43% (43%) |
| regret of greedy plays (1 - menu / best) | 0.12 (0.14) | 0.30 (0.34) | 0.08 (0.16) | 0.34 (0.32) |
| can clear: plays a scored clearing combo | 98% (97%) | 75% (60%) | 97% (97%) | 67% (66%) |
| can clear: plays a superset of one | 0.4% (0.9%) | 18% (30%) | 0.4% (1.2%) | 25% (25%) |
| rank correlation of logit and menu | 0.70 (0.67) | 0.75 (0.68) | 0.66 (0.67) | 0.65 (0.68) |
| zero all menus: greedy changes | 72% (72%) | 80% (84%) | 75% (70%) | 84% (83%) |
| zero menus in A2's trunk only: greedy changes | | 29% (34%) | | 37% (34%) |

- v3.1 follows the menu scores at least as closely as A2. When it can clear the blind it nearly always plays the scored
  combo itself.
- A2 often plays a superset of that combo instead: the same scoring cards plus extras, which cycles cards out of the
  hand.
- A2's trunk uses the menus: zeroing them there alone changes a third of its hand choices.
- **Information gap (inferred):** a superset play has menu 0, because only structural combos are scored.
  - v3.1's hand head can recognise such a play only from the selected cards' rank and suit counts.
  - A2 has two more routes. Its trunk sees the scored combos by index, and its `action_net` has a weight row for each
    slot index.
  - Whether cycling cards this way is worth anything in win rate is for the game-behaviour audit.

## Findings ranked by how likely each is to explain the slow learning

| # | Finding | Where | Severity | Evidence |
|---|---|---|---|---|
| 1 | The latent grows to 4x A2's size (6.3 against 1.5) and saturates both heads' tanh layer. Only 7-9 of 64 shop-head units still separate items by 20M (A2 14-24). Only 15-21 hand-head units (A2 32-41) still separate slots. Gradient slope is 2.4-6x smaller. The split starts between 3M and 10M, just before A2's win rate climbs. | `v31_policy.py:192-194, 247`; trunk `v3_policy.py:140-166` | design gap | measured (s1, s2); link to the win-rate gap inferred |
| 2 | The actor trunk reads `global`, `v3` and `hand_summary` at about a quarter of A2's scale after LayerNorm (`global` 23% of the first-layer signal against 64%). The shop head context is the latent only, while A2's also reads raw global, jokers, consumables and offers. | `v31_policy.py:134-146`, `:260`; `shop_head.py:134-141` | design gap | measured; effect on learning speed inferred |
| 3 | No menu in the trunk. A2's trunk uses menus for a third of its hand choices, and A2 plays "scoring combo plus extra cards" 18-30% of the time, which v3.1 almost never does. v3.1 still follows menu scores more closely. | `v31_policy.py:25-27` (by design) | design gap | measured; value of the extra-card plays unknown |
| 4 | Hand head starts 33% saturated (summed card encodings, RMS 2.1). | `v31_policy.py:209-213, 244-247` | design gap, early only | measured |
| 5 | Zero-init hand head with no per-slot `action_net` term: almost no hand-play change in the first updates. This lag closed by about 700k steps (`kl_analysis`). | `v31_policy.py:254-256` | design gap, early only | measured earlier |
| 6 | Attention pooling stays uniform (a mean pool). | `v31_policy.py:94-102` | minor | measured |
| - | Observation, `hand_refs`, slicing, masking, NEG handling, optimizer, init, actor/critic isolation | | fine | measured |

## What this does and does not show

- It shows where v3.1's network differs from A2's in ways that change how fast it can learn, and that the obvious bugs
  are absent.
- It does not show that finding 1 or 2 caused the win-rate gap. That needs a run. The cheapest test is to put a
  LayerNorm, or a fixed scale, on the latent before the heads' `ctx` projections, then compare the 3M-10M head
  saturation and the learning curve against v3.1. A second test is to add the raw `global` vector to the shop head
  context, as A2 has it. (guess at which one matters more)
- Each state set is one final's own sampled play: 8 games side by side for 1,000 steps (8,000 decisions), on AUDIT
  deals, for seeds 1 and 2. Only the deals that reach the late antes contribute late-ante states, so those are a
  minority. This matters most for finding 1, whose effect is expected in the late-game shop. (guess)
