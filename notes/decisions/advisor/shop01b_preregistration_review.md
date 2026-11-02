# shop01b pre-registration: freeze review (fresh Fable advisor, 2 Nov 2026)

Reviewed at commit a383850: `notes/decisions/shop01b_preregistration.md` (draft), the shop01 pre-registration it
modifies (sha256 4feb6fd7...915a8 confirmed), `advisor/shop01_result.md` section 5, the campaign log's last 12 rows,
`git diff 78b11e1 a383850`, the probe scripts and logs under `logs/shop01b/` and `logs/shop01_offer_check_all.py`.
Read-only; the two new test files were run once (9 passed, 15 s, 2 threads). The advisor tool was consulted on the
draft verdict; its three additions (readout 4, `model_set`, the AUC scorer wording) were checked against the code
before being used here.

## Verdict: FREEZE AFTER 4 CHANGES

Conditional on the full pytest suite finishing and passing. At review time it was at 72% with **one failure shown**
(`logs/shop01b/full_suite.log`, the 139th test; its name prints when the run ends). The freeze waits until that
failure is identified: if it is in shop01b's blast radius (shop head, train_bc, gates, lanes, reevaluate,
scripted_shop registration) it must be fixed and the suite rerun; if it is unrelated and pre-existing (the test is
untouched by the diff and fails at 78b11e1 too), record it in the campaign log
with the failing test's name and freeze. Either way the "[FILL]" slot states the count, the failing test and the
reason.

## Required changes

1. **Readout 4 does not match the script.** The draft predicts "Ante-4 deaths within 25 of C's". `logs/shop01_readouts.py`
   line 131 prints a yes/no for shop01's rule, "Antes 1-4 within 15", whatever `--run` says. Two bars for one readout is
   a free choice after the fact. Fix (either): (a) in the draft, readout 4: "read from the printed deaths-by-ante
   counts: Ante-4 deaths within 25 of + C's; the script's yes/no flag is shop01's rule (Antes 1-4 within 15) and is
   not this readout's verdict"; or (b) make the flag follow `--run` (shop01b: Ante 4 only, bar 25) and add one line
   to `tests/test_shop01b_lanes.py`. (a) is enough and needs no code.
2. **The full-slot sell AUC is not "the probe's definition"; say what is shared.** Shared with the probes: the state
   set (shop phase, five or more jokers, a SellJoker row present; `test_full_slot_states_are_the_probe_s`), the label
   rule `swap_sell`, and the rank AUC with mean ranks for ties (`test_roc_auc_matches_the_probe_s_with_ties`). Not
   shared: the score. The probes score a dedicated binary classifier trained on full-slot states only; the gate scores
   the BC head's masked softmax mass on the SellJoker rows, trained by multi-class cross-entropy on every shop
   decision. The baseline 0.759 is under the gate's scorer (`baseline_gate.py` calls `evaluate_shop`), so gate against
   baseline is clean; the 0.91 "ceiling" is a different scorer, and readout 1's prediction 0.87-0.93 assumes the head
   matches it, which nothing has measured yet. Fix, in G0b and the Evidence section: "the probe's states and label; the
   score is the head's masked probability on SellJoker rows, as for the baseline 0.759. The probes' 0.91 is a dedicated
   classifier's, an upper reference, not a measurement of this head." Also state that the design source's sentence
   "if the offer rows lift AUC only to about 0.85, move to option 2" is overridden on purpose: between 0.85 and 0.90
   the panels run (30 min per seed). The reason is sound and should be written down: with 493 positives and 7,033
   negatives the AUC's standard error is about 0.010 (Hanley-McNeil at 0.85-0.91), so a bar of 0.90 against a 0.91
   reference of a different scorer would fire on noise, while 0.85 sits about 9 standard errors above the baseline.
3. **The BC command line.** The draft's recipe omits `--torch-threads 2` and the `--data r0 r1 r2 --out` arguments the
   lane passes (dry run: `train_bc.py --data runs/shop01_labels_r0 runs/shop01_labels_r1 runs/shop01_labels_r2
   --policy shop --offers --init runs/ft01_s1/ckpt/ppo_1000000_steps.zip --seed 1 --holdout 0.1 --epochs 60 --lr 3e-3
   --batch 256 --val-frac 0.1 --torch-threads 2 --out runs/shop01b_s1`). Write the lane's command in full, so "the
   lane runs exactly the stated commands" is checkable from the document alone.
4. **Fill the "full suite: [FILL]" slot with the actual count and time**, then freeze (sha256 and commit in the log
   row). A failure anywhere in the suite blocks the freeze until it is understood.

## Optional suggestions

