# shop01b pre-registration: the shop head also sees the offered items (FROZEN 2 Nov 2026)

Experiment: shop01's cloned shop never sold a joker, because at full joker slots the item it would sell for is in no
action row. Does giving the head the offered items let it copy shop C's swaps and reach C's level? Approved by the owner
2 Nov 2026 ("go with everything you recommend", campaign log row 2026-11-02T08:59:58Z). Design
`advisor/shop01_result.md` section 5, option 1. Campaign log `notes/decisions/shop01_campaign.tsv`. Simulator jackdaw
42404f6; comparisons only with `data/jackdaw_42404f6/` rows. To be frozen by a fresh Fable advisor under the owner's
standing instruction (29 Oct) after four changes (`advisor/shop01b_preregistration_review.md`), all applied; the sha256
and commit are in the campaign log's freeze row.

## Question and hypothesis
**Hypothesis:** shop01's recipe with the offered items added to the shop head's context plays its own shop within 1.0
blind of ft01_sK@1M + C (the bar shop01 straddled at -1.21, CI -1.54 to -0.88).
**Mechanism (shop01's failure analysis, verified in `advisor/shop01_result.md`):** with five jokers held, C buys by
swap_sell then swap_buy (0.74-0.83 sells per game); jackdaw drops the BuyCard row of an offered joker when there is no
slot, so in 7,526 held-out full-slot states only 25 rows carried the offer. The head saw the held jokers but not what a
sale would make room for; its SellJoker agreement was 0.002 and its board froze from Ante 3 (Ante-4 deaths 124/113/124
vs C's 69/74/72). The offer is in `obs["shop_item"]`; the head had no direct view of it (only through the frozen
trunk's latent, which ft01 never trained to use the offers).
**How it moves the win rate:** every one of C's won games is a swap-built board. A clone at C's level is the start shop02
(PPO on the shop) needs, and shop02 is the first experiment that could raise the win rate above C's.
**Ceiling, stated now:** as shop01: a perfect clone reaches C (about 11.1-11.3 blinds, wins on 2-4 panel seeds per copy).

## The recipe (one change from a named baseline)
- **Baseline:** shop01 (`notes/decisions/shop01_preregistration.md`, frozen sha256 4feb6fd7...915a8): ShopHeadPolicy
  on ft01_sK@1M, every ft01 parameter frozen, head trained by BC on C's labels.
- **The change:** `ShopHeadPolicy(offers=True)` (`scripts/shop_head.py`, `train_bc.py --offers`). Each valid row of
  `obs["shop_item"]` (count `entity_counts[:, 3]`: shop cards, vouchers, boosters; 9 jackdaw features: center key, set,
  log cost, affordable, has_slot, edition, eternal, perishable, rental) becomes tanh(Linear([key embedding, the other 8
  features])) of width 16; the head's context gains the sum and the max of these over the valid rows (zero with no
  offers). The key embedding is the head's existing 8-dim `key_emb`, shared with the action rows and held jokers. Head
  38,769 parameters (shop01 36,449). Nothing else changes: same trunk (ft01_sK@1M, frozen), same action rows, same
  phases, same masks. `offers=False` (the default) leaves every shop01 model scoring bit for bit as before
  (`tests/test_shop01b.py`, against logits saved before the change).
- **Labels:** shop01's recorded rounds 0-2 (`runs/shop01_labels_r0..r2`, 6,000 games, seeds 0-5999, 155,698 shop-phase
  decisions; they already hold `obs_shop_item`). No new collection.
- **BC:** shop01's frozen settings, unchanged, epoch chosen by validation NLL. The lane's command for seed K:
  `train_bc.py --data runs/shop01_labels_r0 runs/shop01_labels_r1 runs/shop01_labels_r2 --policy shop --offers --init
  runs/ft01_sK/ckpt/ppo_1000000_steps.zip --seed K --holdout 0.1 --epochs 60 --lr 3e-3 --batch 256 --val-frac 0.1
  --torch-threads 2 --out runs/shop01b_sK`. Same folders and seed draw the
  same held-out and validation games as shop01_sK (readout 2 checks this), so the offline numbers pair with shop01's.
