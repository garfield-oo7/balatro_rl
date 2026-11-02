# shop01b G0b review: is the held-out full-slot sell AUC 0.959 believable? (fresh Fable advisor, 2 Nov 2026)

Reviewed: `notes/decisions/shop01b_preregistration.md` (frozen), `scripts/train_bc.py` (`train_shop`, `load_shop_games`,
`full_slot_sells`, `evaluate_shop`, `roc_auc`), `scripts/shop_head.py`, `scripts/shop01_gates.py`,
`scripts/record_shop_labels.py`, `scripts/scripted_shop.py` (C's swap rule, `_decide` step 3, and `record_action`),
`logs/shop01b/emb_probe.py`, `runs/shop01b_s1/bc_log.json`, the three label folders' `config.json`, the campaign log's
last three rows. Read-only. Diagnostics: `runs/shop01b_s1/final.zip` scored on the 597 held-out games (symlinked into
a temp dir, `load_shop_games`), 2 threads pinned to two cores, 15 s per script, under 1 GB. Scripts and logs are in
`/tmp/g0b_review/` (not kept in the repo). The advisor tool was consulted on the plan before computing.

## Verdict: CREDIBLE

The 0.959 reproduces exactly from the saved model, the split is clean, the state set and label are the probes', and
the excess over the probes' 0.91 is explained by inputs the probes never had (`obs["global"]`: dollars, reroll cost,
ante, joker slots), not by leakage. The same scoring also explains SellJoker agreement 0.263: the head ranks sell
states well but argmaxes a sale in only 38.5% of C's sell states and names C's joker in 68% of those.

## Evidence

### 1. Reproduction and measurement
- `evaluate_shop(final.zip, held-out)` gives accuracy 0.9263, hard 0.8157 (n 4,563), SellJoker 0.2626 (n 495),
  full-slot AUC 0.95916 on 7,526 states with 493 swap_sell: bit for bit the `bc_log.json` `final_heldout` the gate read.
- The score is the masked softmax mass on SellJoker rows (`psell`); the AUC on the single best SellJoker row instead is
  0.9563. Same reading either way.
