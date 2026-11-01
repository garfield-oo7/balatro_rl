# C3 v1 pre-registration (shop01 stage 1), FROZEN 1 Nov 2026

Experiment: does a teacher shop that also builds the deck (C3 v1) beat shop C with the same hand play? Its answer picks
the teacher that shop01 clones (`notes/decisions/shop01_plan.md`, approved by the owner 1 Nov 2026). Campaign log
`notes/decisions/shop01_campaign.tsv`. Simulator jackdaw 42404f6; comparisons only with `data/jackdaw_42404f6/` rows.

## Question and hypothesis
Owner's idea (design_ideas.md, e96b5c5 / e6024e1): spend money modifying the deck. **Hypothesis:** C3 v1, with
ft01_s1@1M's hand play, scores more blinds than C and wins seeds C does not, because Tarots that enhance or trim the
deck raise the score of the hands dealt. How it moves the win rate: every win with C so far falls on 5 panel seeds
(facts section 13); a shop that converts new seeds raises the ceiling a clone of it can reach.

## The recipe (one change from a named baseline)
- **Baseline:** shop C (`scripted_shop` arm C, frozen thresholds) with ft01_s1@1M hand play: recorded row
  `ft01_s1@1M+shopC` (11.06 blinds, CI half-width 0.57; wins on seeds 100079, 100230, 100276, 100279).
- **The change:** arm C3 = C plus rule 4b and Tarot picks (code at commit feb2aad):
  - 4b, after C's buys, swaps and Buffoon packs, before the reroll: open an Arcana pack if
    `deck_value.DeckValuation.arcana_estimate` / pack cost >= `buy_bar` (0.01, C's) and the money allows (reserve 0,
    as C). The estimate never looks inside the pack: every Tarot in jackdaw's pool is valued on targets from a hand dealt
    at random from the card pool, expected best `choose` of `extra` uniform draws.
  - inside an Arcana pack: the Tarot and target (up to 4 candidates per Tarot from the dealt hand: highest-nominal,
    lowest-nominal, two random) with the best deck value above 0; otherwise SkipPack.
  - deck value = P(an affected card is dealt) x mean paired gain over 32 hands conditioned on dealing one, / next boss
    target (score only; Blue Seal, Gold, Lucky's $20 and round-end effects not counted).
- Tarot picks fire inside every Arcana pack C3 finds itself in, including tag-awarded packs the hand player opened,
  where C skips.
- Not in v1 (amendment 1, log row before any C3 code): Standard packs (stage 0: their values matched the plain-card
  null), targetless shop Tarots (worth 0 under a score-only test, the rule could never fire), Tarots that need targets
  bought in the shop (no hand there), fading/growing joker corrections (C2s: no difference), money rules.
- Thresholds: none new. `buy_bar` is C's. Nothing is tuned on panel seeds.

## Evidence before the panel
- Prerequisite, logged before the panel: arm C replayed on the 300 panel seeds with ft01_s1@1M reproduces the recorded
  `ft01_s1@1M+shopC` row game for game (blinds, steps, jokers_at_end, 300 of 300). `git diff 6d09e6a HEAD` shows no
  change to C's path; this replay is the check.
- Stage 0 (`data/shop01/precheck_summary.json`): pack value per dollar p90 0.019 >= 0.01, gate passed; enhancing
  Tarots exactly paired (Magician above the bar on 47% of offers, Hierophant 28%, Empress 24%), Standard packs noise;
  jokers 4-10x deck options per dollar.
- Tests (`tests/test_c3_teacher.py`, 5 passed): C3 with additions off = C game for game; guarded C3 games legal and leave
  the live game unchanged (game objects, rng, card id counter); conditional estimate within 4 standard errors of a
  1,024-hand plain estimate.
- Pilot, 30 pilot seeds (offset 200000; firing rates): Arcana packs 0.97 per game, Tarot picks 0.97, joker buys 3.60
  (C 3.90), 30 s per game. Pilot blinds 11.37 vs C 11.53 (not used for any choice).

## Primary verdict (seed 1)
`ft01_s1@1M + C3` on the 300-seed panel (offset 100000, greedy), paired per panel seed against the recorded
`ft01_s1@1M+shopC` row. Difference per seed d_i = blinds(C3) - blinds(C); mean and 95% CI 1.96 sd / sqrt(300).
- **C3 BETTER on seed 1:** mean d >= +0.5 and CI lower end > 0.
- **C3 WORSE:** CI upper end < 0.
- **BELOW THE BAR:** CI lower end > 0 and mean d < +0.5 (a measured gain too small to change the teacher; C stays).
- Otherwise **NO MEASURED DIFFERENCE** (C stays). CI: 1.96 x sample sd (ddof 1) / sqrt(300).
- **Confirmation (only if BETTER on seed 1):** the same panel with ft01_s2@1M and ft01_s3@1M against their + C rows.
  shop01's teacher becomes C3 only if the per-panel-seed mean of the seed-2 and seed-3 differences has its 95% CI above
  zero (owner decision, 1 Nov 2026, on the reviewer's recommendation: seed 1 was selected on the same statistic, so it
  does not enter the decision). Otherwise the teacher is C. The copies-mean over all three seeds is reported beside it.
  The recipe-level bar is > 0, not +0.5, on purpose: seed 1 carries the effect-size bar, seeds 2-3 check it is not one
  copy's luck.

**Prediction (low confidence):** d between -0.5 and +0.5 on seed 1 (no measured difference is the likeliest reading).
Reasons: the pilot gave -0.16 on 30 seeds; a single enhanced card is dealt in about 15% of hands; C3 spends about 0.3
fewer jokers per game. A BETTER would need the deck changes to compound over a run.
Power: pilot paired sd 3.30 (30 seeds) implies a panel half-width of about 0.37: a true +0.5 meets the bar about half
the time, +0.75 about 80% of the time. 20 of 30 pilot games ended on identical blinds; any effect comes from the games
where a pack changes the run. A pass is therefore evidence of a real gain; a miss is not evidence of none.

## Wins readout (its own bar, reported beside the primary)
Seeds won by C3 that C lost, and seeds C won that C3 lost, listed. "C3 wins new seeds" needs at least 5 new seeds and
none of C's four lost (sign test 0.5^5 = 0.03). A wins bar met without the blinds bar goes to a fresh advisor. Every
seed any C arm ever won is listed beside it (100079, 100230, 100276, 100279, 100093, 100292, 100257, 100095, 100091, 100108).
Prediction: 0 to 2 new seeds.

## Mechanism readouts, each with its prediction
1. Arcana packs opened and Tarots picked per game: 0.7 to 1.3 (pilot 0.97).
2. Tarots picked by key (from events): Magician, Hierophant, Empress and World among the top five.
3. Joker buys per game: 0.1 to 0.6 below C's.
4. Money entering Ante 1-4 shops: within $2 of C's.
5. Gated jokers (Steel Joker, Glass Joker, Lucky Cat, Stone Joker): bought at least once (events.csv); offers are not
   recorded. No prediction (only Chariot, Justice, Magician, Tower unlock them; C3 values them by the one-hand test).
6. Jokers held at death: within 0.5 of C's.
7. Enhanced cards in the card pool at the end of the game: mean 1 or more (`play_seed` row field, C3 rows only, so
   recorded C rows are unchanged).
8. Steel cards held vs played in the hand player's plays (`play_seed` row fields, C3 rows only): no prediction (ft01
   never trained on Steel cards).
