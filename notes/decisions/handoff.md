# Handoff (written 7 Nov 2026, about 11:00 SGT, by the shop01b thread at shop01b's close)

Follow `notes/campaign_protocol.md`. Next experiment: **shop01c**, a pre-registered decision rule on the three trained
shop01b shop heads (no training), with the **shop02 steps/s smoke** and the **learning-curve diagnostic** beside it.
It has no pre-registration yet: writing one is your job. Campaign log: keep using
`notes/decisions/shop01_campaign.tsv` (read its last 30 rows; shop01c is the same campaign).

## What finished
- **shop01b (shop head also reads the offered items, `obs["shop_item"]`), closed.** Frozen pre-registration
  `notes/decisions/shop01b_preregistration.md` (sha256 dc23bfec...610b, commit 67e19b1). Verdict **NO MEASURED
  READING**: copies-mean own shop minus ft01_sK@1M + C -0.76 +/- 0.29 blinds (CI -1.05 to -0.47); per seed
  -0.79 / -0.80 / -0.68, every seed above the -1.0 bar. Own shop 10.27 / 10.44 / 10.61 vs C 11.06 / 11.24 / 11.29.
  Over shop01 +0.44 / +0.61 / +0.30 (every interval above zero). One own-shop win (shop01b_s2, seed 100281, as shop01_s2).
- **Why it still falls short:** full-slot sell AUC 0.96 (shop01 0.75), but it sells 0.39-0.61 times per game vs C's
  0.74-0.83, and Ante-4 deaths are 98 / 97 / 108 vs C's 69 / 74 / 72. Most of the gap is the operating point: the
  head's sell probability falls with ante and with money (`advisor/shop01b_result.md` 2b). Splitting that probability
  across up to five SellJoker rows is a smaller part: the mass-vs-best rule lifts held-out sell recall only from 0.385
  to 0.517, at 1.83% false sells vs 1.04% (table at line 110). shop01c measures what that trade is worth in blinds.
- Write-up: notebook entry 40, README row, `data/shop01b/` (primary.txt, readouts.txt), page rebuilt.
- Reviews: `advisor/shop01b_preregistration_review.md`, `advisor/shop01b_g0b_review.md`, `advisor/shop01b_result.md`
  (section 3 ranks next steps; read it first), `advisor/trail_review_shop01b.md` (close-out).
- Two reboots (3 Nov 16:17 SGT, 6 Nov 08:46 SGT), both after the pipeline finished: nothing lost.

## Heartbeat
Deleted at this close-out (log row 2026-11-07T02:54:03Z). Arm your own (bound to your thread, about 2 h) before the
first long unit (protocol step 3).

## What is running
Nothing of this campaign (only `balatro-site`). A separate read-only thread, "Spectral cards: how they behave"
(owner request 7 Nov), runs small simulator scripts on at most 1 core and writes `notes/research/spectral_cards.md`.
It does not touch `data/`, `scripts/` or the campaign. **Budget 5 workers for your units while it runs** (total 6).

## Open decisions waiting on the owner
None for shop01c. Owner, 7 Nov: "go ahead with your recommendations" (round 1, `notes/decisions/owner_questions.md`):
shop01c next with the shop02 smoke alongside; shop02's design round goes to the owner after shop01c and the smoke.
Hold new owner questions for one numbered round (owner's global rule) in `owner_questions.md`; the shop02 design
round is round 2.

## Next steps, in order
Design source: `advisor/shop01b_result.md` section 3, items 1-3, and the suggested order at its end.
1. **Facts first** (owner's global instruction): the shop-phase predict path of `ShopHeadPolicy` in
   `scripts/shop_head.py`; how SellJoker rows are scored; how arm A of `scripts/scripted_shop.py` calls it; G2
   (hand play bit for bit) in `scripts/shop01_gates.py`. Write them up with evidence, then hand them to the advisor
   for the plan.
2. **shop01c design** (advisor item 1): in the shop phase, "if the total SellJoker probability exceeds the best
   non-sell row, take the best SellJoker row; else argmax". The rule lives inside the policy's shop-phase predict, so
   the panel mode stays greedy and rows stay comparable. Optional second arm: SellJoker logits + ln 3. Defaults off so
   shop01b reproduces bit for bit; blast-radius first, re-run G2. Main value: **the price of a false sell**. It is a
   new recipe, so a new pre-registration, frozen by a FRESH Fable advisor, sha256 in a log row.
3. **Learning-curve diagnostic** (advisor item 3, no owner decision): BC s1 on half the label games (about 10 min);
   read held-out BuyCard and SellJoker agreement vs full data 0.860 / 0.263. Collecting 3,000 more games is a recipe
   change: if it pays, it goes into round 2 for the owner.
4. **shop02 steps/s smoke** (advisor item 2): shop head acting, C out of the loop, a few thousand steps, 1-2 workers.
   Reference points: ft01 29 steps/s with C (1M x 3 seeds = 17 h side by side); hand-play recipes about 1,300.
5. Panels: arm A only, 3 seeds x about 13 min per arm. Verdict, advisor round, write-up (AGENTS.md "After every
   training run").
6. Then round 2 for the owner: shop02's design (trunk frozen or not, KL/BC anchor to the clone, entropy, run10's
   reward unchanged, 3 seeds, step budget from the smoke), with the false-sell price, the learning curve and the
   smoke's steps/s in hand.

## Standing owner instructions
- "Whenever in doubt, always ask the advisor and finish this project autonomously" (28 Oct); a FRESH Fable advisor
  freezes pre-registrations and amendments; advisor round after every finished run and evaluation; tell the owner
  which advisor answered.
- Aim: win Red Deck, White Stake; report wins as seeds won, paired by seed. Next deck Blue at 50% twice; tell the owner first.
- Strategy ideas only as features, teachers or baselines, never reward terms.
- jackdaw 42404f6; compare only with `data/jackdaw_42404f6/` rows.
- Times to the owner in SGT; replies waiting on the owner open with "Decision needed" and repeat every open question in
  full. Questions go in one numbered round (`owner_questions.md`), not one by one. Spin up a new thread for separate
  work. Push to GitHub only when asked. Results page: http://lostcase.taile462c1.ts.net:8080/

## Unusual on the box
- Keep total workers at 6 (5 for you while the Spectral thread runs). A reboot kills every job.
- `scripted_shop.py --record` and `reevaluate.py` rewrite `data/jackdaw_42404f6/*.csv`: never run two at once.
- `logs/` is gitignored: `git add -f` for cited evidence. Use `tail -n N`. The log helper is not executable: run it
  as `bash .claude/skills/show-me-your-work/scripts/log.sh`.
- Label seeds 0-5999 are used; smoke 6000-6299; the recorder refuses panel (100000-100299) and pilot (200000-200029).
- No sklearn/scipy in the venv: `logs/shop01_offer_check_lib.py` has torch logistic and numpy AUC.
- The site binds 127.0.0.1:8090; check the published URL above, not localhost:8080.
- Owed, not blocking: the results page lists neither shop01, shop01b nor C3 (builder lists hand-play recipes only).
