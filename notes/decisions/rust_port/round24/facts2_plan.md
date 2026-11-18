# Round 24 facts pass 2: shop exit states and a clear-the-target estimate (plan draft, 18 Nov 2026)

Status: DRAFT for the Sol plan review. The owner delegated approval to the Sol council (owner_questions.md answers).
This is a facts pass, not an experiment: no verdict, no recorded rows in `data/`, no unseen deals.

## 1. Question
At the shop exits where rule R fires (Antes 4-6), does an estimate of the chance to **clear the target with the round's
hands and discards** (a) predict the coming blind's outcome, (b) rank candidate boards differently from R's one-hand
score, and (c) find candidate boards (R's trades, trades of any key class, or a buy into a free slot) that raise that
chance by a useful amount, especially before Water, Needle and Wall? And what does it cost per exit?
Why: facts.md F2 shows R's eligible trades offered almost no one-hand gain before resource-boss losses; F5 shows the
boss outcome is predictable from public information. Pass 2 decides whether a clear scorer has anything to act on.

## 2. Replay (the only games)
- Agent shop13c_s1+ov2 (final.zip sha256 164f0d2c...), arm LH2RAOa4 unchanged, deals **952000-952149** (shop21 Stage B,
  spent; recorded on the Mac). Linux, 8 workers, one systemd user unit, `--out` for resume. About 150 x 280 worker-s
  / 8 = 1.5 h.
- Driver `scripts/round24_replay.py`: sets `SHOP21_PRODUCTION=B` (the arm and block are the ones shop21 recorded), wraps
  `replacement_rule.fire` so that, before R runs, it writes the exit's snapshot dict `rs3.snapshot_of(rw.cache).d`
  plus deal, step, visit, blinds_done, `sellable`, `hidden`, `owns_stone` to a per-worker `exits_*.jsonl.gz`. The
  wrapper asserts `rust_scripted_shop.isolation_state(rw)` is unchanged around the dump. Nothing else changes; R, AO,
  LH and the agent decide as recorded.
- **Identity check (also the cross-machine check):** each replayed deal's blinds beaten and its R log (outcome, best
  pair, r per firing) must equal the committed Mac records (`data/shop21_rao_952000/.../shop13c_s1+ov2+shopLH2RAOa4/`).
  Report the count of identical deals. If some differ, the pass still uses the Linux games and their own outcomes
  (the measurement needs a consistent state and outcome, not the Mac's), and the difference is reported as a finding
  about cross-machine identity.
- Smoke first: deals 952000-952001 on 2 workers, check the dump loads, the identity holds on them, and the wrapper adds
  no steps.

## 3. Candidate boards at each dumped exit (offline, no live game)
Built from the snapshot with the existing pre-flight (`replacement_rule.preflight`: SellJoker then BuyCard on a copy;
or BuyCard alone for a free slot), every board in AO's order (`ao_order`):
- **current**: the board as it leaves the shop.
- **R set**: R's eligible pairs (same eligibility as shop21, reserve $25).
- **wide set**: every sellable held joker x every non-Negative joker offer, any key class, affordable (spendable +
  sale >= cost), reserve $0 reported separately from reserve $25; plus a **buy into a free slot** when a slot is free.
No rerolls, packs, vouchers or consumables (owner Q2 = A).

## 4. The clear estimate (public information only)
For a board B and a target blind T with its hands H, discards D and chips needed N:
- Pool = R's scrubbed public pool (`pool_of`), same 32 permutations per exit as R's Estimator (seed deal x 100 + visit).
- Round simulation per sample: draw `hand_size` cards from the permutation; repeat: best play by `preview_play` over
  `structural_combos_v2` (R's ShopBoard boards, NOPEEK seeds, AO order); if best + chips >= N, cleared; else if a discard
  is left and best < (N - chips) / hands_left, discard the up to 5 non-scoring cards of the best play's hand and
  redraw; else play it, add its total, redraw. Lost when hands run out.
- Targets: **next blind** (Small, Big or the boss) and **the ante's boss** with its public rules: Water D = 0, Needle
  H = 1, Wall N from `blind_chips("bl_wall", ante)`; other bosses get N from `rust_shop_state.boss_target` with their
  usual H and D (their other rules are not modelled; reported as such). H and D from `round_resets`.
- p(B, T) = cleared samples / 32. Known limits: one-hand scoring per play (no carry-over joker state), a simple discard
  rule (weaker than LH), no boss card effects except through the target and resources.

## 5. Measurements (all per exit, grouped by exit position 0/1/2 and by the ante's boss group)
- **M1 prediction**: p(current, next blind) and p(current, boss) against the replayed outcomes; AUC and Brier by boss
  group, compared to the records predictor (facts F5: AUC 0.82-0.89 for resource bosses). No fitting, so no fold split.
- **M2 ranking**: among the R set, the best pair by p(., boss) vs the best by R's `mean(new)`; share of exits where they
  differ; Spearman over the set.
- **M3 opportunity**: dp = max over a set of p(B, boss) - p(current, boss), for the R set and the wide set, and the
  same for the next blind; share of exits with dp >= 0.05 / 0.10 / 0.20; sum of dp before resource bosses (an upper
  bound on extra boss clears if the estimate were right and the trade made). Also dp for the next blind of the trade
  that maximises the boss dp (does a boss-aimed trade hurt the Small or Big first?).
- **M4 cost**: seconds per exit for the wide set, mean / q90 / max, on one Linux core.
Thresholds for "worth an experiment" are not pre-set; the result goes to the advisor and Sol, then to a questions round.

## 6. Cost, disk, deals
Replay 1.5 h (8 workers). Analysis: about 1,300 exits x up to about 12 boards x 2 targets x 32 samples x about 5 plays;
at R's 1.4 ms per scoring about 5 s per exit, about 15 min on 8 workers. Disk: a T3 job worktree `jobs/round24/run`
(git worktree at a pushed head, about 3.7 GB tracked files), dumps about 50 MB gz, raw panel about 30 MB; finalized and
archived at close. Deals: only 952000-952149 (spent). No unseen deals.

## 7. Stop rules and checks
- Stop the pass if the wrapper changes any step count or isolation state (an assertion), or if the smoke's dump does not
  rebuild a board that scores the same as R's logged `mean_old` on that exit (pins the rebuild to R).
- Any scorer exception on a board is counted per board and reported, never silently dropped.
- Tests (minimum): the dump wrapper leaves a 1-deal game identical to an unwrapped run; the round simulator clears a
  trivially easy target with p = 1 and a huge one with p = 0; Needle's H = 1 gives p = share of samples whose first
  best play reaches N.