- **Not in the recipe:** C's swap delta per offer as a feature (fallback 1), a composite swap action (fallback 2), class
  weighting, a new DAgger round, PPO.

## Evidence before the run
- Offer probe (`logs/shop01_offer_check_all.py`, exploratory, campaign log 2026-11-01T10:41:56Z): on 73,955 full-slot
  shop states of all label games, offers plus held-joker keys alone predict C's swap_sell at AUC 0.89 (linear).
- Embedding probe (`logs/shop01b/emb_probe.py`, exploratory, log row of 2 Nov): the planned pooling with a learned 8-dim
  key embedding reaches AUC 0.911 / 0.910 (fit even game seeds, score odd, and the reverse); 16 and 32 dims and
  concatenating the board into each offer are not better (0.875-0.901). These are dedicated binary classifiers trained on
  full-slot states only: an upper reference, not a measurement of the BC head.
- Baseline under the gate's exact definition (`logs/shop01b/baseline_gate.py`, `train_bc.evaluate_shop`): shop01_s1 on
  its held-out games: full-slot sell AUC 0.759 (7,526 states, 493 swap_sell), SellJoker agreement 0.002 (n 495),
  hard set 0.794, overall 0.921.
- BC smoke with `--offers` on the 300-game smoke folder (seeds 6000-6299): 26 s, 0.7 GB, trains and saves.
- Tests: `test_shop01b` 7, `test_shop01b_lanes` 2 passed; full suite at a383850: 198 passed, 1 failed in 11 min 47 s
  (`logs/shop01b/full_suite.log`). The failure was `test_shop01_tooling` registration: its filter `startswith("shop01")`
  now also matched the new shop01b rows; the filter became `"shop01_"` and the test passes. Code under test unchanged.

## Primary verdict (shop01's rule, unchanged)
Per seed K, `shop01b_sK` own shop (reevaluate greedy row, 300 panel seeds, offset 100000) minus `ft01_sK@1M+shopC`,
paired per panel seed; mean and 95% CI 1.96 sd (ddof 1) / sqrt(300). Copies-mean: the per-panel-seed mean of the three
differences, with its CI. Non-inferiority bar -1.0 (`logs/shop01_primary.py --run shop01b`):
- **REACHES C:** all three seeds present, every seed's mean above -1.0, and the copies-mean CI entirely above -1.0.
- **FAILS:** the copies-mean CI entirely below -1.0 (over the seeds present).
- Otherwise **NO MEASURED READING.** A stopped seed counts as not above -1.0 and is reported.

**Prediction (low confidence):** per seed -1.0 to 0.0, copies-mean -0.8 to -0.2, own-shop rows 10.0-11.2.

**Wins readout beside it:** panel seeds won per copy, paired with the same copy's + C row (new, lost). Prediction: each
copy re-wins more of its + C row's won seeds than the shop01 copy did (shop01: 0 of C's won seeds re-won; its one win,
seed 100281, was not one of C's).

## Gates (enforced by `scripts/shop01b_lanes.sh` through `scripts/shop01_gates.py`; a fired gate stops the unit)
- **G0b** (offline, after BC seed 1, on its held-out games, the saved epoch): fires if hard-set agreement < 0.40, or
  SellJoker agreement < 0.15, or full-slot sell AUC < 0.85. Full-slot sell AUC: on held-out states in the shop phase
  with five or more jokers held and a SellJoker row present, the rank AUC of the masked probability on SellJoker rows
  for C's label rule `swap_sell` (`train_bc.full_slot_sells`, `roc_auc`). Shared with the probes: the states, the
  label and the rank AUC with tied ranks averaged. Not shared: the score; here it is the BC head's masked probability on
  SellJoker rows, as for the shop01 baseline 0.759, while the probes' 0.91 came from dedicated classifiers. Why these
  bars: the shop01 values are 0.759 and 0.002; a head below 0.85 or one that almost never argmaxes a sale would replay
  shop01 in the greedy panel, so the gate checks agreement as well as AUC. SellJoker agreement is roughly (share of C's
  sell states where a SellJoker row is the argmax) times (right-joker rate, 0.69 for shop01): 0.15 means selling in
  about a fifth of C's sell states. With 493 positives and 7,033 negatives the AUC's standard error is about 0.010, so a
  0.90 bar against a different scorer's 0.91 would fire on noise; 0.85 is about 9 standard errors above the baseline.
  This overrides on purpose the design source's sentence "if the offer rows lift AUC only to about 0.85, move to
  option 2". **Between 0.85 and 0.90 the panels run** (cheap, about 30 min per
  seed) and the AUC is reported against the prediction. If G0b fires: no panel; advisor round; next is fallback 1 (C's
  swap delta per offered joker recorded as a feature, a new collection), the owner's call.
