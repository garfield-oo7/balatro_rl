# Handoff (written 2 Nov 2026, about 17:00 SGT, by the shop01 stage-2 thread at shop01's close)

Follow `notes/campaign_protocol.md`. Next experiment: **shop01b** (the shop head sees the offered items). It has no
pre-registration yet: writing one is your job. Campaign log: keep using `notes/decisions/shop01_campaign.tsv` (read
its last 30 rows; shop01b is the same campaign, one change from shop01's recipe).

## What finished
- **shop01 stage 2 (network clones shop C), closed.** Frozen pre-registration `notes/decisions/shop01_preregistration.md`
  (sha256 4feb6fd7...915a8, commit 9375ef7). Verdict **NO MEASURED READING**: copies-mean own shop minus + C
  -1.21 blinds, 95% CI -1.54 to -0.88 (non-inferiority bar -1.0). All gates passed (G0, G1, G2 identity 300/300 on
  each seed). One win in the network's own shop (shop01_s2, panel seed 100281), the first in the corrected simulator.
  Notebook entry 39, README row, data under `data/jackdaw_42404f6/` and `data/shop01/` (primary.txt, readouts.txt).
- **Why it fell short:** the clone never sells a joker (0.00 sells per game vs C's swaps). At full joker slots jackdaw
  drops the BuyCard row for jokers, so the offer appears in no `shop_actions` row; it is only in `obs["shop_item"]`.
  Buying stalls from Ante 3; Ante-4 deaths 124/113/124 vs C's 69/74/72.
- **Offer probe** (exploratory, log row 2026-11-01T10:41:56Z, `logs/shop01_offer_check*.py`): on all 6,000 label
  games, offers + held-joker keys alone predict C's sells at AUC 0.89 (linear); the trained head reaches 0.74-0.76.
- Reviews: `advisor/shop01_result.md` (result, section 5 ranks next experiments), `advisor/trail_review_shop01.md`
  (trail holds). Log rows through 2026-11-02T08:59:58Z.

## Heartbeat
Deleted at this handoff. Arm your own (bound to your thread, about 2 h) before the first long unit (protocol step 3).

## What is running
Nothing (only `balatro-site`). Box idle.

## Open decisions waiting on the owner
None. Owner, 2 Nov: "go with everything you recommend" (log row 2026-11-02T08:59:58Z): shop01b next, in this new thread.

## Next steps, in order (shop01b)
Design: `advisor/shop01_result.md` section 5, option 1. In short:
1. Gather facts first (owner's global instruction): `ShopHeadPolicy` in `scripts/shop_head.py` (ctx = latent, global,
   joker, consumable, pooled held-joker embedding), the `obs_shop_item` layout in the recorded label games
   (`runs/shop01_labels_r0..r2`, 6,000 games, already hold it: no new collection), the offer probe code.
2. Plan with the advisor, test-first: add to the head context a pooled encoding of `obs["shop_item"]` rows (key
   embedding shared with the head's `key_emb`, cost, affordable, has_slot), plus optionally the max over offered
   jokers of a learned per-offer score. Defaults off so shop01 runs stay bit-identical; identity outside shop phases
   stays bit for bit.
3. Offline gate before any panel (advisor's proposal, to fix in the pre-registration): held-out SellJoker agreement
   >= 0.3 and full-slot sell AUC >= 0.9. If AUC stalls near 0.85: fallback 1 records C's swap delta per offered joker
   as a context feature; fallback 2 is a composite swap action (wrapper change; run blast-radius first).
4. Pre-register (same primary rule as shop01, three seeds, paired per panel seed; prediction copies-mean -0.8 to -0.2,
   SellJoker agreement 0.3 to 0.6, Ante-4 deaths within 25 of C's); a FRESH Fable advisor freezes it; log sha256.
5. Reuse `scripts/shop01_lanes.sh` as the template for a shop01b unit (BC on the existing labels, panels, gates).
   Not yet: shop02 PPO from the clone (only once a clone is at C's level).

## Standing owner instructions
- "Whenever in doubt, always ask the advisor and finish this project autonomously" (28 Oct); a FRESH Fable advisor
  freezes pre-registrations and amendments; advisor round after every finished run and evaluation.
- Aim: win Red Deck, White Stake; report wins as seeds won, paired by seed. Next deck Blue at 50% twice; tell the owner first.
- Strategy ideas only as features, teachers or baselines, never reward terms.
- jackdaw 42404f6; compare only with `data/jackdaw_42404f6/` rows.
- Times to the owner in SGT; replies waiting on the owner open with "Decision needed" and repeat every open question in
  full. Push to GitHub only when asked. Results page: http://lostcase.taile462c1.ts.net:8080/

## Unusual on the box
- Keep total workers at 6. A reboot kills every job.
- `scripted_shop.py --record` and `reevaluate.py` rewrite `data/jackdaw_42404f6/*.csv`: never run two at once.
- `logs/` is gitignored: `git add -f` for cited evidence. Use `tail -n N`.
- Label seeds 0-5999 are used; smoke 6000-6299; the recorder refuses panel (100000-100299) and pilot (200000-200029).
- No sklearn/scipy in the venv: `logs/shop01_offer_check_lib.py` has torch logistic and numpy AUC.
- Owed, not blocking: the results page lists neither shop01 nor C3 (builder lists hand-play recipes only).
