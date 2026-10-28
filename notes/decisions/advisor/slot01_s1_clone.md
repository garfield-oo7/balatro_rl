# Advisor note: slot01_s1 clone and readouts 2 and 4 (read 28 Oct 2026)

Reviewed: the frozen pre-registration, the draft review, closeout section 2, the last 8 campaign rows, the slot01
code and tests, `runs/slot01_s1/bc_log.json`, both agreement JSONs, the readout-4 texts and the map-check JSON.
Diagnostics run here (one core, `nice`, `-I`, scripts in `/tmp/slot01_adv/`): a replay of the 44 held-out games
scoring every offered play exactly (`pure_score.Scorer`) at all 1,801 hand decisions, both clones' argmax there and
on the 15,726 training hand decisions, a timing of both policies, an 8-game joker census. Nothing edited, trained or
launched.

## 1. The logged numbers (question 1)

Every figure in the 06:53:39Z row reconciles with its file, with one slip: "held-out hand falls (0.456)" at epoch 70
should read 0.447 (`bc_log.json`; 0.456 is epochs 50 and 64). Checked: the curve figures, menu weights, head-off
shares and 3,330.9 s; all twelve readout-2 figures; readout 4 (513/548, 291/440, 2.38, 241/548 = 44%; bca 406/488,
324/384 = 84%, 207/488 = 42%; lookahead 201/500 = 40%, 356/661 = 54%); the map-check row (34,834 / 31,351 /
3,483 = 10.0% / 46 = 0.15% / 37 + 9 / 2,041; no `off_other` key). "+15 decisions" is right (210 vs 195 of 646).
"16x per epoch" is wall time under a 6-worker load; see section 4.

## 2. Why zero-menu play agreement did not rise (question 2)

