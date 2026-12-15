# v3.1: one-page hypothesis (15 Dec 2026, written before launch)

Track: exploratory (`ADVICE.md` section 7: a one-page hypothesis before launch, the shared `scripts/v3_eval.py`
readout after). This is Ablation B of `ADVICE.md` (line 114), with A2 as the twin. Council at every step (owner,
15 Dec: Astra 6.3 + Neon). Owner pre-approved the launch once the checks pass (15 Dec).

## Question

A2 (v3.0's network with gamma 0.99, GAE lambda 0.95) won 13.6% of V3_DEV games (408 of 3,000) and was still rising
at 30M steps. Its network flattens every observation key, including 11,520 menu numbers, into one MLP; it reads at
most 8 hand cards, and above 8 cards its play/discard slots lose their meaning (the slot head turns off). Does an
entity network (each card, joker, consumable, shop item and pack card encoded by a shared small network, then pooled)
with hand support up to 16 cards win more than A2 under the same recipe?

An **entity network** treats the game as sets of objects. The same small network reads every joker, so what it learns
about one joker in slot 2 also applies in slot 5, and adding a joker adds one more row rather than new weights.

## The one change (a bundle: architecture plus hand support)

Recipe `V31` in `tests/test_v3_trainer.py` = `ABLATION_A2` plus `--policy v31 --hand-cap 16`, run name `v3_1_sK`
(`build_plan.md` sections 2-4). Everything else is A2's: v3 reward, gamma 0.99, lambda 0.95, lr 3e-4 to 3e-5, entropy
0.03 to 0.005 over 30M steps, 8 envs x 1,024 steps, batch 2,048, 5 epochs, AO1 from step 0, visit cap 30, seeds 1-3
(the same deal streams). Launch settings outside the recipe: no `--stop-at` (owner, 14 Dec), thread counts from the
lane smoke, `--keep-ckpt 2 --keep-ckpt-at 500000`.

The comparison measures the bundle. It cannot separate the network from the hand support, and hand states above 8
cards were 0.5% of A2's hand decisions, so most of any difference will come from the network.

## How it is read (fixed before launch)

Deals: V3_DEV, 1,000 deals per copy, greedy, arm V3AO1, as for v3.0, A and A2. Copies paired with their A2 twin by
training seed. Primary number: pooled wins out of 3,000. The first row from the top that matches is the reading.

| v3.1 pooled wins (of 3,000) | And | Reading | Next |
|---|---|---|---|
| 498 or more (16.6%, A2 + 3 points) | at least 2 of 3 copies above their A2 twin, and no copy collapsed | The entity network helps | v3.1 becomes the base for v3.2 and the January confirmatory recipe |
| 378 to 497 (12.6% to 16.5%) | | Level with A2 within noise | the owner chooses (cheaper network wins on speed; curves may still separate later) |
| 377 or fewer (12.6% minus) | at most 1 of 3 copies above its A2 twin | The entity network is worse at 30M | keep A2's network; diagnose (learning curves, entropy, critic explained variance by phase) |
| anything else | | Inconclusive | the owner decides, with the secondary readouts |

A copy **collapses** if it wins fewer than 63 of its 1,000 games (half of A2's weakest copy, 126).

**Strength.** Directional, not a test (`ADVICE.md` exploratory rule: keep a change at +2 to 3 points with 2 of 3
copies higher). A2's copies won 12.6%, 14.9% and 13.3%; across three copies the standard error of a difference of
means is about 1.5-2.5 points. The readout reports per twin and pooled wins, the deal-clustered 95% interval for these
models, the paired t over the three twin differences, and the spread across copies.

Secondary readouts: Boss clears per ante; top Boss ante; skips per game and tags taken; mechanics per game (Arcana and
other packs, Tarot BuyAndUse / UseConsumable / PickPackCard, vouchers); hand decisions with more than 8 and more than 16
cards and `hand/ref_overflow`; the learning curve at 5, 10, 15, 20, 25 and 30M on the first 200 V3_DEV deals beside
A2's curve (diagnostic only); training speed and peak memory.

## Confounds (recorded, not removed)

- **Same seeds, different networks:** a training seed fixes the deal stream, not matched initial weights.
- **Deal streams vs schedules:** episode lengths differ, so a deal meets a different schedule point than in A2.
- **Code and engine:** current branch plus the `hand_cap` option; the native module is rebuilt (sha256 in the launch
  log). `hand_cap=8` keeps v3 byte for byte (H3), so A2's saved results stand under their own provenance.
- **Restarts:** any guard stop or crash resume is logged with its step; A2 had one restart per copy.
- **Speed:** a slower network sees the same 30M steps over more wall time; the result is per step, not per hour.
