# Joker ordering: how it is handled today and what is known

Read-only research, 19 Nov 2026. Repo `/home/lostcase/personal_projects/balatro_rl`, checkout `main` at 221e5ee0e
(the work branch `jackdaw-rust-upgrade` is 49 commits ahead, all shop25 / hand-off work; the three files that define
joker ordering are identical on both branches; `scripts/rust_scripted_shop.py` differs, so its line numbers below are
for `main`). Paths are relative to the repo root unless absolute. "Verified" means
I read the cited line or ran the check myself. Anything else is marked UNVERIFIED.

## Short answer (plain language)

- In Balatro the jokers score left to right, so the order matters: a "+Mult" joker should sit left of an "xMult"
  joker, and Blueprint / Brainstorm copy a neighbour by position.
- The engine lets the player move jokers. **The trained network cannot**: the move actions exist in the action list
  but are switched off ("masked") for the agent. They were switched off after run01, where the agent learned to shuffle
  cards forever instead of playing (a "stall").
- Instead, a **fixed hand-written rule called AO** puts the jokers in a good order each time the agent leaves a shop in
  Antes 3-8. It runs **at evaluation only**, never in training.
- AO is worth about **+0.3 blinds per game** (five on/off contrasts on three sets of models, each interval above zero). It is part of every
  reference arm since shop07, including today's reference `LH2RAOa4`.
- One experiment (shop08) let the network learn to move jokers itself. It gave **no measured gain** over AO and the
  agent got into back-and-forth swap loops. Learned reordering is parked.

## 1. Can the learned policy reorder jokers itself?

**No, not in any current recipe.** The swap actions are present in the action table, and masked for the agent.

- Action types: SwapJokersLeft = 15, SwapJokersRight = 16 (`native/crates/balatro_native/src/table.rs:36-37`;
  `scripts/joker_order_rule.py:56`). Left(i) swaps joker i with joker i-1.
- The table builder adds joker-swap entries only in the phases `SelectingHand` and `Shop`, and only with 2 or more
  jokers (`table.rs:135` `joker_idle`, entries at `table.rs:155-160`).
- They belong to the "idle" group, types 15-20 (joker swaps, hand-card swaps, hand sorts): `table.rs:68-71`
  `is_idle`; Python `scripts/balatro_wrappers.py:78` `IDLE_ACTION_TYPES = frozenset({15, 16, 17, 18, 19, 20})`.
- The agent's mask clears every idle entry. Training route (Rust): `table.rs:234-244` `wrapper_mask`. Evaluation route
  (Python): `balatro_wrappers.py:269-274` (`mask_idle`, default True). Both restore the idle entries only if nothing
  else is legal, so the agent is never left without a move.