- **G2** after each seed's panels: `shop01b_sK + C` differs from the recorded `ft01_sK@1M+shopC` on any panel seed
  (blinds, steps, jokers at end) -> stop. The head now reads a new observation key; this is the check that the phase
  switch still holds.
- **G1** seed 1 own-shop mean below 8.0 -> stop before seeds 2 and 3; advisor round.

## Secondary readouts (`logs/shop01_readouts.py --run shop01b`; predictions)
1. Held-out agreement of each final clone, per label type, and the full-slot sell AUC: AUC 0.87-0.93; SellJoker
   0.3-0.6 (C's swap test is a forward simulation the head approximates from identities); hard set >= 0.79 (shop01 0.790-0.794); BuyCard,
   Reroll, NextRound within 0.03 of shop01_sK's.
2. (Replaces shop01's DAgger readout, which no longer measures anything here: these labels corrected shop01's students,
   not this one.) shop01_sK's head on shop01b_sK's held-out games: held-out sets identical (yes predicted), SellJoker
   and AUC side by side.
3. Own-shop decisions per game (arm A events) vs + C: SellJoker 0.3-0.9 per game (C 0.74-0.83; shop01 0.00); BuyCard
   4.0-5.5; Reroll per shop visit <= 1.2.
4. Deaths by ante, own shop vs + C: Ante-4 deaths within 25 of + C's (shop01: +39 to +55), read from the printed
   deaths-by-ante counts. The script's yes/no flag ("Antes 1-4 within 15") is shop01's rule, not this readout's.
5. Hand-play identity: gate G2.
6. Dead ends in the own-shop panels: 0.
7. Panel speed: own-shop games 2-3 s per game per worker.
8. Fading-joker share (Popcorn + Ice Cream) within 3 points of + C's.
9. shop01b_sK own shop minus shop01_sK own shop, paired per panel seed (the offers' effect, same data and seed):
   +0.3 to +1.2 per seed.

## Cost (measured on this box)
BC per seed about 10 min (shop01's final BCs 10 min each; the offer encoder adds 2,320 parameters; the smoke ran in
26 s), plain row 4 min, arms A and C 13 min at 6 workers: about 30 min per seed, **about 1.5 h** for the unit, readouts
a few minutes. Memory: BC up to about 3.5 GB (shop01's final BC), panels 6 workers. Nothing else runs on the box.

## Schedule
Heartbeat armed (T3 schedule_task, about 2 h, bound to this thread) before the unit launches; then
`systemd-run --user --unit=shop01b-lanes --same-dir scripts/shop01b_lanes.sh`. Advisor round after G0b, after the
verdict; notebook entry 40, README row and results page with the verdict.

## Known limits, stated now
- No DAgger round of its own: rounds 1-2 were played by shop01's students, which never sold. A clone that sells reaches
  post-swap states only round 0 (C acting) covers. If the clone drifts there, a round 3 played by shop01b_s1 is the
  next step, the owner's call.
- The head sees identity, price and set of each offer, not C's valuation; C's swap test simulates hands on the current
  board, so some swaps stay unpredictable (the AUC ceiling in the probes, about 0.91).
- The clone cannot exceed C; one hand player (ft01_s1) generated all labels; hand play is frozen (shop01's limits).
