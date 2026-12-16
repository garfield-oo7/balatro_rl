# Independent check of the joker-move rule simulation (16 Dec 2026, 20:30 to 20:50 SGT)

Checked `sim.py`, `results.json`, `episodes.json` and `README.md` in this folder. All runs used copies of `sim.py`
in the session scratchpad, so this folder was not rewritten. The scratchpad is session scratch and may be cleared:
`/private/tmp/claude-501/-Users-garfield007--t3-worktrees-balatro-rl-a2-two-step-tarot-cfa6d62d2c14528c/0c89ef5d-264e-42e9-9df3-90622554ac6f/scratchpad/vfy/`
(called `VFY/` below). No training or evaluation ran, the A2 job folder was only read, and no git command ran.
Cores: at most 2 busy at a time. During the fresh engine draw, the 2 pool workers ran and the parent process waited
idle, so 3 processes existed but 2 did the work.

## Verdict

- **D clearly beats the other masks.** D beats A without the detour (12 to 21 points), B (10.6 to 17.2) and C
  (13.1 to 23.1) on score, on every pool and k.
- **D against A with the detour is a near tie.** They tie within about 1 point on A2 sets at k = 4 and 5. D leads
  on stress sets and at k=3, and A uses 0.8 to 1.7 more moves.
- **D against NONE is a judgment call, not a clear win.** D ties NONE or trails it on score in every cell:
  - 0.0 on A2 at k=5;
  - -0.8 and -1.0 on A2 at k=4 and stress at k=5;
  - -2.7 on stress at k=4;
  - -3.1 and -6.6 at k=3.
  D's gain is 0.04 to 0.47 fewer moves per decision and somewhat fewer cap hits. "No repeat moves" under D holds by
  construction: an undo returns to a visited order, but the metric does not count undos. The choice between D and
  NONE belongs to the owner.
- **Aim 1 holds as a certainty.** At k >= 4 only the k+5 cap bounds the moves; no mask does ("Move graph" below
  gives the proof).

Four claims are wrong or overstated. One changes a stated limit of the a2 pool. None changes the ranking against A
without the detour, B or C.

## Wrong or overstated claims

1. **"No editions in the a2 pool" is wrong.** The same text is in README "Limits" and in `results.json`
   `setup.game`. `Game.debug_add(key, edition=None)` lets the engine roll a random edition, at about the shop rate.
   The engine refuses every "no edition" spelling I tried (`"none"`, `"base"`, `"e_base"`, `""` all raise
   `unknown edition`). I rebuilt every cached situation in its start order, as `score_situation` does, and read the
   jokers back:

   | pool, k | situations | with an engine-rolled edition | order-sensitive with a rolled Holo or Polychrome | "order matters" share, all | same, without a rolled Holo or Polychrome |
   |---|---|---|---|---|---|
   | a2, 3 | 17,500 | 1,982 (11.3%) | 208 of 2,032 | 11.6% | 11.0% |
   | a2, 4 | 11,000 | 1,680 (15.3%) | 255 of 2,075 | 18.9% | 17.8% |
   | a2, 5 | 8,000 | 1,467 (18.3%) | 248 of 2,016 | 25.2% | 24.0% |
   | stress, 3 / 4 / 5 | 2,000 each | 137 / 223 / 318 | 52 / 80 / 142 | 81.8 / 94.8 / 98.7% | 81.3 / 94.5 / 98.7% |

   - **Rolled types in the a2 pool:** foil 2,710, holo 1,899, negative 406, polychrome 403. The stress pool also
     gets 6 to 22 extra Polychromes per k beyond the one it adds on purpose.
   - **Effect: small.** The "order matters" shares drop by about 1 point. The joker drivers barely move: Ramen 86%
     to 85%, Cavendish 78% to 76%, The Duo 73% to 72%, Seeing Double 61% to 60%.
   - **The rule comparisons stay valid.** An edition stays on its joker through the swaps, so each situation's order
     values are consistent.
   - **`episodes.json`:** 3 of its 36 example situations carry a rolled edition: `stress_k4_1` (Foil Jolly),
     `stress_k5_3` (Holographic Odd Todd) and `stress_k5_246` (Foil Blueprint). `episodes.json` lists the jokers
     without editions, so in `stress_k5_3` part of the order effect comes from a +10 Mult the listing does not show.
     No a2 example has one.
   - **Fix:** read `view("jokers")` back after the adds, then record the rolled editions in the tables, or redraw
     the situation when an edition rolled. Passing "no edition" explicitly is not possible.
   - **The sentence "A2's records do not keep joker editions" is a separate claim.** I did not test it.
   - **The hand-worked engine checks** pass because no scoring edition (Foil, Holo or Polychrome) rolled on those
     seeds.

   How I found it: I built each order by adding the jokers in that order, with no swaps. That matched the cache in
   44 of 46 orders. The 2 misses were in situation `a2_k5_1662` (Mail-In Rebate, Even Steven, Ramen, Splash,
   Devious):
   - The fifth `debug_add` call rolled Holographic (+10 Mult). In the sim, the fifth add was Devious; in my build it
     was Even Steven.
   - The sim's swap-built game reproduces the cached 2,576: 46 chips, Mult (18 + 10) x 2 = 56.
   - My add-built game gives 2,116: Mult 18 x 2 + 10 = 46.

   So the order effect in this situation comes only from the rolled edition.