- Why masked: the run01 stall (AGENTS.md glossary "Stall", "Idle action"; `notes/design_ideas.md:112` "our wrapper
  masks joker swaps (since the run01 stall fix)").
- **The one exception, shop08r (closed):** a flag `shop_swaps` makes SwapJokersLeft legal for the agent in the shop
  only, at table index below 32, at most 10 swaps per shop visit (`table.rs:273-312` `swap_mask`;
  `scripts/shop_swap_rule.py:1-21`, `CAP = 10` at `:34`; trainer flag `scripts/train_ppo_baseline.py:449`). With the
  flag, each swap row is described to the shop head by a 63rd column `SWAP` (`native/crates/balatro_native/src/shop.rs:30-37`,
  `:709-744`). SwapJokersRight and all swaps during a blind stay masked even then (`shop_swap_rule.py:8-9`).
- `--shop-swaps` appears only in shop08 files (grep of `notes/decisions`: `shop08_plan.md`, `rust_port/shop08/...`,
  plus three refusal-smoke outputs of shop18 / shop19). The later lineage continues the **control** copy: shop10v is
  "shop08c's recipe plus `--obs-version v2`" (`README.md:72`), shop12c is the plain continuation of shop10v
  (`README.md:74`), and shop13 is "the shop12c copies continued" (`README.md:75`). So the shop13c finals used today
  were trained with swaps masked. I did not open the shop12 / shop13 launch commands themselves.
- Runtime check that the masked entries really are in the table: UNVERIFIED by me (my quick random-play probe never
  reached a 2-joker shop). The Rust unit test `table.rs:386-396` and the AO executor's own assert
  (`joker_order_rule.py:396-400`, "swap entry in the table" and "in the base mask") cover it.

## 2. The test-time rule AO (`scripts/joker_order_rule.py`, VERSION 1)

All verified by reading the file.

**When it fires** (`:4-7`, `:330-331`; call site `scripts/rust_scripted_shop.py:1460-1462`)
- Phase `shop`, Antes 3-8 (`ANTES = (3, 4, 5, 6, 7, 8)`, `:53`; the shop after the Ante 2 Boss counts as Ante 3).
- Only at the moment the network's greedy choice is NextRound (leave the shop). One firing per shop exit.
- The rule moves the jokers, then the driver plays NextRound without asking the network again.
- Untouched: Antes 1-2, pack openings, and everything during a blind.

**No-op cases** (`:9-11`, `:218-230`, checked in this order): fewer than 2 jokers (`lt2`), more than 6 (`gt6`), any
pinned joker (`pinned`), a Ceremonial Dagger (`dagger`), a Baseball Card (`baseball`). It also raises an error if a
joker is face down (`:364-365`).

**The score S it maximises** (`:21-31`, `surrogate` at `:252-270`)
- S is the Mult a plain hand would end with, walking the jokers left to right, starting from Mult 4 (`BASE_MULT`, `:59`).
- Per joker: Holographic edition +10 Mult first, then the joker's own effect (+Mult adds, xMult multiplies), then
  Polychrome x1.5 (`:60-61`, `:257-269`).
- Exact arithmetic with fractions, so ties are real ties (`:15`).
- Joker values come from a table of 23 +Mult jokers and 28 xMult jokers, read from the live joker's stored numbers
  (`VALUES`, `:123-152`). A joker not in the table is neutral: it does not change S (`:80-81`).
- **Conditional jokers are valued as if they trigger** (`:30`, `:117-118`), for example Jolly Joker's +8 for a Pair.
- Blueprint copies the joker to its right; Brainstorm copies the leftmost. Chains are resolved as the engine does: a
  copier never copies itself, a loop copies nothing, and a chain ending on a joker with no Mult effect copies nothing
  (`:23-26`, `copy_target` at `:234-249`).
- Out of scope of S: per-card effects, held-in-hand effects, chips, money, debuffs (`:31`).

**Choosing the order** (`:13-19`, `target` at `:290-297`): all n! orders are tried (at most 720 for 6 jokers). Keys:
1. S, highest.
2. P, Polychrome non-copy jokers as far left as possible (the owner's rule, `notes/decisions/design_ideas.md:2-4`).
3. M, fewest adjacent swaps from the current order.
4. R, a fixed lexicographic tie-break.
The current order is a candidate, so a board that is already best is left alone.

**How it moves the jokers** (`:33-41`, `fire` at `:356-425`): ordinary engine SwapJokersLeft actions, one step at a
time. The swaps are marked as scripted, so they are not agent steps, cost no step penalty and do not use up the
600-step cap. A refused swap stops the run.

## 3. Training, evaluation, or both? Which arms?

**Evaluation only.** AO has never run inside PPO training.

- The shop08 plan says so explicitly: "AO is not run inside training in either arm" and "in both arms training has no
  AO and evaluation has AO" (`notes/decisions/shop08_plan.md:200-209`). Reasons given there: one change at a time, and
  the training route has no way to mark a step as scripted, so each AO swap would cost -0.02 reward and count toward
  the step cap.
- `scripts/train_ppo_baseline.py` does not import `joker_order_rule` (grep: no match for `joker_order` or `jor.`).
- AO lives in the evaluation driver `scripts/rust_scripted_shop.py`, as the flag `ao=True` in the `ARMS` table (`:69-116`).
- Arms with AO on: `AO` (`:71`), `LH2AO` (`:77`), `OHAO`, `PAO`, `XAO`, `FAO`, `FSAO`, `OSAO` (`:81-89`), `AOS`
  (`:94`), `AOV` (`:97`), `LH2AOd16`, `LH2AOd4`, **`LH2AOa4`** (`:104`), `LH2AOa1`, `LH2AOa4only`, `LH2AOpk`,
  `LH2AOpk3`, `RAO` (`:111`), **`LH2RAOa4`** (`:112`), `RBAO`, `LH2RBAOa4` (`:115-116`). On the work branch
  `jackdaw-rust-upgrade`, shop25 adds `RRAO` and `LH2RRAOa4` (`ao=True, rr=True`; `git diff main jackdaw-rust-upgrade`).
- Arms without it: `A` (the network alone), `LH2`, `OH`, and the older scripted-shop arms.
- When other shop rules are present they fire first, then AO orders the resulting board, then NextRound
  (`rust_scripted_shop.py:1398-1462`; `notes/decisions/rust_port/shop21_plan.md:38`).
- One indirect link to training: the hand-play teacher labels for shop12 were recorded from games played with arm
  `LH2AO` (`scripts/lh_teacher.py:4`, `:103`), so those label states had AO-ordered boards. The PPO games themselves
  did not.
- Consequence to keep in mind: the network trains on boards in whatever order it bought them, and is evaluated on
  boards AO has reordered.

## 4. Measured effect

Unit: blinds beaten per game, paired on the same deals, mean of 3 training copies, 95% interval.

| Experiment | Contrast | Result | Source |
|---|---|---|---|
| shop07 (shop04c finals, pre-registered primary) | AO minus A | **+0.311 +/- 0.106 (CI +0.205 to +0.417), HELPS**; copies +0.337 / +0.277 / +0.320 | `notes/decisions/rust_port/shop07/results/ao_primary.txt` |
| shop08 (control copies, descriptive) | c_on - c_off | +0.313 (CI +0.220 to +0.406) | `notes/decisions/rust_port/shop08/results/eval/RESULTS.md` |
| shop08 (swap-trained copies, descriptive) | r_on - r_off | +0.302 (CI +0.194 to +0.411) | same file |
| shop10 / shop11 (shop10v finals, obs v2, descriptive) | AO minus A | +0.269 +/- 0.091 (CI +0.178 to +0.360) | `notes/decisions/rust_port/shop11/results/readout.txt` |
| shop11 (with lookahead hand play on, descriptive) | LH2AO minus LH2 | +0.337 +/- 0.118 (CI +0.219 to +0.454) | same file |

shop11 is the latest direct AO-on / AO-off contrast I found. The results folders of shop12-shop17 hold no "AO minus A"
line (grep of `notes/decisions/rust_port/shop1[2-9]/results/`); from shop14 on, AO is the control arm on the shop13c
finals, so **AO's own effect has not been re-measured on the shop13c finals** as far as I found.

Before AO existed, how did the network's boards look? "Joker order (key-only proxy): on late boards holding both
kinds, an xMult joker sits left of a +Mult joker 50% of the time; a random order would give 66%. Score effect of a
better order: not measured" (`notes/decisions/owner_questions.md:293`). Read: the boards were ordered no better than
chance, because the network had no way to order them.

Details from shop07:
- Means: A 13.92 / 14.17 / 14.37; AO 14.26 / 14.45 / 14.69 (`ao_primary.txt`; `data/jackdaw_0.2.3/eval_summary.csv:74-76`
  rows `shop04c_sK+shopAO`).
- Better / worse / same deals per copy: 42 / 5 / 253, 39 / 11 / 250, 45 / 9 / 246 (`ao_primary.txt`).
- Wins 10 vs 8 of 900: too few for a win-rate claim (`README.md:69`).
- How often it acts: the order changed at 155 / 158 / 173 of 2800 / 2871 / 2937 firings, in 96 / 91 / 98 of 300 games
  (`shop07/results/ao_exposure.txt`). README total: "the order changed at 486 of 8,608 shop exits" (`README.md:69`).
- Size of the change in S: over the firings that ran, S after / before had mean 1.023-1.026 and median 1.000; the
  share of firings that raised S was 0.053-0.056 (`shop07/results/ao_readout.txt`).
- No-ops: Baseball Card 54 / 20 / 45 firings, Dagger 8 / 0 / 0, more than 6 jokers 0 / 0 / 4, pinned 0 (`ao_exposure.txt`).
- Copy jokers were rare: 50 / 46 / 102 firings held one; "copying nothing" fell from 9 to 4, 6 to 1, 17 to 5 (`ao_readout.txt`).
- Where the gain shows: blind pass rates up at Antes 4-7, and more games reach late antes, for example copy 1 Ante 7
  blinds 101/135 with AO against 77/102 without (`ao_readout.txt`).
- Caveat recorded with the result: "gain includes the policy's reaction after a swap, not pure scoring" (`README.md:69`;
  `notes/decisions/owner_questions.md:331`).
- Lab notebook: entry 47, `site/lab_notebook.html:1648` (`id="shop07-joker-order"`).

Learned reordering, shop08 (entry 48, `site/lab_notebook.html:1698`):
- Primary shop08r minus shop08c, both with AO on: **-0.040 (CI -0.345 to +0.265), NO MEASURED READING**; copies
  +0.410 / -0.353 / -0.177 disagree in sign (`shop08/results/eval/verdict.txt`).
- Without AO: -0.029 (CI -0.317 to +0.259). Interaction -0.011 (CI -0.128 to +0.105) (`RESULTS.md`).
- Agent swaps 1143 / 495 / 178; undos 470 / 163 / 60 = 41% / 33% / 34% of swaps (`RESULTS.md`).
- Every undo sits in a visit that hit the cap of 10: the agent makes 2-3 moves, then swaps the same pair back and
  forth until the cap (`notes/decisions/shop09_facts.md:31-40`; `owner_questions.md:404`).
- By AO's yardstick the agent's kept moves never raised S; in visits without buys 8% / 12% / 0% left a lower S, which
  AO then repaired (`shop09_facts.md:59-68`).
- Before training, the untrained swap rows were picked greedily in 85% / 66% / 70% of shop states that offered one,
  so amendment AM1 added a learnable swap offset starting at about 2% (`owner_questions.md:384-389`).
- Owner decision, 13 Nov 2026: "Learned reordering parked; AO stays on at evaluation; no cap raise; undo mask + S
  feature a later candidate" (`owner_questions.md:425`).

Later arms that keep AO in both sides (so they do not measure AO, but show it is the standing baseline):
- shop11: LH2AO minus AO +0.420 +/- 0.122 (CI +0.298 to +0.542) (`shop11/results/readout.txt`).
- shop20: LH2AOa4 minus LH2AO +0.160 +/- 0.077 (CI +0.084 to +0.237) (`README.md:82`).
- shop21: LH2RAOa4 minus LH2AOa4 +0.340 +/- 0.086 (CI +0.254 to +0.426); "LH2RAOa4 is the new reference" (`README.md:83`).

## 5. Does the observation show the joker order?

**Yes, in two ways, for the first 5 jokers.**

- `obs["joker"]` is 5 rows of 15 numbers, the held jokers in board order (`scripts/native_env.py:32`;
  `native/crates/balatro_native/src/types.rs:15` `MAX_COUNTS`).
- Column 9 of each row is the position, i / 20 (jackdaw source
  `/home/lostcase/personal_projects/jackdaw-wt/score-api-023/crates/jackdaw-env/src/observation.rs:927-954`; the same
  encoder for shop rows at `native/crates/balatro_native/src/shop.rs:418-454`). So jokers 0-4 read 0.00, 0.05, 0.10,
  0.15, 0.20. Runtime print of this column: UNVERIFIED (read in source only).
- The shop head's input includes the flattened joker rows, so it sees the order (`scripts/shop_head.py:136`). Its
  pooled joker-key embedding is a sum, which ignores order (`shop_head.py:14-15`, `:133`).
- A 6th joker (a Negative) is not in the observation; rows past the cap are dropped (`native/.../env.rs:70-78`).
- A face-down joker (Amber Acorn boss) shows only its position, nothing else (`shop.rs:421-424`).
- Seeing the order is not the same as being able to change it: with swaps masked, the order is information the
  network can only react to.
- Obs version: today's agents play on obs v2. I read the base encoder only. `scripts/obs_version.py` has no line
  mentioning jokers and `scripts/public_view.py` gates score channels, not the joker rows, so I expect the position
  column to be the same on v2: UNVERIFIED.
- What the observation does not contain: any feature saying how good the current order is (for example AO's S). That
  is the "S feature" kept as a later candidate (`owner_questions.md:425`; `shop09_facts.md:16-17`).

## 6. Known gaps and ideas

Gaps in AO as written (all from `scripts/joker_order_rule.py` unless cited):
1. **Conditional jokers count as always on** (`:30`). A Jolly Joker is valued at +8 even if the deck never plays Pairs.
2. **S is a Mult-only, plain-hand estimate** (`:31`): no per-card jokers, no held-in-hand jokers, no chips, no money,
   no debuffs, no boss blind. The shop21 plan calls AO's S "the wrong objective for a replacement" for that reason
   (`notes/decisions/rust_port/shop21_plan.md:18`).
3. **Baseball Card and Ceremonial Dagger boards are skipped whole** (`:226-229`). Baseball was 20-54 firings per copy
   in shop07. Dagger's position matters most (it destroys its right neighbour), and the rule does nothing there.
4. **Pinned jokers: the whole board is skipped** (`:224`). Seen 0 times on Red Deck / White Stake (`ao_exposure.txt`).
5. **More than 6 jokers: skipped** (`:222`), 0 / 0 / 4 firings in shop07.
6. **Antes 1-2 are never ordered** (`:53`).
7. **Only at shop exit.** Nothing reorders during a blind. Two things follow:
   - The owner's own trick is impossible: put Blueprint / Brainstorm on a money-on-discard joker while discarding,
     then move it onto the scoring joker before the scoring hand (`notes/design_ideas.md:121-126`;
     `notes/decisions/design_ideas.md:5-7`). It needs swaps in `selecting_hand`.
   - Amber Acorn (an Ante 8 boss) flips and shuffles the jokers (`notes/decisions/shop09_facts.md:183`, which is
     about the score previews using the hidden order). My inference, not stated in the notes: AO's order from the
     previous shop does not survive that shuffle, and nothing restores it. UNVERIFIED, not measured.
8. **Train / evaluation mismatch**: AO is absent from training (section 3). Putting AO inside training was listed as
   its own option and not built (`shop08_plan.md:200-209`).
9. **The gain is not pure scoring**: it includes how the network plays after the swap (`owner_questions.md:331`).
10. **Blueprint / Brainstorm are rarely held**, so the copy logic has had little exposure (50 / 46 / 102 of about
    2,800 firings per copy). The agent bought Blueprint at 4 of 40 offers (`owner_questions.md:231`). The owner calls
    Blueprint "one of the most powerful cards in the game" (`notes/design_ideas.md:111-112`).

Why learned reordering is harder than a mask change (`notes/decisions/shop07_facts.md:112-139`): without a describing
feature every swap row is all zero, so all swaps get the same score; the head scores only the first 32 table rows and
swaps come last, so with 6-7 jokers some could fall past the cap ("not measured"); each neighbour exchange is listed
twice (joker i right = joker i+1 left); a swap is a full step (-0.02 reward, counts toward the 600-step cap); and no
per-visit cap existed, which is the stall risk. shop08 answered these with the SWAP column, Left-only swaps and the cap of 10.

Ideas already on record:
- Learned reordering with an **undo mask and an S feature on each swap row** (a feature, never a reward), no higher
  cap (`shop09_facts.md:15-17`; `owner_questions.md:425`). Status: parked.
- **In-blind copy switching** as a later pass after shop reordering (`notes/design_ideas.md:121-126`).
- AO inside training (`shop08_plan.md:203`, `:298`). Status: not built.
- A measurement not done: whether the shop08 agent's moves were directed with AO off needs a replay
  (`shop09_facts.md:69-70`).
- Resolution to plan with: a test-time rule on fixed models reads to about +/-0.11 blinds, two trained arms only to
  about +/-0.31 (`owner_questions.md:410`).

## Not verified

- A live print of `obs["joker"][:, 9]` and of the masked swap entries (section 1 and 5): my probe did not reach a
  board with jokers. Source lines and existing tests back both claims.
- That the official 0.2.3 wheel's observation encoder equals the `score-api-023` worktree source I read.
- I did not re-compute any number; all are quoted from the cited result files.
- Notes on `jackdaw-rust-upgrade` after `main` (shop25, round25) were grepped for joker-order content only; they add
  no new ordering result (shop25 uses AO unchanged as the last step at shop exit, `shop25_plan.md:32-76` on that branch).