- State set: `phase == "shop"`, five or more jokers held, a SellJoker row present. Positives: `rule == "swap_sell"`. All
  493 positives have `label_type` SellJoker; the 2 SellJoker labels outside the set are `swap_sell` in `pack_opening`
  (C's swap_pick path), correctly excluded. Negatives by C's rule: leave 3,680, reroll 3,187, planet 87, planet_use
  68, buy 11. No `swap_buy` or `exception` negatives in the set.

### 2. No held-out game is in training
- The three rounds use disjoint seeds (r0 0-2999, r1 3000-4499, r2 4500-5999; `config.json` `first_seed`), file name =
  seed, and `train_shop` draws `held` by seed with `default_rng(args.seed)` then `val` from the rest; `train` excludes
  both. `bc_log.json`: 597 held-out seeds, 538 validation seeds, intersection empty. The saved epoch (57) was chosen
  on validation NLL, never on the held-out set.
- The frozen trunk (ft01_s1) never saw C's labels, and the latent contributes nothing to the AUC anyway (section 4).

### 3. Nothing in the observation encodes C's pending decision
- `HEAD_OBS` is `shop_actions, global, joker, consumable, entity_counts, shop_item`; `c_value` and `rule` are recorded
  beside the observation and are not inputs.
- C's `_pending` plan is set *after* it returns `swap_sell` (`_decide` step 3), so the swap_sell state is scored with no
  plan in flight. The plan shows in the *next* state (rule `swap_buy`), which has four jokers and is outside the set:
  of the 489 decisions that follow a swap_sell label in the same game, 308 have 4 jokers (excluded) and 181 still have
  5: DAgger games (r1, r2) where the student declined C's sell and C labelled the same board again. A post-sell state
  on a 6-slot board (119 states in the set have 6 slots) would enter the set as a `swap_buy` negative, and none does.
  Dropping every state whose previous decision was a swap_sell label leaves AUC 0.9591 (n 7,345, 465 positives): the
  repeats do not carry the number.
- `shop_actions` rows are the live action table; at full slots the offered joker has no row, so no row can mark a swap.
  Head argmax is a SellJoker row in 0 of the 8,278 decisions outside the full-slot set.
- `global` is the observation returned by the step that produced the state; C's valuation never writes to the game.

### 4. Why 0.959 exceeds the probes' 0.91: inputs the probes lacked
Shuffle ablations (permute one input across the 7,526 full-slot held-out states, re-score; the head stays on
in-distribution values):

| shuffled input | AUC |
|---|---|
| none | 0.959 |
| latent (frozen trunk) | 0.958 |
| consumable rows | 0.958 |
| hand levels `global[30:90]` | 0.956 |
| offer cost + affordable only | 0.951 |
| ante + round `global[10:12]` | 0.949 |
| vouchers, blind, tags, discard pile `global[90:235]` | 0.947 |
| dollars `global[12]` | 0.934 |
| held joker rows | 0.929 |
| reroll cost + free rerolls `global[21:23]` | 0.927 |
| all 20 scalars `global[10:30]` | 0.800 |
| whole `global` | 0.771 |
| offer key only | 0.696 |
| offers (`shop_item` + count) | 0.610 |

The offers carry the signal (0.959 to 0.610 without them, the key identity most of it), as the design said. The probes
(`emb_probe.py`) saw the offers' 9 features and the full held-joker rows, but **not `obs["global"]`**: no dollars, no
reroll cost, no ante, no joker-slot count. C's swap needs `dollars + sell value - cost >= 0` and sits in a rule order
(a Planet buy pre-empts it; reroll and leave follow it), all read from `global` and the other rows. Removing `global`
costs 19 points; the probes never had it, so their 0.91 was never a ceiling for this head. (A hand-built money rule
alone scores only 0.53-0.59: money is a modifier of the offer signal, not a substitute. The pre-registration's
0.87-0.93 assumed the head matches the probe; the review of the draft already said that was unmeasured.)

The largest single scalar is the reroll cost (3.2 points). It is not a label leak: the reroll cost rises by one per
reroll within a visit, so it tells the head how far into the visit the state is, and C's reroll-or-leave rules depend
on that history (`rerolled()`). The clone reads the same counter in its own shop. It is trajectory state the clone has,
of the kind the pre-registration's "no DAgger round of its own" limit already covers.

### 5. The number is stable across the slices available
- By round: r0 (C acted) 0.962 on 4,097 states, r1 0.957 on 1,695, r2 0.954 on 1,734.
- By ante: 2: 0.942 (126 positives), 3: 0.957 (258), 4: 0.934 (93), 5: 0.966 (14).
- Game-clustered bootstrap (500 resamples of the 474 held-out games with full-slot states): 95% CI 0.952-0.966.
  Above 0.93 and above 0.91 with room; the pre-registration's SE 0.010 assumed independent states, the clustered CI is
  a little narrower than that, not wider.
- Held-out AUC by epoch (`bc_log.json`): 0.851, 0.923, 0.934, 0.933, 0.939, 0.941, 0.952, then a plateau of
  0.945-0.963 from epoch 7 to 60 (0.959 at the chosen epoch 57, the gate's number). No late jump of the kind a
  memorised state would give.
- The SellJoker agreement, by contrast, swings from 0.10 to 0.58 across epochs on the same plateau (0.10 at epoch 5,
  0.14 at 24, 0.15 at 42, 0.58 at 11; 0.26 at the chosen epoch 57). The ranking is stable; the argmax operating
  point is not. Had validation NLL picked epoch 24 or 42, G0b's SellJoker bar (0.15) would have fired or tied on the
  same head quality. The 0.263 against the 0.3-0.6 prediction is therefore partly epoch noise, and the stable
  quantity to read is the AUC.

### 6. What SellJoker 0.263 with AUC 0.959 means for greedy play
- On C's 493 swap_sell states: argmax is *some* SellJoker row in 38.5%; it is C's joker in 68.4% of those; product 0.264
  = the reported agreement (the pre-registration's own decomposition). Median `psell` on positives 0.498; mass over
  0.5 in 49.7% of them, so about 11 points of recall are lost to the mass being split across up to five SellJoker rows
  while argmax picks one row against one Reroll or NextRound row.
- On the 7,033 full-slot states where C does not sell: argmax is a SellJoker row in 1.04% (73 states; C's rule there:
  reroll 45, leave 25, planet 3). Median `psell` 0.0001.
- Per game on the r0 held-out games (C's own trajectories, 299 games): C sells 0.82 times per game; the head's argmax
  sells 0.41 per game, 0.29 of them on C's sell states and 0.11 where C would reroll or leave. So the greedy clone
  sells at about half C's rate; about one sell in four (73 of 263) is one C would not make at that moment, and about
  one true sell in three removes a different joker than C's. After a sell the head buys: on the 302 `swap_buy`
  states argmax agrees with C's buy in 96.0% (301 BuyCard, 1 Reroll), so sells are followed by purchases, not empty
  slots.
- Threshold view (not what greedy does, but it locates the head): mass >= 0.5 recovers 49.7% of sells at 120 false
  sells; >= 0.3 recovers 68.0% at 254; >= 0.1 recovers 85.4% at 612. The ranking is good; the operating point greedy
  argmax implies is conservative.

## Recommendation for the running experiment
- **No change to the frozen plan.** The gate was computed as specified, on the right states and label, and the number is
  credible. Let seed 1's panels, G2 and G1 run.
- **Reading readout 3 (SellJoker per game, predicted 0.3-0.9):** the offline estimate is about 0.4-0.6 per game on
  C's trajectories, with roughly a quarter of sells on states where C would reroll or leave and roughly a third of the
  true sells removing a different joker than C. Own-shop play will visit more full-slot states than C's trajectories
  (an unsold board stays full), so the panel count may run above the offline figure. If seed 1's own shop lands near
  or below the -1.0 bar, the diagnosis to carry into the advisor round is recall at argmax (38.5%), not ranking.
- **Flagged, needs an amendment or the next pre-registration, not for this run:** the mass-splitting mechanism above is
  structural to a per-row softmax with a two-step swap. The listed fallback 2 (a composite swap action) addresses it
  directly; a sell-threshold or class weighting would be new recipe choices. Neither belongs in shop01b.
- **Record (no action):** the SellJoker prediction 0.3-0.6 was missed low (0.263) while the AUC prediction 0.87-0.93 was
  exceeded; both come from the same fact, a well-ranked but conservative head, and the campaign log already marks
  them MISSED low / EXCEEDED.
- **Record for the next pre-registration (not an amendment; G0b applies to seed 1 only and has passed):** the SellJoker
  agreement at the validation-chosen epoch varies 0.10-0.58 across epochs of one run while the AUC sits at 0.95-0.96,
  so a gate bar on argmax agreement at a single epoch is a coin toss on this head. A future gate should read the AUC,
  or an agreement averaged over the plateau epochs, or fix the epoch rule to the metric gated.
- The diagnostic scripts and their output are in `/tmp/g0b_review/` (`diag.py`, `diag2.py`, `diag.log`, `diag2.log`);
  they were not written into the repo under this review's read-only limit. Copying them to `logs/shop01b/` for the
  trail is the campaign thread's call.