- Give the SellJoker bar a reading: agreement is (share of C's sell states where the argmax is a SellJoker row) times
  (right-joker rate, 0.69 for shop01 when it did sell), so 0.15 means selling in roughly a fifth of C's sell states.
  Makes the bar interpretable when it is read against the result.
- Mechanism paragraph: "the head did not read `obs["shop_item"]`" is slightly too strong. The frozen trunk's extractor
  keeps every key but `shop_actions`, so the latent in the head's context did carry the offers, through a trunk ft01
  never trained to use them. "The head had no direct view of the offers" is exact.
- Readout 2b (`same_heldout`) formats `h['full_slot']['auc']` with `:.3f`; it is `None` when a class is empty. It
  cannot be empty on 600 held-out games (shop01 had 493 sells), so this is a robustness note, not a risk.
- The G0b wording "a head below 0.85 or one that almost never argmaxes a sale would replay shop01 in the panel" is
  the right justification for gating on agreement as well as AUC: the panels are greedy, so AUC alone does not say
  whether a sale is ever chosen.

## Claims checked

- **One change.** `git diff 78b11e1 a383850` on `scripts/shop_head.py`: `offers: bool = False` kwarg; context width
  grows by `2 * OFFER` (32) only when `offers`; `shop_offer = Linear(EMB + 9 - 1, 16)`; `HEAD_MODULES` gains
  `shop_offer` behind `hasattr`; `build_from(offers=)` adds `offers: True` to `policy_kwargs` only when asked. Nothing
  else in the head, trunk, masks or phases changes. Parameter count 36,449 + 2,320 (32 x 64 in `shop_ctx` plus
  16 x 16 + 16 in `shop_offer`) = 38,769, matches `/tmp/shop01b_smoke_bc/bc_log.json` and shop01_s1's `bc_log.json`.
- **Pooling.** `offer_pool`: key from column 0 times `n_keys` (299 = jackdaw `NUM_CENTER_KEYS`; jackdaw divides
  the key id by the same number; the probe used 299), features `it[..., 1:]` (8 columns: set, log cost, affordable,
  has_slot, edition, eternal, perishable, rental, per jackdaw `encode_shop_item`), valid rows from
  `entity_counts[:, 3]` (jackdaw `_ENTITY_INFO` order: hand_card, joker, consumable, **shop_item** (10 rows, 9
  features), pack_card), sum masked, max filled with -2 below tanh's range and zeroed when the count is 0. Tested:
  padding rows change nothing, a valid row's cost changes the logits, zero offers give finite logits and a zero
  pool (`test_offers_read_the_valid_rows_only_and_round_trip`). Save and load keeps `offers=True`.
- **Default off is bit-identical.** `test_shop01_s1_scores_the_recorded_decisions_exactly_as_before_the_change`:
  `th.equal` against logits saved before the change on 400 recorded decisions (`tests/fixtures/shop01b_oracle.npz`,
  `logs/shop01b/oracle_snapshot.py`). `test_offers_keep_the_base_policy_outside_the_shop_bit_for_bit` for the
  outside-shop distribution with offers on. Both passed here.
- **Lane runs the stated steps.** `scripts/shop01b_lanes.sh` against `shop01_lanes.sh` (names substituted): the
  label steps are gone (folders checked for `.done`; all three present, 1 Nov), the BC call is shop01's plus
  `--offers`, the panel calls are shop01's with `--run shop01b` and `entry 40`, gate order G0b, G2, G1, then seeds
  2-3 with G2 each, primary and readouts with `--run shop01b` to `data/shop01b/`. `scripted_shop.model_set("shop01b")`
  returns the three `shop01b_sK` entries; `recipe_flags("shop01b_sK")` and `reevaluate.select_rows` resolve
  (`test_registration`). No stale `runs/shop01b*` or `data/shop01b` on the box, so no step is skipped by accident.
- **Gate G0b.** `shop01_gates.g0b` reads `final_heldout` of the saved epoch (the validation-NLL epoch), fires on
  hard < 0.40, SellJoker < 0.15 or AUC < 0.85, or on any missing value; the lane test fires it at 0.849, 0.149, 0.39
  and passes it at the bars exactly. Seeds 2 and 3 are not gated by G0b (their numbers appear in readout 1), as the
  draft says. Baseline numbers 0.759 (7,526 states, 493 swap_sell), 0.002 (n 495), 0.794, 0.921 match
  `logs/shop01b/baseline_gate_s1.log` and shop01_s1's `bc_log.json`.
- **Same held-out games as shop01_sK.** `train_shop` draws held-out and validation seeds from
  `np.random.default_rng(args.seed)` over the sorted game seeds before any model-dependent step; same folders, same
  seed, same sets. shop01's three logs each hold 597 held-out seeds. Readout 2b reports the equality explicitly.
- **Primary rule.** `logs/shop01_primary.py --run shop01b` substitutes the agent name only; bar -1.0, pairing,
  CI formula and the stopped-seed rule unchanged. Readout 9 (`versus_shop01`) pairs `shop01b_sK` with `shop01_sK`
  greedy rows, which exist. Predictions cohere: per seed -1.0 to 0.0 against shop01's -1.23 / -1.41 / -0.99 gives
  readout 9 roughly 0 to +1.4, which contains the predicted +0.3 to +1.2; own-shop 10.0-11.2 against + C 11.06-11.29.
- **Probes.** `emb_probe.log`: D 8 linear 0.911 / 0.910, others 0.875-0.909, as quoted. `shop01_offer_check_all`:
  73,955 states, 4,718 sells, linear 0.891 / 0.888. Both are even/odd game-seed splits over all 6,000 label games
  (about 37,000 scoring states), not the 7,526-state held-out set the gate uses.
- **Cost.** shop01's final BCs: 601.8 / 595.2 / 601.6 s, 3.5 GB, best epochs 57 / 45 / 50. The smoke with
  `--offers` chose epoch 15 and took 26 s. "About 10 min per seed, 1.5 h for the unit" holds.
- **Owner approval.** Campaign log 2026-11-02T08:59:58Z quotes "go with everything you recommend" and lists shop01b
  with an offline gate first and the two fallbacks, as the draft states.