9. Seconds per game: 25-35.
10. Shop visit number at the first Arcana pack opened, per game (each shop follows a beaten blind), so a late effect is
    not read as an early one. No prediction.

## What a negative result does and does not mean
NO MEASURED DIFFERENCE or WORSE means "C's one-hand test applied to Arcana Tarots, with ft01's hand play, does not
help". It does not mean deck building cannot help: the test cannot see the X-mult jokers a deck change unlocks, and
ft01 never trained on an enhanced deck. The write-up says so and lists the next candidates (Standard packs with a
lower-noise addition test, a deck-plan teacher, PPO on the learned shop).

## Stop rules and monitoring
- Any illegal action (play_seed asserts) or a dead end: stop the panel, diagnose.
- Panel wall time above 2x the estimate (about 50 min at 6 workers): look, do not stop.
- A game missing from the C3 row (worker crash, exception in `_decide_tarot`) stops the verdict until it is diagnosed and
  re-run; seeds are never dropped.
- The panel runs as a systemd unit with `--out` (resumes per game), alone on the box (6 workers).

## Commands
```
.balatro/bin/python scripts/scripted_shop.py --run ft01@1M --models ft01_s1@1M --arms C3 --record \
    --entry "entry 38" --out runs/shop01_c3_s1_panel --workers 6 --chunks 6
.balatro/bin/python logs/shop01_c3_primary.py        # the frozen rule, paired against ft01_s1@1M+shopC (to write)
```
Confirmation (only if BETTER): the same with `--models ft01_s2@1M ft01_s3@1M` and `--out runs/shop01_c3_s23_panel`.

## Cost
Seed-1 panel about 25 min at 6 workers with `--chunks 6` (pilot 30 s per game; without chunks one (model, arm) job runs
on one worker, about 2.5 h; `--chunks` gives identical rows, tests/test_scripted_shop.py); confirmation about 50 min. `logs/shop01_c3_primary.py`
and the end-of-game deck readouts (7, 8, 10) are committed before the panel starts; the commit is named in the freeze
log row.