2. **"51,340 such pairs" does not match `results.json`.** `mask_summary.D_path_collisions_with_different_masks` is
   **72,662**.
   - The 51,340 is in the scratch draft `readme_head.md`. It is most likely from the earlier run, which wrote 360
     decisions before `guided_direct` was added. I did not rerun that version to confirm.
   - The number counts decisions whose final D mask differs from the first decision with the same path. These are
     not pairs.
   - The point itself is right. A hand-made case shows it: at the start, path `[S]` masks `{S}`. After S, X, S (a
     forward move, then an undo), the path is again `[S]`, but the mask is `{S, X}`.

3. **"D scores the same as NONE with 5 jokers" holds only on A2 sets.** On stress sets at k=5, D minus NONE
   (guided) is:
   - **-1.0 (-1.6 to -0.3)** in `results.json`;
   - -0.5 (-1.1 to +0.1) with agent seed 777;
   - -1.2 (-2.5 to +0.1) on fresh situations.

   The README's Answer bullet gives k=5 only for A2 and leaves out this row.

4. **The D-against-A edges depend on the random stream.**
   - **The "one exception":** the README says "Either way, D matches or beats A. The one exception is A2 sets at
     k=4". With agent seed 777 on the same situations, A2 k=5 D minus A (guided) is **-0.6 (-1.2 to -0.1)**, and A2
     k=4 is -0.2 (-0.8 to +0.5).
   - **"D leads by 1.4 to 6.5 on stress":** the top of that range is not stable. Stress k=3 D minus A (guided) is
     6.5 committed, 5.0 with seed 777, and 2.3 (-1.1 to +5.7) on fresh situations.
   - **The least stable cell:** stress k=3, guided A, ends on best: 37.2, 40.9 and 45.7.
   - **A fair reading:** on A2 sets at k = 4 and 5, D and A with the detour tie within about 1 point. D leads by
     about 1 to 6 points on stress sets and at k=3. A uses 0.8 to 1.7 more moves.

Nits (wording only; no conclusion changes):
- **The "44 of 44" list:** the report lists the random-joker check under "44 of 44 matched". The 44 are the 2 probe
  rows plus 14 orders x 3 seeds. The random-joker check is separate and is not saved in `results.json`. I reran it,
  and it holds (below).
- **The detour check:** the README says "the run checked it for every move at k = 3, 4 and 5". No such check is in
  `sim.py` or `results.json`. The claim is true: I checked it independently (below).
- **A-B-A loops:** the report says "A also does not stop A-B-A loops; they just take two moves". A does block
  A-B-A. The README has it right: "A-B-A is blocked, but a two-move detour is not."
- **"218 plays":** 246 of 42,500 situations have 9, 10 or 13 cards in hand. Juggler, Troubadour and Turtle Bean
  draw extra cards when they are added, so those situations score more plays per order.
- **The "order matters" share:** the README calls it "still a plain random sample". Drawing stopped once 2,000
  order-sensitive situations were reached, so the sample size depended on the outcome. At these sizes the bias is
  negligible. A fresh draw gave 24.0% (21.6 to 26.6) at k=5 and 10.7% (9.3 to 12.3) at k=3.

## Confirmed

**Move graph.** My own code, `VFY/graph_masks.py`, imports nothing from `sim.py`.

| k | orders | (p, s) pairs | distinct targets per order | max fewest moves | detour back always exists under A | C can run out before the cap |
|---|---|---|---|---|---|---|
| 3 | 6 | 6 | 4 | 2 | yes | yes (4 neighbours, cap 8) |
| 4 | 24 | 12 | 9 | 3 | yes | no |
| 5 | 120 | 20 | 16 | 4 | yes | no |

Aim 1 as a certainty:
- Every rule's mask is a subset of the visited set.
- The visited set holds at most moves + 1 orders.
- To have no legal move, all (k-1)^2 neighbours must be visited, which takes at least (k-1)^2 moves: 9 >= cap 9 at
  k=4, and 16 >= cap 10 at k=5.

