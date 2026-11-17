# shop07 facts: what the next pass after shop06 rests on

Written 11 Nov 2026 by the shop07 questions thread (mcp:c3624158). Read-only: no games, no training, no engine calls.
Every number comes from files on this branch, or from `notes/decisions/rust_port/shop07/facts/g1_facts.py` run on the
Mac (system python3 -I, stdlib only, one process) over the shop06 recorder folders. Its output is
`rust_port/shop07/facts/g1_facts.txt`. Code facts on joker reordering are in `rust_port/shop07/facts/reorder_code_facts.md`
(a read-only sub-agent's file:line report, spot-checked here, section 6).

**Data identity.** The Mac copies the script read (`~/jru/attic/wt_launch_20261111_shop06/data/jackdaw_0.2.3/shop_baseline/`)
equal the committed files: all 44 files of `shop04c_s1+ownshopG1` and `shop04c_sK+shopAF` give the same `git hash-object`
as `git ls-tree HEAD` (0 differ).

**Sources and their limits.** G1 = `shop04c_s1+ownshopG1`: copy 1 on its own shop, 300 panel deals, the untouched
policy. The AF folders are the same three hand players with the shop06 ban on Popcorn and Ice Cream in Antes 4-7; boards
differ in the 74 / 74 / 84 exposed games, so AF numbers are **supporting only, treatment-affected**. They are the only
recorder data for copies 2 and 3. All of it is descriptive: it says where and how games end, not what would change them.

## 0. Already settled (stated as defaults, not asked again)
| Item | Evidence |
|---|---|
| shop06 is closed: AF minus A = -0.29 +/- 0.10 (CI -0.40 to -0.19), HURTS by the frozen rule; exposure 74 / 74 / 84 (gate 30) | `rust_port/shop06/results/primary.txt`, `exposure.txt`; Sol results r1 AGREE (`advisor/rust_port/shop06_results_sol_r1.md`) |
| The next pass's main change: unmask joker reordering in the shop (own facts, blast-radius check, pre-registration) | `owner_questions.md` round 7 Q6 "Rule taken" |
| Compute: everything on the Mac; the Linux box gets git and file edits only | `owner_questions.md` "shop06 plan approval"; handoff |
| No reward terms; owner ideas enter as features, teachers or test-time rules | AGENTS.md; `design_ideas.md` |

## 1. How games end (G1)
- 296 of 300 games are lost, every one inside a blind on its last hand (hands left 0). Antes 4-7 losing blinds end at a
  median 0.70-0.86 of the target (`shop06/results/g1_readout.txt`).
- Pass rate per blind entered: Ante 4 93.7%, Ante 5 83.5%, Ante 6 74.7%, Ante 7 75.5%, Ante 8 75.0%. Two thirds of
  Ante 4-8 losses are at a Boss (178 / 265); the most common: The Needle 19, The Wall 14, The Serpent 12, The House 11
  (`g1_facts.txt` A).
- Boards are full from Ante 3: 4.85-5.06 jokers at blind entry, Antes 3-8; mean xMult jokers 0.44 (Ante 3) to 0.89
  (Ante 8) (`g1_readout.txt`).

## 2. Hand play at the end of a game
**Unused discards** (`g1_facts.txt` A, B):
| | G1 s1 | AF s1 | AF s2 | AF s3 |
|---|---|---|---|---|
| losing blinds | 296 | 296 | 297 | 299 |
| with >= 1 discard unused | 167 (56%) | 158 (53%) | 180 (61%) | 218 (73%) |
| with >= 2 unused | 144 (49%) | 133 (45%) | 157 (53%) | 197 (66%) |
| median chips/target: 0 left / 2+ left | 0.66 / 0.85 | 0.65 / 0.83 | 0.69 / 0.83 | 0.67 / 0.80 |
- The deck gives 4 discards per blind (Red Deck); the agent uses 0.15-0.6 of them per blind it beats (Antes 4-8). In
  blinds it loses it uses 1.8-2.7 (G1, AF s1, AF s2, Antes 4-8); AF s3 uses fewer late (1.18 / 0.64 / 0.33 at Antes 6 / 7 / 8).
- Losses that keep 2+ discards are the close ones (median 0.80-0.85 of the target); losses that used every discard are
  further off (0.65-0.69).
- **Lower bound on discards still available when a Pair or High Card was played, losing Ante 5-8 blinds** (entry discards
  minus every earlier non-hand step in the blind; the step identity `end - entry = hands + discards` holds on 4,471 of 4,473
  G1 blinds): outside the constraining bosses (Needle, Water, Hook, Psychic, Eye, Mouth, Cerulean Bell) at least one
  discard was still available for 265 of 359 such hands (74%) in G1; 70% / 78% / 88% in AF s1-s3.
- Hand mix, Antes 5-8 (G1): Pair 32-34%, High Card 17-28%, Two Pair 20-30% in both beaten and lost blinds. Per hand,
  as a share of the target, each type scores far less in lost blinds than in beaten ones: Pair 0.42 vs 0.19, Two Pair
  0.46 vs 0.20, High Card 0.39 vs 0.11. High Card in beaten blinds scores near Two Pair (0.39 vs 0.46).
- Last hand of a losing Ante 5-8 blind (G1, n 215): Two Pair 32%, Pair 27%, High Card 22%.

**What this does and does not say.** Unused discards do not show that a loss was rescuable (Sol results r1.5). A Pair or
High Card can be the right play when the board does the scoring, and the per-hand score split (Pair 0.42 vs 0.19, the
other types alike) points at the board's strength against the target at least as much as at the choice of hand. The interface
matters: shop04c plays from a 640-slot action table with scored discards (`--discard-menu`, shop04 pre-registration
line 32), the hand play run10 introduced.

**History of this question (pre-Rust engine, jackdaw ca0c061; README rows).** slot01: 53% of deaths with discards in hand,
and the scripted lookahead hand player cleared 71% of those blinds; gapw01 lowered the share to 35% without a measured
gain in blinds; run10 (scored discards) changed which cards are discarded, not how often, no measured gain. The scripted
lookahead exists on the Rust engine (`scripts/rust_baselines.py` line 1), so a test-time hybrid (lookahead hand play in
late blinds, the agent's own shop) is buildable; it has not been run on these models.

## 3. Board order at blind entry (G1; `g1_facts.txt` D)
- Copy jokers are rare: Brainstorm on 30 and Blueprint on 7 of 1,864 Ante 4-8 blind-entry boards (2%); Blueprint was
  rightmost (copies nothing) on 3 of those 7. AF s3 holds more (Blueprint 23, Brainstorm 48 of 1,912).
- Scoring order: jokers' main effects apply left to right, so a +Mult joker to the right of an xMult joker is not
  multiplied by it. A **key-only proxy** (this script's joker lists, not the engine's; Baseball Card left out because the
  engine applies it at each other Uncommon joker's position; editions, which add Mult before and xMult after their
  joker, not read): 658 Ante 4-8 boards hold both kinds; on 329 (50%) an xMult joker sits left of a +Mult joker (18% of
  all late boards; 21-23% of losing late blinds' entry boards). A uniform random order of the same jokers would give
  about 433 (66%), given each board's counts (boards repeat within a game, so these are not independent). The observed
  proxy rate is below this uniform-order expectation; the order in which jokers are bought and sold (new ones land on
  the right end) is a plausible explanation, not tested. The proxy has false positives and negatives; how much score a better order adds is not
  measured.
- The gain from order therefore has at least four parts: scoring order (common, size unknown), editions, survival
  (Ceremonial Dagger destroys the joker to its right) and copy jokers. Copy jokers are rare today: the agent takes
  Blueprint 4 of 40 and Brainstorm 5 of 27 affordable Ante 4-7 offers (`shop06_facts.md` line 25).

## 4. Money (G1; `g1_facts.txt` E)
- Mean money at shop entry: Ante 4 $48 (46% of visits above $50), Ante 5 $69 (82%), Ante 6 $88 (92%), Ante 7 $115.
  Interest stops at $25 by default (the Seed Money and Money Tree vouchers raise the cap; `vouchers.rs:83-84`).
- Money held at the end of a losing Ante 4-8 blind: median $68; above $25 in 242 of 265 (91%). Copy 2 (AF s2) holds
  less: median $50.5.
- Rerolls per visit: Ante 4 0.35, Ante 5 0.55, Ante 6 0.70, Ante 7 0.84 (G1). shop05 already tested forced rerolling:
  AM no measured reading (handoff, shop05 section).

## 5. Sell-and-buy swaps: the population for a branching test (`g1_facts.txt` F)
- Strict definition: a joker sale from a 5-joker board immediately followed by a joker shop buy (a pack pick can never
  follow a sale immediately, because OpenBooster comes between, so the strict count is shop buys only). G1,
  Antes 4-7: **an inferred 504** swaps in 215 of 300 games (Ante 4 239, Ante 5 181, Ante 6 68, Ante 7 16). The script's
  looser count (a sale, then the next joker buy or pick in the visit): 579; not an upper bound on useful replacements.
  Board size is inferred from the preceding blind's end board plus buys, picks and sales; other joker creation or
  destruction is not tracked, and the only check (visit count = beaten blinds, off only in the 4 won games) does not
  validate the sizes. A branching test would select its cases from real pre-sale snapshots.
- shop06: the acquisition ban hurt, and most of the net loss fell in deals where a changed decision followed a sale
  (-85 / -94 / -74 net blinds vs -1 / -3 / -6); these are treatment-selected groups, not a causal split (Sol results
  r1.4). Nothing yet measures a swap against keeping the old joker.
- Feasibility: the Rust engine's `Game` has `clone()` and the project already scores on clones (`scripts/rust_score.py`
  lines 12-41: "live.clone()", "stepped clone"). **Open:** whether a clone carries the shop's random streams; a
  branching test must prove that the unbranched clone replays the recorded game. Even then, two branches that act
  differently consume random streams differently and can see different future offers, so the test must also define
  how the branches' randomness is coupled.

## 6. Joker reordering: code facts
Full report with file:line: `rust_port/shop07/facts/reorder_code_facts.md` (read-only sub-agent). Items marked
(checked) were re-read here.
1. **Unmasking alone cannot teach the head which swap to make.** The swap entries (type 15 move left, 16 move right; entity = the joker
   that moves) are already in the shop table, after every other shop action. But the shop head scores each row from
   that row's features, its key embedding and a shared context (`scripts/shop_head.py` lines 4-14, checked), and the
   row describer skips every type outside 5..14 (`native/crates/balatro_native/src/shop.rs:709-711`, `const REROLL 5`,
   `PICK 14` at lines 34, 41; Python `scripts/rust_shop_view.py:328-329`; checked). **Every swap row within the first 32
   rows is all zero, so those swaps get the same logit** (rows past 32 get -1e8). Mask-only unmasking is technically
   possible: the head could then learn when to swap at all (the swap group against other actions) but not which joker
   to move or which way. The table also lists each neighbouring exchange twice (joker i right = joker i+1 left;
   `table.rs:155-159`), which matters for swap probabilities and caps.
2. Learned choice between swaps needs action-specific information in the swap rows and a checkpoint-compatible way to
   add it. Options include new type columns with a wider input layer, encoding direction in existing columns, or a
   separate swap scorer; the effort of each is not measured. Migration has two separate gates: (i) with the **old** mask,
   the migrated models give the same logits and actions as the shop04c finals on recorded states; (ii) with the **new**
   mask, measure how many decisions change, the swap probability and ties. Zero-initialised new weights alone do not keep
   play unchanged once swaps are legal (swap logits enter the distribution, and filling a swap's existing key or entity
   columns activates trained weights); exact identity under the new mask would need an explicit gate.
3. Masks: two places hide the idle types, the Python `RunWrapper` (`scripts/balatro_wrappers.py:258-262`, checked; used
   by evaluation) and the Rust `wrapper_mask` (`native/crates/balatro_native/src/table.rs:226-243`, checked; used by
   training, no flag). Both need the same new shop-only option (the owner asked for shop reordering, not swaps during
   hand play), a parity test and a Mac rebuild.
4. Phases: our table lists swaps in `shop` and `selecting_hand`, not in pack openings. A swap costs no money and draws no
   random number, but it is a full step (-0.02 reward; counts toward the 600-step cap).
5. Rows past 32 get logit -1e8 (`shop_head.py:139-140`); swaps come last in the table, so with 6-7 jokers some could fall
   past the cap (estimated maximum about 33 rows; not measured).
6. Order matters in the engine: jokers score left to right (`scoring.rs:517-575`); Blueprint copies the joker to its
   right, Brainstorm the leftmost (`joker/mod.rs:299-321`); Ceremonial Dagger destroys the joker to its right.
7. Stall room: no per-visit cap exists for the agent's shop; jackdaw's own cap (10 free moves in a row, "enough to put
   five jokers in any order") is turned off in our envs. Panel games average about 104 steps, so about 400 steps of
   room. run01's stall was 396 hand sorts in a row, not joker swaps.
8. Code touched by a change: AM's search rule would count swaps as actions; the panel cache identity includes the
   flags (`rust_shop_panel.py:104-127`), so a new flag or version keeps caches apart, and silent reuse is a risk only if
   behaviour changes without one; `evaluate.run_panel` / `reevaluate` pass flags by position; about
   six tests assert the current mask. Shop C, the baselines and the recorder are unaffected (the recorder already saves
   order).
9. No model has ever had a gradient through a swap (masked since run02); shop C's labels contain no swaps, so no teacher
   exists for them.
10. Pinned jokers would make a swap refused (our envs raise on refusal); Red Deck / White Stake is assumed not to deal
    them (not checked).

**Consequence for the plan.** Two different things are called "reordering": (a) a scripted order rule applied at shop
exit (no action-space change, no training, testable on the shop04c finals after a small build); (b) a learned reorder
action (action-specific swap information, a checkpoint migration, a Rust + Python build, a swap cap, training). The
effort of (b) is not measured; it is larger than (a). A paired result for (a) measures **that specified rule** (its
handling of copy jokers, Dagger, editions, move costs and timing), not the most order could be worth nor what a trained
policy could learn. Limits of (a): it needs a small build too, since the panel driver asserts
that a scripted decision is legal under the mask (`scripts/rust_scripted_shop.py`, `assert mask[a]` in the decision
loop) and swaps are masked, so the rule's own swaps need an exception, and the arm needs its own entry in the panel
cache identity (`scripts/rust_shop_panel.py` `identity()`, the pattern AF and AM use). A sort also changes the joker rows
the policy observes, so it measures "order plus the policy's reaction to the new order", not scoring order alone.
If the rule moves jokers through ordinary swap steps, it needs a move bound and correct step bookkeeping; editing the
board directly would be a different intervention needing its own parity proof. Neither (a) nor (b) delivers much copy-
joker value while the agent buys Blueprint 4 of 40 and Brainstorm 5 of 27 affordable times.

## 7. Cost on the Mac
- Training: shop04 trained 6 copies x about 1M new steps (from 2,002,432 to 3,003,392 uninterrupted; the recovered shop04c_s2 ended at 3,002,992; shop04 pre-registration
  "Step counter") in 3 lanes side by side at 558-593 steps/s per lane (campaign rows 2026-11-10T13:09-14:12Z): about
  1 hour wall for the 6 copies, one crash recovery included. A two-arm pass of 3 copies x 1M each is about 1 hour wall
  on the same layout, before panels and before any new feature's speed cost.
- Panels: shop06's AF play, 3 copies x 300 deals with the recorder on, took 436 s wall (campaign row 2026-11-11T08:23:54Z);
  round 7 Q4 had estimated about 11 minutes per row.

## 8. Recorder data in git
- The four shop06 recorder folders are 81 MB in the working tree (`du`); the 39 blobs are 80.7 MB raw and 4.5 MB on
  disk in git's packs (`git cat-file --batch-check %(objectsize:disk)`). The handoff's "about 64 MB" undercounts.
- `blinds.csv` is most of it (16.4 of 21 MB in G1): two full board JSONs per blind.
- The recorder now runs in every arm, so a pass with 6-9 panel rows adds about 120-190 MB raw (roughly 7-11 MB packed).
- Local tracking state on 11 Nov 2026 (about 08:40Z, HEAD 8f243cf): no remote-tracking ref for this branch in
  `git branch -r`, 541 commits ahead of local `main`; the handoff records "Nothing pushed". This does not prove what
  exists on the remote. GitHub
  refuses single files above 100 MB and warns above 50 MB; no current file is near that (largest 16.4 MB).

## 9. Open, not determinable from the files
1. How much score a managed joker order adds on these boards (needs games: a test-time sort or a training arm).
2. How the shop04c finals behave when the swap actions are unmasked: today all swaps share one logit (section 6.1);
   its starting probability needs one forward pass on recorded shop states. A left/right loop is a stall, so any arm
   needs a per-visit cap.
3. Whether better late hand play would rescue the close losses (needs games: e.g. lookahead hand play at Antes 5-8).
4. Whether an engine clone repeats the original game's future (needs one identity test).
5. Whether any real shop table puts swap rows past row 32.
