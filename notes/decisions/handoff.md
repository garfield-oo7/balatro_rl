# Handoff (written 1 Nov 2026, about 13:45 SGT, by the first shop01 thread; mid-experiment, context grew long)

Follow `notes/campaign_protocol.md`. Experiment: **shop01**. Campaign log `notes/decisions/shop01_campaign.tsv` (read
its last 30 rows). Owner-approved plan: `notes/decisions/shop01_plan.md` (approved 1 Nov ~12:00 SGT with every
recommendation, log row "OWNER DECISION ... sure go ahead"). Facts: `notes/decisions/shop01_facts.md` (sections 1-13).

## Where the experiment stands
- **Stage 0 (deck pre-check): done.** Gate passed (pack value per dollar p90 0.019 vs bar 0.01) on enhancing Tarots;
  Standard packs were noise. `scripts/deck_precheck.py`, `data/shop01/precheck_summary.json`.
- **Stage 1 (C3 teacher vs C): done.** Frozen pre-registration `notes/decisions/c3_preregistration.md` (sha256
  e421580e..., commit 9757652). Verdict **NO MEASURED DIFFERENCE**: ft01_s1@1M + C3 11.24 vs + C 11.06, +0.18 +/- 0.27,
  same four win seeds (100079, 100230, 100276, 100279). **shop01's teacher is shop C.** Notebook entry 38, README row,
  results page rebuilt (commit 485796e). Advisor round done and checked (`advisor/c3_result_and_stage2.md`).
- **Stage 2 (shop01: the network clones shop C): not started.** Nothing of P1-P6 is built. Next steps below.

## Heartbeat
The first thread's heartbeat (`scheduled-task:command:mcp:87c5f16c-bd51-4a69-9914-5e9233b7963a:schedule-task:shop01-heartbeat-2026-11-01`)
is **deleted** at this handoff: it woke only that thread. Arm a new one (bound to your thread, about 2 h) before the
first long unit (protocol step 3).

## What is running
Nothing (only `balatro-site`). Box idle.

## Next steps, in order (stage 2 with teacher C)
Design: `advisor/shop01_plan.md` sections B-C, as amended by the campaign log and by `advisor/c3_result_and_stage2.md`
section 3 (read both). In short:
1. Tooling, test-first, in this order: P1 `ShopActionsWrapper` (new obs key `shop_actions` (32, F): per action index
   its type, cost, affordability, target item's features with pack jokers encoded by `encode_joker` (today they read as
   face-down cards), target center-key id for an embedding; every existing obs key bit-identical so ft01 loads;
   overflow counted per phase; with C, tables seen max 20) -> P2 `ShopHeadPolicy(SlotHeadPolicy)` (features extractor
   leaves `shop_actions` out so every ft01 parameter copies 1:1; per-row head replaces the logits only in shop and
   pack_opening (`obs["global"][3]` / `[4]`); identity test: outside those phases the distribution equals ft01's bit for
   bit) -> P4 label recorder (student acts everywhere, C labels every shop/pack decision and acts with probability beta;
   C shadows every action via `record_action`, the smoke's loop in `logs/shop01_label_smoke.py`; record C's rule
   string and per-item values) -> P3 `train_bc.py` flags (`--init`, train only the shop head, loss on shop rows only,
   `--policy shop`; defaults off so earlier runs stay bit-identical) -> P5 registration (`RECIPE_FLAGS["shop01"]`,
   `reevaluate` rows `shop01_sK`) -> P6 `scripts/shop01_lanes.sh` (whole pipeline as one resumable systemd unit; gates
   G0 / G1 / G2 written as `runs/shop01_gate_<name>.fired` files that stop it; trail review ft01 flag 5).
   No deck tally feature and no card-target scoring (teacher is C).
2. 300-game round-0 smoke to fix epochs and learning rate (keep-best off), then the stage-2 pre-registration draft;
   a FRESH Fable advisor reviews and freezes it (standing instruction); log sha256 and commit.
3. Arm the heartbeat; launch the pipeline unit.

**Seeding (verified):** `env.reset(seed=int)` deals `str(seed)` and ignores the seed prefix. Label games must be kept
off the panel (100000-100299) and the pilot range (200000-200029) **by seed range**; the recorder should refuse them.

**Panel tooling:** `scripted_shop.py --chunks N` splits a one-model panel across workers with identical rows (a
one-model panel otherwise runs on one worker). Use `--chunks 6`.

## Open decisions waiting on the owner
None. The owner approved the plan and chose the C3 confirmation rule (unused: seed 1 did not pass).

## Standing owner instructions
- "Whenever in doubt, always ask the advisor and finish this project autonomously" (28 Oct); a FRESH Fable advisor
  freezes pre-registrations and amendments (29 Oct); advisor round after every finished run and evaluation; the
  built-in advisor tool is on by default (AGENTS.md 422392a) and suits mid-task checks; fresh sub-agents for
  freezes and close-outs.
- Aim: win Red Deck, White Stake; headline panel win rate, reported **as seeds won, paired by seed** (all 43 wins of the
  15 + C rows fall on 5 seeds; facts section 13). Next deck Blue at 50% of the panel twice in a row; tell the owner first.
- Strategy ideas (the owner's deck building, design_ideas.md) only as features, teachers or baselines, never reward terms.
- Python jackdaw 42404f6; Rust port and upstream filing deferred (owner, 1 Nov). Compare only with `data/jackdaw_42404f6/` rows.
- Times to the owner in SGT; replies waiting on the owner open with "Decision needed" and repeat every open question in
  full. Push to GitHub only when asked (nothing pushed since 27 Oct). Results page URLs: http://lostcase.taile462c1.ts.net:8080/

## Unusual on the box
- Keep total workers at 6. A reboot kills every job.
- `scripted_shop.py --record` and `reevaluate.py` rewrite `data/jackdaw_42404f6/*.csv`: never run two at once.
- `tail -2` fails on this box (use `tail -n 2`). Training ends with a harmless multiprocessing `FileNotFoundError` after `done:`.
- Creating jackdaw Cards on the side moves a global card-id counter that the live game uses: restore it
  (`deck_value.keep_card_ids`); `pure_score.score_guard` catches this.
- Open items not blocking: lookahead + C and greedy + C panels on 42404f6 (about 6 h); upstream notes deferred.