The 385 are not tie-breaks among equal plays. On every one the teacher's combo is the maximum-score offered play
(`baselines.py:59-66` takes the first maximum in table order; 385/385 confirmed), and on 380 it scores **strictly
more** than the best menu-scored combo; 5 equal, 0 less. Median teacher/menu-best score ratio 1.43, mean 2.19. They
come with jokers: 4.44 held on average (272 of 385 with five) against 3.37 on scored plays; the census names them:
Raised Fist at 74% of these decisions, Odd Todd 72%, Seeing Double 52%, Sly 34%, Card Sharp 28%, Banner 26%.
Typical labels: a pair plus the three lowest kickers (`10S 10D 7S 6D 3S`, Pair 1,900 against the menu's 1,352),
because Raised Fist scores on the lowest card *kept*; a lone King for 4,683 when the menu's top card gives 3,584.
`hand_features.structural_combos` (lines 58-97) lists the best of each hand type by nominal value, never "pair plus
low kickers", so these plays are unscored by construction. Hand types: High Card 136, Two Pair 107, Pair 91; 200 of
385 are five-card plays.

Both students play the menu's best instead. slot01_s1 plays on 287 (224 of them menu-scored slots), matches the
teacher's score on 16 (6%), mean score ratio 0.64; bca 24 (8%), 0.64. Where the teacher's play cleared the blind
(148), slot01_s1's action clears on 93, bca's on 96. On scored plays slot01_s1 matches the teacher's score 90% of
the time (bca 88%).

Learnable or not: 77 are head-off (setting above 8; both clones 0 of 77), 36 use a face-down card the teacher can see
(`baselines.py:198` scores the raw state), 212 are ties among equal-score plays that exact agreement cannot credit.
That leaves 270 head-on, visible, strictly better plays whose signal is in the head's inputs (kept-set rank
histogram, enhancement column, the latent's joker rows). The kept model does not fit them **in-sample either**:
training-set agreement on zero-menu plays 0.045 (n 3,270; bca 0.081) against 0.860 on scored plays. So this is not
over-fitting and not the slot map (the replay check and my scoring confirm it); the head has learned "play the
menu's best", not the joker-conditional play. The head is live: on 1,024 held-out decisions its term has mean |t|
7.4 on legal play slots against a menu-bias sd of 0.32 and an action-net sd of 1.59, and it changes the argmax on
50% of decisions (agreement 0.538 with it, 0.083 without, on those). Verdict: a property of the labels (27.5% of
training plays need a joker-specific scoring inferred through a 64-unit latent) and of the fit, not an error in
`slot_head.py`. Readout 4's 94% is own-shop play with few jokers, where the structural set is right; under shop C
with four or five jokers the teacher leaves the menu on 29% of plays, and this student follows the menu.

## 3. Code review (question 3)

No correctness bug found. Beyond the tests: all 15 card columns are non-negative (`observation.py:353-405`), so
`pooled_max` as `max(sel * row)` (`slot_head.py:75`) is sound; rank 2..14 and suit 0..3 decoding (lines 76-78)
matches `observation.py:392-393`; the phase gate index 1 is SELECTING_HAND (`observation.py:137-140`);
`kept = in_hand - sel` uses the same capped count as the layout (lines 64, 122); `index_copy` and `latent_pi[idx]`
keep the graph, so the head's loss reaches the trunk. Stash/consume: `_bias_inputs` (line 97) stashes on every entry
path (`scored_menu.py:58-68`; SB3's `predict` goes through `get_distribution`, `policies.py:267`),
`_logits_from_latent` consumes once (line 103), `predict_values` never reads it. Fragility, not a fault: calling
`_bias_inputs` directly leaves a stale stash for the next `_logits_from_latent` (I hit this in a diagnostic); no
production path does.

The 46 residuals: accept as reported residuals. Neither is visible in the observation (a 9-card hand under setting
8 shows 8 rows and 218 legal plays; a cut past 640 shifts the Discard block within one game), fixing either needs a
second change, and 0.15% of head-on decisions only perturbs the head's term there. One reporting ask: the panel
counter (`scripted_shop.py:687-688`) counts setting above 8 only; `len(raw["hand"]) > 8` and the cut flag are
available in `play_seed` and would complete "share with the head off is reported on the panel". No effect on play.

## 4. Over-fitting and cost (question 4)

Same shape as the baseline, faster: slot01_s1 reaches bca's peak (0.481) by epoch 5 (0.485), peaks earlier (16 vs
24) and higher (0.506), ends at 0.447 vs 0.439 with train 0.820 vs 0.785. The non-tie curve swings 0.03 between
neighbouring epochs (n 646, se about 0.018), so "0.325 above 0.302" is one and a bit standard errors: the write-up
should call that prediction weakly met. Menu weights fell from 1.98/2.02/1.12/-0.01/2.67 to 1.20/1.16/0.47/0.04/
0.66: the head absorbed the menu's job.

Cost, one thread on recorded decisions: train step 248 ms vs 33 ms at batch 256 (7.5x), forward 134 vs 15 ms,
1,734 vs 134 ms at the 2,048-row evaluation chunks. Per epoch about 26 s of training plus about 27 s of the
full-training-set evaluation `train_bc.py:161` runs for the curve: 53 s against the measured 47.6 s; the rest of
the 16x is the box load. `slot_term` is 99 of the 134 ms, mostly the latent expanded to 436 slots (line 124) through
the first linear layer; applying that layer's latent block once per decision is the same function up to float
rounding and would remove most of the cost. For after the campaign, not an amendment.

## 5. What to expect from the gate (question 5)

A reasoned expectation, not a prediction to bank on: slot01_s1 + C lands in the clones' band, about 9.5 to 10.5
blinds against run07_s1's 11.21 (`eval_summary.csv`), a gate value near -1 with CI +/- 0.55; stop or "between"
likelier than go. On the teacher's own states the student still loses 29% of plays to joker-specific choices (score
ratio 0.64, 55 of 148 clearing plays missed); the readouts that predicted the last panel moved little (non-tie +15
decisions, value-weighted kind error 0.0258 vs 0.0267, discard share 0.281 vs 0.280); bca's panel deaths came from
holding discards (TSV 27 Oct 21:10Z), which nothing here addresses. In favour: scored plays 0.818 vs 0.767, five-card
discards 66% vs 84%, own-shop blinds 2.70 vs 2.30 over the 50 readout-4 seeds; but own shop ranked bc_s1 (2.01)
below bca (2.37) while shop C ranked them the other way (10.03 vs 9.74), so that signal has no shown transfer. A go
needs 10.71 or more, 0.7 above the best clone. Readout 3 (EVAL states under shop C) would show whether the
joker-play gap closes on the panel's own distribution.

## Claims to check

0.447 (epoch 70), 0.456 (epochs 50, 64); 385/385 first-maximum, 380 strictly above menu-best, 5 equal, 0 less;
ratio median 1.43, mean 2.19; jokers 4.44 vs 3.37, 272 with five; Raised Fist 74%, Odd Todd 72%, Seeing Double 52%,
Sly 34%, Card Sharp 28%, Banner 26% (8 games, 93 of 367); hand types 136/107/91, 200 five-card; slot01_s1 287
plays, 224 menu slots, 16 same score, ratio 0.64, 93/148 clears; bca 24, 0.64, 96/148; scored plays 90% vs 88%;
77 head-off, 36 hidden, 212 ties, 270 learnable; train zero-menu 0.045 vs 0.081 (n 3,270), scored 0.860; |t| 7.4,
menu sd 0.32, action-net sd 1.59, argmax changed 50%, 0.538 vs 0.083; 27.5% of training plays; timings 248/33,
134/15, 1,734/134, 99 ms, 53 s vs 47.6 s; own-shop 135/115/161/100 blinds over 50 seeds; panel 11.21, 10.03, 9.74,
13.09; go threshold 10.71.
