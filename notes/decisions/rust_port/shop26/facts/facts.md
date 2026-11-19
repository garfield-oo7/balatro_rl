# shop26 facts: joker order inside training (Round 26)

Planning thread, 19 Nov 2026 (from about 13:40 SGT). Branch `joker-order-training-plan`, started from
`origin/jackdaw-rust-upgrade` at 4173c0038. Read-only work: no builds, training or games. Paths are relative to the
repository root unless absolute. **Verified** means I read the line or ran the command. **UNVERIFIED** marks the rest.

**Name.** shop25 is Round 25 (handoff top). Round 23 was shop22 and Round 24 a facts pass with no shop number
(`notes/decisions/handoff.md`, heading "Current: disk review CLOSED ... next = Round 23 (shop22)"; campaign log row 2026-11-17T18:13:28Z). The next free name is **shop26 (Round 26)**:
`grep -rn "shop26\|round26" notes/` finds nothing.

**The owner's decision** (`notes/research/training_review_2026-11-19/owner_decision_joker_order.md`): option (a), the
joker-order rule AO runs inside training as a free, automatic reorder at each shop exit. Option (b), learned swaps, is
the follow-up if copy-joker buying does not rise.

---

## F1. A reorder inside the native training loop at no cost

### F1a. What every native step does today (verified)
- `NativeEnv::step` (`native/crates/balatro_native/src/native.rs:177-225`) runs, for any table entry:
  `ws.run.before_step` (agent-step counter and action counts, `obscompat.rs:470-479`), `base.step` (the engine step;
  `step_count += 1`, `truncated = step_count >= max_steps`, `env.rs:239-241`), `ws.obs_compat.apply` with the step's
  action type, `ws.run.after_step` (reward starts at `R_STEP = -0.02`, `obscompat.rs:78, 500`), the hand-summary score
  check and the shop-row over-cap counter (`native.rs:339-346`).
- The comment on `before_step` says it plainly: "`scripted` is never set in the envs ported" (`obscompat.rs:470`).
  So there is **no native API that marks a step as scripted**, as `shop08_plan.md` section 3.6 said (`:203-209`).
- The Python route has one: `RunWrapper.scripted` (`scripts/balatro_wrappers.py:36-40, 228, 370, 379`): a scripted step
  carries reward 0 instead of -0.02 and is not an agent step. AO's evaluation executor sets it and raises the inner
  env's cap by one per swap (`scripts/joker_order_rule.py:33-41, 356-403`; the cap raise at `:401`).

### F1b. What the Spectral layer's rollout contract gives (verified, `scripts/spectral_layer.py:17-23, 270-302`)
- A `VecEnvWrapper` around `NativeVecEnv`. Scripted steps run after an executed policy action and before its
  observation goes back to PPO; PPO never stores a scripted action or log-probability. Scripted rewards are summed into
  the same policy transition.