So with 4 or more jokers no rule can run out of moves before the cap, and an agent that does not stop always uses
all k+5 moves.

**Masks on 3 hand-made sequences.** k=3, with S = ABC, X = BAC and Y = BCA:

| sequence | NONE | A | B | D | C |
|---|---|---|---|---|---|
| S, X, S (worse try, back) | legal; mask {} | illegal (X to S blocked) | legal (back to start); mask {X} | legal (undo); mask {S, X} | illegal |
| S, X, Y, X (undo one) | legal; {} | illegal | illegal (X already tried) | legal; mask {X, Y}, so S is still open | illegal |
| S, X, Y, X, S (undo twice) | legal; {} | illegal | illegal | legal; mask {S, X, Y} | illegal |

Each matches the README's rule table. I also checked `sim.py`'s `RuleState.masked()` against my history-based masks
(`VFY/xcheck_rules.py`): 397,369 steps of random legal walks at k = 3, 4 and 5, every rule, 0 differences.

**Reruns:**
- **Same seed, from a copy of the cache:** `results.json` and `episodes.json` are identical to the committed files,
  apart from timings.
- **Fallback, with the A2 glob pointed at nothing:** identical outputs, apart from the glob string in `setup`.
- **Agent seed 777, same situations:** 1 of 96 quantities differs by more than 1.96 combined standard errors. The
  test is conservative here, because the situations are shared.
- **Fresh engine draw, seed 4242:** about 10% of the size, 2 workers, about 4 minutes. 5 of 96 quantities differ by
  more than 1.96 combined standard errors, about what chance gives. 4 of the 5 are stress k=3 under A.

| quantity | committed | agent seed 777 | fresh draw, seed 4242 |
|---|---|---|---|
| a2 k=5 order-sensitive share | 25.2 (24.3-26.2) | 25.2 (same tables) | 24.0 (21.6-26.6) |
| a2 k=5 guided D score % of best | 89.5 (88.7-90.2) | 88.8 (88.0-89.6) | 88.6 (86.5-90.8) |
| a2 k=5 guided_direct, D minus A, points | +13.1 (12.2-14.0) | +13.0 (12.1-13.9) | +14.4 (11.9-17.0) |
| stress k=5 guided, D minus C, points | +21.3 (20.3-22.4) | +21.5 (20.5-22.6) | +23.2 (20.7-25.7) |
| stress k=5 guided A hit cap % | 37.7 (35.6-39.9) | 36.0 (33.9-38.1) | 40.9 (35.4-46.6) |
| stress k=3 guided D best unreachable by mask % | 24.6 (22.6-26.8) | 23.1 (21.1-25.2) | 27.6 (22.3-33.5) |

The full comparison of 96 quantities is in `VFY/headlines.md`.

**Engine.** My own code, `VFY/engine_vfy.py`:
- The Blueprint probe reproduces: Blueprint first 117, Joker first 65.
- 8 new formula cases on 2 new seeds and a different card all match: Joker and Cavendish both ways, Polychrome
  Cavendish both ways, Brainstorm leftmost (copies nothing) and rightmost, and Blueprint both ways.
- Misprint, Bloodstone and Space Joker with Joker and Jolly give one score across all 120 orders, on 2 seeds.
- Cached order values rebuilt by adding the jokers in the target order: 44 of 46 match. Claim 1 explains the 2
  misses, and the sim's own swap method reproduces them.
- `sim.py`'s 44 checks pass again in all 4 reruns.

**README numbers.** I rebuilt all 120 rows of the four agent tables and all 12 rows of the paired table from
`results.json`; every row is in the README verbatim. Also confirmed against `results.json`:
- the situations table: counts, ties, planner mean and max, the k-1 theory, and the start-best shares;
- the mean of 43 best orders at k=5;
- the A2 end-set sizes (61, 233, 1,857, 721);
- planner moves are the same under every rule;
- 0 summary-against-history mask failures, and at most 11 visited orders;
- `cap_right_after_worse_try` is 20.7 to 46.2% under NONE, A and D;
- every range in the Answer section, apart from claims 3 and 4.

`episodes.json` holds 720 decisions, 36 per rule and agent. Each signature event is present: D undo 118, A detour
67, B no legal move 16, C no legal move 29, cap stop 231. The engine part took 28 minutes (log 17:19 to 17:47).

**Not checked:**
- the "shop08r pattern" reference;
- whether A2's recorded order is AO-sorted (the file names say `V3AO1`, which fits);
- that scaling jokers start at x1 or +0;
- that Ceremonial Dagger, Madness and Riff-raff do not fire when added after blind select;
- that `data/v3/` lacks `jokers_at_end`.