- It handles a scripted step that ends the game: `done`, `terminal_observation`, `TimeLimit.truncated`, episode info,
  and `reset_one_arrays(i)` (the vector's own autoreset) (`:285-293`). A `MAX_DRAIN = 64` guard fails loudly on loops.
- **What it does not give:** its scripted steps "carry the native per-step reward (-0.02) and count toward the engine's
  600-step cap, both disclosed" (`:22-23`). It uses the ordinary `step_one_arrays`.
- The per-env calls a layer needs exist: `phase_of`, `snapshot_of`, `table_of`, `mask_of`, `step_one_arrays`,
  `reset_one_arrays` (`scripts/native_vec_env.py:180-205`; `spectral_layer.py:336-342`).
- Two other training layers act on the agent's own choice: shop05's `SearchLayer` (masks NextRound,
  `scripts/shop_search_rule.py:131-191`) and shop08's `SwapLayer`. Both share one implementation with the evaluation
  route "so the two routes cannot drift" (`shop_search_rule.py:3-4`). No layer carries state a recovery must restore
  except the Spectral layer's nudge counters (`train_ppo_baseline.py:768-778`).

### F1c. What is missing, and what it would take
1. **A scripted native step.** A new call (working name `step_one_scripted(i, a)`) that runs the same stack as
   `step` but: reward without `R_STEP`; no `agent_steps` or action-count increment; the step not counted toward the
   600 cap (as the evaluation route's `_max_steps += 1`). It changes `native/` (`obscompat.rs` RunWrapper,
   `env.rs` step count, `native.rs`, `py_vec.rs`). Open detail: whether the shop-row over-cap counter
   (`native.rs:346`) should count the observation after a scripted swap. The Python route counts it (the
   wrapper's `_augment` sees every step); parity says count it.
2. **Where the reorder sits.** At evaluation AO fires when the network's choice is NextRound in a shop of Antes 3-8,
   then plays that NextRound (`joker_order_rule.py:4-7`). The training twin: in `step_async`, for each env whose
   sampled action is NextRound in a shop in scope, read the snapshot, compute AO's target, play the swaps with the
   scripted step, re-resolve NextRound from the new table (its index must be unchanged; NextRound is type 6, ahead of
   the swap types 15/16 in the table, `table.rs:142-170`), then let the vector step all envs. PPO stores the NextRound
   it sampled, with its own log-probability, and that NextRound is executed: the rollout contract holds.
3. **A swap that ends the game.** A joker swap in the shop cannot win, lose or score. With the scripted step outside
   the cap, it cannot truncate either. The evaluation executor asserts that no rule swap ends the episode
   (`joker_order_rule.py:403`); the training layer should assert the same and fail loudly, rather than carry the
   Spectral layer's terminal and reset branch. If the cap were left counting, a swap at step 599 would truncate the
   game before NextRound (`shop08_facts.md:277-279`, quoted in `shop08_plan.md:207-209`), and the layer would need
   that branch.
4. **No state to save.** AO is a pure function of the board (`joker_order_rule.target`, `:290-297`): no random
   numbers, no counters across steps. A recovery needs no sidecar, as for `SwapLayer` (`train_ppo_baseline.py:776`).
5. **Table random numbers.** After each swap the native env rebuilds its action table (`native.rs:193`), which may
   draw from the table RNG only when card combinations exceed the budget (`table.rs:75` `subsample`; Rust test `subsample_draws_only_over_budget`, `:371`). In the shop no card
   combinations are listed, so I expect no draw. UNVERIFIED at runtime; a test should assert the RNG state is unchanged
   by a shop swap.

## F2. Cost of AO's target order in training

Measured on the Linux box, one core (`taskset -c 0`), with the native extension built 11 Nov in the
`jackdaw-rust-upgrade` worktree (older than today's source; it serves for timing only). Script and output:
`rust_port/shop26/facts/ao_timing.py` and `ao_timing.out` (the table below is the first run; the saved rerun agrees within 5%).

| Piece | Median | Max |
|---|---|---|
| `target()` on 2 / 3 / 4 jokers | 0.01 / 0.03 / 0.12 ms | |
| `target()` on 5 jokers (120 orders) | 0.72 ms | 0.91 ms |
| `target()` on 6 jokers (720 orders, only with a Negative) | 4.70 ms | 7.40 ms |
| `snapshot_of(i)` (JSON of 45 KB, parsed) | 0.92 ms | |
| `table_of` + `mask_of` | 0.07 ms | |
| one `step_one` (engine step with the full observation) | 0.11 ms | |

- Firings per game: shop07 counted 2,800-2,937 AO firings in 300 games per copy, about 9-10 per game
  (`notes/research/training_review_2026-11-19/joker_ordering.md` section 4, citing `shop07/results/ao_exposure.txt`).
- Estimate per training game: about 10 firings x (snapshot 1 ms + target about 1 ms + a few swaps) plus a phase and
  table check at each shop step, about 25 ms. A training game is about 110 steps (`improvements.md` section 4) at
  786-821 steps/s per lane on the Mac (`handoff.md`, shop20 section: "waves of three lanes 62 min (786-821 steps/s per lane)"), about 0.14 s. **Estimate: 10-20% slower training**, so a
  +1M lane goes from about 21 to about 23-25 minutes. UNVERIFIED until the smoke measures it; the Mac is faster per core
  than this Linux measurement.
- A native port of `target` would remove most of this but needs the 51-joker value table (`joker_order_rule.py:123-152`)
  in Rust and a parity test against the Python rule. Not needed at this cost; Python keeps one implementation shared
  with evaluation (the shop05 precedent).

## F3. AO's scope and limits as they would apply in training (verified, `scripts/joker_order_rule.py`)
- **When:** phase `shop`, Antes 3-8 (`ANTES`, `:53`; ante read as `round_resets.ante`, so the shop after the Ante 2 Boss
  is Ante 3, `:4-6`), at the network's NextRound, once per exit. Packs and blinds are untouched.
- **No-op boards**, in this order (`noop_reason`, `:218-230`): fewer than 2 jokers, more than 6, any pinned joker,
  Ceremonial Dagger, Baseball Card. A face-down joker raises an error (`:364-365`); in a shop no joker is face down
  (Amber Acorn flips jokers during its blind). UNVERIFIED that no shop state can hold a face-down joker.
- **S:** the Mult of a plain hand walking the jokers left to right from Mult 4 (`surrogate`, `:252-270`): Holographic
  +10 first, then the joker's own +Mult or xMult, then Polychrome x1.5. 23 +Mult and 28 xMult jokers are valued
  (`VALUES`, `:123-152`); others are neutral. Conditional jokers count as triggered. Blueprint copies its right
  neighbour, Brainstorm the leftmost; a copier gains S only when its chain ends on a +Mult or xMult joker
  (`copy_target`, `:234-249`). So a Blueprint beside chips or money jokers only (Castle, Runner, Bull, Rocket) stays
  where it is: S cannot see its value.
- **Order choice:** max S, then Polychrome non-copiers leftmost, then fewest swaps, then a fixed tie-break (`:290-297`).
  On a tie in S the board is left as it is.
- **Why Ante 3:** no stated reason found. shop07's plan sets "Antes 3-8 ... Antes 1-2 are left alone"
  (`notes/decisions/shop07_plan.md:31-33`) with no argument; its facts note "Boards are full from Ante 3: 4.85-5.06
  jokers at blind entry, Antes 3-8" (`shop07_facts.md:32`). Probable reason (my inference): the measured boards were
  Ante 3-8 boards, and early boards are small. UNVERIFIED.
- **What starting at Ante 1 would change:** in training, boards of Antes 1-2 would also be ordered. Evaluation would
  then differ from training in Antes 1-2 unless the evaluation arm also changes, which would be a second change and
  break pairing with every recorded AO row. How many Ante 1-2 exits AO would change is not measured. Blueprint and
  Brainstorm cost $10 and are Rare (rarity 3; `~/.cache/jdrust/src/crates/jackdaw-data/src/generated.rs:4201-4213`
  and the `j_brainstorm` entry), so early holds should be few; F4 has the records.

## F4. Copy-joker behaviour of the current agents (records on disk, no new games)
Gathered by an Opus 5.5 sub-agent from committed `data/` records and `archive/` (read-only). Full note, scripts and
outputs: `rust_port/shop26/facts/copy_jokers/` (`copy_jokers.md`, `copy_facts.py`, `exit_offers.py`, `sizing.py`,
`extras.py`, each with its `.out`). "Net" = the network's own action (`rule` column empty in `events.csv`).
I re-counted one cell by hand: `data/shop19_fresh950000/shop_baseline/shop19fa_s1+ov2+shopAO/events.csv` has 10 net
shop BuyCards of Brainstorm at Antes 3-8 and 9 at Antes 4-7, matching `sizing.out`, plus one Buffoon-pack pick at Ante 3
that the sub-agent's count leaves out (it counts shop buys only).

1. **No offer log for any shop13c arm.** `events.csv` lists actions, not offers; `offers.csv` exists only for shop04c
   folders (`--offer-log`, shop05). The flag still exists (`scripts/rust_shop_panel.py:258, 331-348`). The one shop13c
   offer source is Round 24's 8,764 exit snapshots (R arm, Antes 4-6, 1,350 games), which show only the final roll's
   unbought offers. There, Blueprint was affordable and unbought at the network's exit 41 times; the network bought
   Blueprint **0 times** in those 8,764 visits; rule R then bought 28 of the 41. Brainstorm: 7 of about 21 (lower bound).
2. **Buys.** The network almost never buys Blueprint: 4 net buys in 900 panel games of its own shop, 8 in 3,000 AO games
   on 970000+, 0-2 per 1,000 games for each of the 18 shop19 copies. Brainstorm: 6-64 per block, mostly in Antes 1-3;
   0 at Ante 8.
3. **Holds.** Blueprint is on about 0.2-0.5% and Brainstorm on about 2.5% of Ante 4+ blind-entry boards. Games holding
   either at an Ante 4+ blind entry or AO exit: 31-33 of 900 (panel), 75 of 3,000 (970000+ AO).
4. **The network sells the Blueprints rule R buys:** 19 of 28 in a later shop, 14 of them at the very next shop, although
   AO had placed every one of them to copy a joker (28 of 28 copied nothing before AO, 0 after) (`rao_track.csv`,
   `extras.out` a). This fits a network that learned in training that Blueprint is worth little.
5. **Position without AO** (panel, own shop, the only arm showing the network's own order): about 1 in 6 copier
   placements at Ante 3+ blind entries copy nothing by position (Blueprint rightmost 5 of 31 entries in 2 games;
   Brainstorm leftmost 37 of 226 entries in 6 of 30 games). Small counts.
6. **AO does not fix every copier.** Under the engine's rules, Brainstorm still copied nothing after AO in 28-61% of the
   firings where it did before (for example 92 -> 44 of 545 on 970000+ AO). AO keeps the order when its score S ties,
   and S gives no value to conditional per-card jokers (Scary Face, Smiley, Fibonacci) or to chips and money jokers.
   Example: deal 950666 (shop19fb_s1), Brainstorm leftmost for 7 exits, S 4 before and after.
7. **Between-copy spread** (net shop buys of either copier per 1,000 games, arm AO, 1,000 deals per copy):
   9 shop19 F copies Antes 3-8 mean 20.7 (sd 9.1), Antes 4-7 13.8 (6.2); all 18 shop19 copies 19.1 (8.2) and 12.6 (5.2);
   games holding either 30.3 (11.4). The parent (lineage) drives the spread: parent means 9-10 for s1/s2 against 18-21 for
   s3. Within a parent the sd is about the counting floor (3.5-3.9 against sqrt(12.6) = 3.5).
8. **Rule "C":** no shop13c record has a scripted-shop-C arm. The owner-habits rule (OH, part c) sold Brainstorm 18
   times to make room for an xMult buy; it never touched Blueprint.

**What this means for training with AO.** PPO learns from the actions it samples. At about 0-2 Blueprint buys per 1,000
greedy games, a training copy may buy Blueprint only a few dozen times in +1M steps (about 9,000 games; the sampled
policy buys somewhat more often than the greedy one, by an amount not measured). AO can show Blueprint's value only in
those games. Brainstorm is bought about ten times as often and is the copier the readout can see.

## F4b. How likely the sampled policy is to acquire a copy joker (measured 19 Nov, no games)
Full note, scripts and outputs: `rust_port/shop26/facts/buy_probability/` (Opus 5.5 sub-agent). Each of Round 24's 8,764
saved shop exits was rebuilt in the evaluation stack and read by the copy that played it; the rebuilt network's top
choice was NextRound at 8,764 of 8,764 exits, as recorded. I recomputed the headline rows from `probes.jsonl`.

| At exits with the joker on offer and affordable (Antes 4-6) | Blueprint (41) | Brainstorm (14) |
|---|---|---|
| Full board | 39 of 41 | 14 of 14 |
| Total P(sell a joker), median | 1.5e-3 | 1.7e-2 |
| P(buy it) once a slot is free (after the most likely sale), median | **2.5e-4** | **0.49** |
| Gap to the network's best action then | **-8.0 nats (about 1/3,000)** | 0 (it is the best action) |
| P(acquire) = sale then buy, or a direct buy: median / mean / max | 1.4e-7 / 6.3e-5 / 8.8e-4 | 1.6e-3 / 0.081 / 0.38 |

- **Blueprint is blocked twice:** the network rarely sells to make room, and with room it still ranks Blueprint about
  3,000 times below its best action. Brainstorm is its top choice once a slot is free; only the sale is in the way.
- Expected sampled Blueprint acquisitions by this late route in +1M steps (about 9,000 games): **about 0.03** for the
  shop13c finals (offer rate 0.030 per game, a lower bound; ten times more offers gives 0.3).
- Two shop19 plain continuations read on the same states: shop19fa_s1 raised P(buy Blueprint | slot free) by about 30x
  (median +1.49 log10, n 13); shop19fb_s3 did not move (-0.10, n 14). Plain training can move it by chance; the
  between-copy spread of this readout is not yet known.
- Not measured: Antes 1-3 (where most free-slot Blueprint offers fall) and Buffoon packs. Brainstorm's row is biased
  low (the 7 offers the network did buy are not in the sample).

**Consequence.** PPO cannot learn Blueprint's value from experience it never samples. AO in training makes a held
Blueprint useful but puts no gradient on the buy; the fix has to act on the sale-then-buy decision itself (a feature
the buy can read, or teacher labels), with AO in training so that the bought joker then pays off.

## F4c. Spread of the probe readout across trained copies (19 Nov, records and saved states, no games)
`buy_probability/spread.py`, `spread.jsonl`, `spread_summary.py`, `spread_summary.out`: every shop19 F and R copy of
lineage K read the same copy-joker exits as its parent (13-14 Blueprint and 2-6 Brainstorm exits per lineage).
- Median log10 P(buy Blueprint | slot free): parents -4.15 / -3.70 / -2.81; the nine F copies -1.79 to -3.81. Shift
  from the parent: F mean +0.67 (sd 0.85, range -0.11 to +2.37); R mean +0.39 (sd 0.91). All six lineage-1 copies rose
  by +1.0 to +2.4; lineages 2 and 3 moved little.
- Pooled within-lineage sd of the level: 0.44 (F) and 0.59 (R) log10 units. With 3 copies per arm (one per lineage) a
  difference between arms has SE about 0.4-0.5, so a shift of 1.5 log10 or more can be read; a taught policy
  (P near 0.1 to 1) sits 1.5-3 log10 above these controls.
- Brainstorm: every copy already at -1.1 to 0.0; within-lineage sd 0.16.
- Limit: 41 Blueprint states in all, from Antes 4-6 exits of one arm. A larger held-out set is part of the plan.

## F4d. Copy targets AO cannot see (19 Nov, records only)
`ao_targets/count_targets.py`, `count_targets.out`.
- The engine marks 121 jokers `blueprint_compat` (jackdaw-data `generated.rs`); AO's value table holds 51 of them.
  **68 copyable jokers are outside the table**: chips (Blue Joker, Banner, Ice Cream, Stuntman, Runner, Castle, Square,
  Bull), per-card and held-card (Baron, Photograph, Fibonacci, Smiley, Scary Face, Even Steven, Odd Todd, Shoot the
  Moon, Triboulet, Idol, Bloodstone, Arrowhead), retriggers (Mime, Hack, Sock and Buskin, Dusk, Hanging Chad), money
  (Mail-In Rebate, Business Card, To-Do List) and others. The owner's observed targets Baron, Mail-In Rebate and Space
  Joker are among them.
- shop13c finals, arm AO, 970000-970999 (3,000 games): 597 AO firings hold a copier (84 games); at 565 (95%) a copyable
  joker outside the table is on the board. The copier copies nothing after AO at 48 firings, and at all 48 a
  copyable joker outside the table was on the board. Nine shop19 F copies (9,000 games): 1,805 copier firings in 285
  games; idle after AO at 246, of which 243 (99%) had such a joker.
- So nearly every "copier copies nothing after AO" case is AO's own blind spot, and rule R, which scores each board in
  AO's order (`replacement_rule.py` docstring), inherits it.

## F5. Can the network see the order it will play with?
- `obs["joker"]` is 5 rows of 15 numbers, the held jokers in board order; rows past 5 are dropped
  (`native/crates/balatro_native/src/types.rs:15` `MAX_COUNTS = [8, 5, 2, 10, 5]`; `env.rs:72-85` `encode_base`).
- Column 9 of each joker row is the position, i / 20 (`~/.cache/jdrust/src/crates/jackdaw-env/src/observation.rs:
  689-716`, `encode_jokers`; a face-down joker keeps only the position, `:694-695`). Verified in source.
- Obs v2 does not touch the joker rows: `native/.../public.rs` reads jokers only for its gates (face-down joker
  `:290`; tally suppression `:32, 327-328`). Verified in source; no runtime print (random play never reached a
  shop with jokers).
- Joker identity is one scalar per row (column 0, key index / number of keys; `scripts/shop_head.py:133` rebuilds the
  key from it). The shop head reads the flattened joker rows (so position and identity together) plus a pooled sum of
  key embeddings, which ignores order (`shop_head.py:14-15, 133-136`).
- **What this means for option (a):** with AO in training the network does not have to learn order. It has to learn
  that buying Blueprint or Brainstorm makes the board stronger, which the pooled key embedding can express. The
  observation after the reorder shows the reordered board.
- A 6th joker (Negative) is invisible to the network, but AO orders it (n <= 6).

## F6. Measurement design the project can afford

### F6a. The noise numbers (shop19, verified in `notes/decisions/handoff.md`, section "Current: shop19 CLOSED", and `rust_port/shop19_plan.md`)
- Unit: the training copy; y = a copy's mean blinds over 1,000 fresh deals with arm AO. Copy-mean sd
  **s = 0.144 (95% CI 0.103-0.237)**, of which training noise sigma_train about 0.094.
- Budget: 15 copies per arm for +0.15 at 80% power (40 at the CI's upper end); 3 copies per arm read about +0.33.

### F6b. Half-widths and detectable effects (my arithmetic from s = 0.144; lineage as a block, as shop19)
| Copies treatment / control | SE | df | 95% half-width | effect seen 80% of the time |
|---|---|---|---|---|
| 3 / 3 (one per lineage) | 0.118 | 2 (paired by lineage) | about 0.5 with t(2); shop19 quotes about 0.33 | about 0.6 |
| 9 / 9 | 0.068 | 12 | 0.148 | about 0.21 |
| 15 / 9 | 0.061 | 18 | 0.128 | about 0.18 |
| 15 / 15 | 0.053 | 24 | 0.109 | about 0.15 |

### F6b'. Sizing of a copy-joker readout (from F4 item 7; `copy_jokers/sizing.out`, my arithmetic)
Net copier acquisitions per 1,000 games, Antes 3-8, lineage-blocked as shop19 (cells = recipe x lineage):
| Groups used for the within-cell sd | pooled within-cell sd (df) | SE at 15 vs 15 | 95% half-width (t 24) | effect seen 80% of the time |
|---|---|---|---|---|
| 9 F copies | 4.99 (6) | 1.82 | 3.8 | 5.3 (about +26% of 20.7) |
| all 18 shop19 copies | 4.29 (12) | 1.57 | 3.2 | 4.6 (about +24% of 19.1) |
The within-cell sd is about the counting floor, so 2,000 evaluation deals per copy would shrink it by about 1.4x;
1,000 deals keeps the blinds design as shop19's. Games holding a copier: pooled within-cell sd 5.3-5.8, half-width about
4.0-4.3 on a mean of about 30.

### F6c. A control that already exists (verified)
- shop19 trained **nine plain +1M continuations of the shop13c finals on fresh training deals**: `shop19fa/fb/fc_s{1,2,3}`
  (PPO seeds K+50, K+60, K+70, `--reseed`; `rust_port/shop19_plan.md:21-28`). Files on Linux:
  `~/balatro_backup/from_mac/jru/shop19_work/run/runs/jackdaw_0.2.3+scoreapi.597d581/shop19f{a,b,c}_s{1,2,3}/`
  (`final.zip`, `manifest.json`, `ckpt/` every 50k steps, 149 MB each).
- Their manifest (shop19fa_s1): git commit 2de0f4876, native tree **b41afca8**, flags `--native --shop-actions
  --discard-menu --actions 640 --seed-in-prefix --obs-version v2 --reseed --resume-lr 1e-4 --resume-ent-coef 0.01`,
  n_envs 5, n_steps 512, batch 1024.
- Since 2de0f4876 the native tree is unchanged (`git rev-parse HEAD:native` = b41afca8...) and the training path changed
  only by the opt-in `--keep-ckpt` (`git diff --stat 2de0f4876 HEAD -- native/ scripts/train_ppo_baseline.py
  scripts/native_vec_env.py scripts/native_env.py scripts/shop_head.py ...`: 91 added lines in
  `train_ppo_baseline.py`, commit 10bb4ad99).
- So the nine F copies are plain continuations under today's code with the new flag off. They were trained on the Mac.
  Whether a flag-off rerun reproduces their 50k checkpoint bit for bit is UNVERIFIED (a gate in the plan).
- Their earlier evaluation was on 950000-950999 (spent); a fresh block needs a re-evaluation of the controls too.

### F6d. Costs (measured elsewhere; estimates marked)
- Training: three +1M lanes side by side on the Mac take about 21 min (`handoff.md`, shop19 section: "six waves of three +1M lanes 15:32-17:37 SGT (about 21 min each)"). With AO in the
  loop about 23-25 min (F2 estimate). On Linux one lane at a time (`AGENTS.md`); its native lane speed is not
  recorded in the notes I read: UNVERIFIED, estimate 20-25 min per copy.
- Evaluation, arm AO greedy: 18,000 games in 2 h 00 min and 24,000 in 2 h 52 min at W=12 on the Mac
  (`handoff.md`, shop19 section: "24,000 fresh AO games 2 h 52 min"; shop20 section: "fresh 18,000 AO games 2 h 00 min"), about 8,500-9,000 games per hour. Linux W=8: not measured for AO alone; shop22 Stage A
  ran 900 R/RB games in 28 min (`handoff.md` shop22 section). UNVERIFIED estimate 3,000-4,500 AO games per hour.
- Panel 300 deals x arms A and AO per new copy (AGENTS.md "After every training run"): 10,800 games in 1 h 19 min on
  the Mac for 18 copies (`handoff.md`, shop19 section: "10,800 panel games 1 h 19 min").

### F6e. Deal blocks (verified against the handoff)
- Unseen (`handoff.md`, shop22 section "Deals spent by shop22", then shop25's "Deals reserved by shop25" and `round25/chunks.tsv` up to 965249):
  922000-929999, 933300-940999, 944000-949999, 951800-951999, 952450-959999, 961250-961999, 962000-962999 (reserved by
  shop22, unused, "treat as unseen"), 963250-963999 (except shop25's 963000-963059, 963100-963249), 965250-969999,
  971000-974999, 976100+.
- Deal blocks for shop26: see the plan's section 11 (an earlier proposal here, 966000-966999, is withdrawn: it sat
  next to shop25's block).

### F6f. Disk (estimates)
- A copy kept with `--keep-ckpt 2`: final.zip 7.4 MB plus two rolling checkpoints and one per million steps, about
  30 MB (shop19 copies kept every 50k checkpoint: 149 MB each).
- Evaluation records: shop19's 24 fresh cells take 2.0 GB raw (`~/balatro_backup/from_mac/jru/shop19_work/run/notes/
  decisions/rust_port/shop19/results/out/fresh`, `du -sh`); its panel cells 0.9 GB for 36 x 300 games.

## F7. Tests this change needs under the project's rules
- It changes `native/` (a scripted step in RunWrapper, the step count, the Python binding) and the training env stack
  (a new layer in `train_ppo_baseline.py`). AGENTS.md's skill table: `blast-radius` before, `review-diff` after,
  `tdd` for the regression tests. `notes/minimum_tests.md` item 1 (unit tests of changed files), item 2 (one smoke of
  the real job), item 3 (pins), item 4 (panel validity), plus its last paragraph: a `native/` change needs the
  golden-record check, and AGENTS.md "Tests" says a `native/` change needs the clean-clone regression.
- Tests the change needs (draft):
  1. Flag off: training's argument list, manifest and the native step are unchanged (the golden records pass; a flag-off
     50k rerun of one shop19 F copy matches its checkpoint, or the plan trains new controls).
  2. `step_one_scripted` equals the Python route's scripted step on the same state: same game state hash, reward 0
     (no -0.02), agent steps and action counts unchanged, step count unchanged, cap not reached.
  3. Training layer on recorded shop states: the board after the layer's swaps equals `joker_order_rule.target` (the
     evaluation rule) for the same snapshot; no-op reasons match; NextRound executed with the stored action index.
  4. Rollout contract: PPO's stored action is NextRound; no swap action or log-probability enters the buffer; rewards
     of a firing transition equal the same transition without the layer; no done from a swap.
  5. The table RNG state is unchanged by a scripted shop swap (F1c item 5).
  6. Smoke: one short lane with the flag on: firings in Antes 3-8 only, `changed` share near shop07's, steps/s against
     a flag-off lane, manifest records the layer and module sha256.
