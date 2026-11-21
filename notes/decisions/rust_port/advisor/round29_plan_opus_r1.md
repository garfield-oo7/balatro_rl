VERDICT: DISAGREE

# Round 29 plan council, Opus seat, round 1 (Opus 5.5, high)

21 Nov 2026. Read-only review of `round29_plan.md` DRAFT r1 at head 2c8304390. I played no games. Diagnostics were
stdlib Python or the py-rust023 venv at nice 19 on one core. I did not open the Sol seat's note. I consulted the
built-in advisor (Fable) twice. Before writing, it agreed with B1 and B2. It asked me to check whether The Mark
constraint can fail (B3) and to count the fills among the 697 pairs (should-fix 2), and it advised blocking on the
order channel (B4). On the draft, it found conflicts between my replacement texts and missing coverage. All of that is
applied below.

The design is sound: sparse treatment, full controls, exact first-F-fight pairs, the stop rules and the verdict.
The honesty contract is right in principle: the pool is the real game's Remaining view, and M is public memory.
Four things stop a freeze:
- Two are holes in how a sample becomes a board, and one of them can leak a face-down card's identity (B1).
- One is an unfrozen seeding rule (B2).
- One is a sampler with no defined behaviour when its constraint excludes every candidate (B3).
- One is a public channel the plan declines, which leaves LHF less informed than the network it replaces at The
  House (B4).

## Blocking items

### B1. A sample must relabel Π over Π's own sort ids, with every card left in its area

**Defect.** Section 3.4 step 1 makes D_s = "Π minus the assigned cards". That puts the M discards into the draw pile,
so D_s holds |Deck| + |M| cards, and cards that cannot be drawn this blind become drawable. The board's deck length
also feeds scoring (Blue Joker; the node code keeps the live deck length for this reason, `rust_baselines.py:106-112`).
Section 3.6 keeps the face-down card's sort id on its stand-in but says nothing about D_s's ids. If a face-down card's
own dict sits in D_s as a Π member, its sort id collides with the slot's stand-in. `rust_score` then builds
`pool = {c["sort_id"]: c for c in live_hand + deck}` (`rust_score.py:553`), so the deck entry wins and the slot is
scored as its true card. That is a leak. A sort id is itself hidden: jackdaw makes the starting deck in sort order
(`run.rs:636-640`, `build_deck`), so a slot's sort id encodes its starting rank and suit. Π's enumeration order is
also unstated. A sampler that indexes Π in pile order makes the choice depend on the hidden pile order.

**Replacement for section 3.4 step 1:**

> 1. **Samples.** Π is listed in public-key order (`public_view.public_key`; members with equal keys are
>    interchangeable), never in pile, sort-id or area order. A sample is a relabelling of Π over Π's own sort ids:
>    the ids of the face-down hand cards (in slot order), then of the M discards, then of the draw pile receive the
>    public keys of Π, one each, without replacement, from the sampler of 3.5. The face-down slots are filled first,
>    under the constraints of 3.3. The M ids and the draw-pile ids then take the rest uniformly. Every card stays in
>    its area. The sample's draw pile D_s has exactly the live pile's ids and length, listed in public-key order
>    before any draw. The M ids stay in the discard pile, because they cannot be drawn this blind. Face-up hand
>    cards, face-up discards and played cards keep their own dicts, scrubbed as `player_view_v2` scrubs them. The
>    same S samples serve every candidate (common random numbers).

**Replacement for section 3.6:**

> ### 3.6 Stand-ins on the scoring board
> Each sample s is one view dict built from the snapshot. Every card whose sort id belongs to Π (draw pile,
> face-down hand, M discards) is replaced by a stand-in. The stand-in for public key K is `scrub` of K's
> representative, with `sort_id` set to the target id, `facing` set to "front" and `ability.forced_selection` set to
> the target card's visible flag. K's representative is the member of Π with key K whose scrubbed dict, without
> `sort_id`, `facing` and `forced_selection`, has the smallest `json.dumps(..., sort_keys=True)`. So every stand-in of
> K is the same whichever member carries K. Every sort id in the view is unique. The view's draw pile and discard
> pile have their live lengths. Every Scorer, node and draw of sample s reads this view only, through
> `ViewLive(game, view_s)`. A sort id is hidden information (`run.rs` `build_deck` makes the starting deck in sort
> order). So no rule reads a Π member's sort id except to place a stand-in, and no board carries a Π member's own
> pairing of sort id and identity.

**Replacement for H1 and H2 in section 4:**

> - **H1 Invariance.** Use fixtures in each of the four bosses: one with M non-empty, one disabled, one Mark with and
>   one without Pareidolia, and The House's all-face-down hand. Change the hidden state while keeping the public view
>   fixed, by each of these: (a) swap the identity of a face-down hand card with that of a draw-pile card, of an M
>   discard, or of another face-down card, where the incoming key lies in the slot's run interval (3.3, hand order);
>   (b) swap identities between a draw-pile card and an M discard; (c) permute the draw pile's order; (d) relabel the
>   sort ids of Π's members by a random bijection among Π's ids. The public-view object is byte-identical, and LHF's
>   action and logged row (minus `seconds`) are identical.
> - **H2 Provenance.** Instrument the board builder in a test. Every card dict on every board, node and draw of an F
>   decision is either a face-up card's own scrubbed dict or a stand-in from the stand-in factory, tracked by object
>   identity. The factory's only inputs are the public key, the target sort id and the visible forced flag. No log row
>   holds a face-down card's identity.

If the council does not accept B4, H1(a) drops the words "where the incoming key lies in the slot's run interval
(3.3, hand order)": any Π member may then be swapped in.

H2 as drafted can fail on an honest build: a sample gives a slot its true identity with probability about 1/|Π|. A
provenance check cannot.

### B2. Freeze the streams

**Defect.** Section 3.4 step 4 says "one draw from D_s taken from sample s's stream" without naming the stream. It
does not say whether the stream restarts per candidate, which decides whether candidates share draws (the plan
claims common random numbers). It does not say what the depth-1 value's inner draws use. These are frozen behaviour,
not build detail.

**Replacement for the second bullet of section 3.5:**

> - **Streams (frozen).** The sampler is `np.random.default_rng([LH_SEED, k, 29])`. It draws the S samples in order
>   s = 0..S-1 and nothing else. For candidate c on sample s, LHF sets `look.rng = np.random.default_rng([LH_SEED, k,
>   29, s])`, created afresh for each (c, s), before the root draw. That one generator serves the root draw and every
>   draw inside c's depth-1 value on s, so every candidate meets the same stream on the same sample. Order: the root
>   Scorers are built for s = 0..S-1 first, then candidates in action-table order, each over s = 0..S-1. When no hand
>   card is face down and M is empty or the blind is disabled, every sample gives the same hand: one root Scorer is
>   built (for s = 0) and serves all S samples. The Scorer previews take their NOPEEK seeds in that order from the
>   decision's existing `rng_context("independent", seed_base(LH_SEED, k))` counter. The span assert stays. The global
>   numpy, Python and torch generators are never touched (`isolation_state`, `rust_scripted_shop.py:1364-1376`). `k`
>   still counts every routed decision, as in LH v2, so up to the first F decision both arms see the same `k` (code
>   facts Q4).

### B3. The sampler needs a defined fallback when its constraints admit no assignment

**Defect.** The network can act between draws: a joker sale or a consumable at `selecting_hand` is executed as chosen
(`lookahead_hand_rule.py:6-7`, `rust_scripted_shop.py:1552-1572`). If Pareidolia is sold, every card drawn before
the sale may be a non-face card. A Strength or Ouija can change a face-down card's rank, and jackdaw keeps that card
hidden (engine facts B5, mismatch 2). Then "face-down means J, Q or K" can exclude the truth. Π can hold fewer face
cards than face-down slots, and the plan does not say what the sampler does then. The order constraint in B4 has the
same exposure until the next draw re-sorts the hand. Every input is public, so this is a modelling gap, not a leak.
But an undefined sampler cannot be built or frozen.

**Add to section 3.3, as its last bullet, after "Joker side channels":**

> - **Failed draws.** A sample that cannot meet the constraints in force (The Mark, and hand order if used) is
>   redrawn up to 10 times from the sampler's stream. If it still fails, it is drawn without those constraints. The
>   decision's log row counts such samples (`constraint_fallback`).

**Section 3.7:** add `constraint_fallback` to LHF's extra log keys (after `n_cand`).

### B4. Use the hand-order channel (Q2)

**Defect.** Section 3.3 declines the order channel. I checked the vanilla source myself (Balatro 1.0.1o, sha256
0d75fe16...):
- `CardArea:sort` orders the hand by `get_nominal` (`cardarea.lua:577-580`).
- `get_nominal` reads the true base and never the facing (`card.lua:950-955`).
- `draw_card` sorts after every draw into the hand (`functions/common_events.lua:418-420`).

jackdaw ports this (`flow.rs:357-383`, `card.rs:925-932`), and its snapshot carries the sort mode (`game.hand_sort`,
`snapshot.rs:867`). The network already sees the slots (code facts Q5).

Declining is honest, but at The House it makes LHF worse informed than the network it replaces, at every decision of
the blind:
- The House's face-down cards stay face down after the first hand (engine probe: "face-down kept: 6 of 6").
- The House is the worst boss at every ante (data facts Q1b).
- Without order, LHF treats the face-down slots as exchangeable. It picks which face-down slots to keep, discard or
  play by sampling noise, while the real hand puts the highest card in slot 0.

That harm is inferred, not measured. Stage A reports F loss share by boss (section 7), so a House-only failure would
show there. But no stop rule acts on it, because S3 pools the four bosses.

Cost points the same way. I ran a synthetic proxy: random 8-card hands from a 52-card deck, `keep_sets` plus a proxy
best play, 8 samples, 300 hands each.
- The candidate union |C| was 2.3x one sample's set with 1 face-down card and 7.4x with 8.
- Sorting the 8 sampled cards into slot order cut that to 3.4x (39.8 to 18.5 candidates).

Value cost scales with |C|, because each candidate costs S x 1 root draws, about LH v2's 8. These are proxy numbers,
not measured LHF costs.

The exact rule is simple and needs no rejection loop. I tested two samplers on synthetic hands with 1-8 face-down
cards:
- A per-run interval sampler filled 99.93-100% of hands on its first try (3,000 hands each, a doubled deck to force
  equal keys).
- A whole-hand rejection sampler accepted only 8-25% of draws with 1-6 face-down cards. It failed all 100 tries on up
  to 12% of hands.

**Replacement for the "Hand order (declined)" bullet of section 3.3:**

> - **Hand order (used).** Every draw re-sorts the whole hand by the true rank-sort key, face-down cards included. The
>   real game does this (vanilla 1.0.1o `cardarea.lua:577-580`, `card.lua:950-955`,
>   `functions/common_events.lua:418-420`), and so does jackdaw (`flow.rs:357-383`). The player sees the slots, and so
>   does the network (code facts Q5). LHF uses it. The key is (non-Stone above Stone, rank by nominal plus face
>   nominal, suit nominal). All Stones count as equal, and there is no unique-value term. The face-down slots form
>   maximal runs between face-up neighbours or the hand's ends. Runs are filled from the top of the hand down. For
>   each run, the sampler draws as many members, uniformly without replacement, from the members of Π not yet taken
>   whose key lies between the two neighbours' keys (an equal key is allowed on either side). When The Mark constraint
>   applies, it keeps only the face-card members. It places them in the run in descending key order. The order
>   constraint applies only while the snapshot's `game.hand_sort` is the rank sort. The sort actions are masked; any
>   other value turns it off. A run that cannot be filled follows the "Failed draws" bullet.

**Consequential edits:**
- Section 3.7, identity block: replace "order_channel false" with "order_channel true".
- Section 13: delete "no hand-order channel,".
- Section 3.4 step 5: replace the step with "**The House's all-face-down first hand** needs no special case: the
  sampler sorts the sampled cards into slot order (3.3), and every candidate is judged on every sample."
- Section 4: add "**H5 Order.** On scripted hands with face-down runs between face-up cards, every sample's hand is in
  descending key order, and an unfillable run falls back and is counted."
- Section 7 smoke: add "`constraint_fallback` counts reported per boss".

## Should-fix items

1. **Reprice the F-decision cost (sections 7, 12).** The plan's Δ of 22-60 s per F pair assumes 1-3x LH v2's cost.
   The |C| proxy above suggests 2-7x without the order channel and less with it. Replacement wording: "Δ about 22 s at
   LH v2's cost per decision, up to about 100-130 s if |C| grows as the synthetic proxy suggests (2-7x, round29 Opus
   r1). Stage A is then about 2.3-4.5 h, and Stage B about 67-110 min per 100 deals: N = 1,600 is about 18-30 Mac h,
   and N = 2,500 about 28-46 Mac h, so S5's 40-hour cap can fire below the 2,500-deal cap." S5 already caps the
   spend, so this does not block.
2. **Name the control record in Stage A (section 7).** 387 of the 697 eligible pairs have a Round 27 `control_fill`
   game as their recorded control (s1 129, s2 141, s3 117; my count from `fill.csv` and `blinds.csv.gz`). That game is
   an LH2RRAOa4 game copied in under Round 27's zero-fill rule, not a played LH2RR78AOa4 game. Add: "For a
   `control_fill` pair the recorded control is the LH2RRAOa4 game named by `fill.csv`; prefix, rerun and skip
   comparisons use Round 27's equality rules (identity block and arm label excepted)." The smoke world 964000-965249
   has the same issue with shop25-era records. Prefer smoke pairs whose control is a played Round 27 Stage A
   LH2RR78AOa4 game.
3. **Stale constraints.** A constraint that is stale but still satisfiable gives biased samples. They stay honest,
   because every input is public. A possible rule: turn The Mark and order constraints off for the rest of the blind
   after a UseConsumable step or a change in the jokers' keys since the blind's first step. That adds two public facts
   per blind beside M. Section 3.2 says the plan departs from shop09 "by exactly this one set", so taking this rule
   means editing 3.2, Q1 and the section 11 hook test too. My agreement does not depend on it.
4. **The Mark and M.** Under The Mark without Pareidolia, the M discards were face down in hand, so they are face
   cards too. B1 lets them take any identity. That is honest but skews D_s toward face cards. Optional: fill the M ids
   from the face-card members first under The Mark.
5. **Name the `lhf_aside` stream (section 3.7).** Say which file holds it, and that the checker strips it with the F
   `lh_log` rows.
6. **Discard mapping (section 3.4 step 2).** Add: "a keep set maps to a legal Discard through
   `ScriptedPlayer.pick_discard`, as in LH v2; play candidates come from the legal plays only".
7. **Counters at F decisions (T1).** Add to T1: "at an F decision with `changed` 0, the per-game `lh_draw_*` counters
   equal LH v2's". `LookaheadHandV2Var.choose` runs `_check_draws` before stepping aside. An override that calls it
   twice would break whole-game identity in pairs with no changed decision.
8. **Selection noise.** With |C| up to about 40 and V a mean of 8 values in [0, 1], the argmax can follow noise.
   Report the gap between the best and second-best V per F decision in the smoke and Stage A (descriptive).
9. **Nits.**
   - S2 is implied by S4 (any upper end below 0 is below +0.03). Keep both labels and say so.
   - The forecast's top end computes to about +0.12 (0.409 F pairs per copy x 0.06 x 5), not +0.10.
   - Section 1's "86-88%" is not in the data facts. I reproduced it: 88.4% / 86.3% / 88.4% of non-F boss fights at
     Antes 4-7 have a changed LH row (966 world). Cite the command.

## Checked, no objection

- **Verdict and routes (section 8).** The order is strict and complete. Every outcome has a route:
  - HELPS: new baseline, then a descriptive panel row.
  - HURTS, or NMR with the upper end below +0.06: the baseline stays, and the next lever goes to a choice-of-lever
    council.
  - Other NMR: recorded, not rerun.
  - INVALID EVIDENCE and INSUFFICIENT EXPOSURE: diagnosis to the council.

  The exposure floor for HELPS is frozen in the sizing record. The 7-day deadline reads no partial P.
- **Deal permissions (section 10).** 980000-982499 has no guard and no recorded game today (`git grep` found only
  Round 28 facts mentions). `check_deal` (`rust_scripted_shop.py:384-394`) applies the shop25 and Round 27 refusals
  unless the Round 28 admission bypasses them. A Round 29 admission fits the same slot. The panel picks the Round 27
  route whenever `--lh-deal-list` or `--list-sha256` is set (`rust_shop_panel.py:752-753`), so the Round 29 route must
  be tested first, as section 11 says.
- **Build and review (section 11).** LHF can be built in a new module without editing `lookahead_hand_rule.py`,
  `rust_baselines.py`, any `V2_SOURCES` file or `native/`. It calls `look.value`, `look.draw` and `honest_best_play`
  per sample, and re-implements v2's ~20-line `options` per candidate. The baseline-integrity gate (an empty git diff
  for those files) is the right binding, because no identity hashes LH's source (code facts Surprise 6). The control
  rerun sample proves the changed `rust_scripted_shop.py` path. The three-round review with a convergence rule is
  fine.

## Answers to the plan's questions

- **Q1 (M, per-blind public memory): ACCEPT.** The player sees which of their selected cards were face down, and
  the vanilla flag survives a discard. I checked `cardarea.lua:38` and `:41-43`, `card.lua:4118-4119`,
  `blind.lua:364-373` and `state_events.lua:307-309`. B1's rule that M cards stay in the discard pile of every sample
  is part of this acceptance. Keep Π_coarse built and tested (H4) as the fallback.
- **Q2 (The Mark used, hand order declined): REJECT.** I accept The Mark constraint with B3's fallback. I reject
  declining hand order: use it (B4). It is public in the vanilla source, the network already sees it, and it matters
  most at The House.
- **Q3 (the decision rule): ACCEPT on honesty, after B1 and B2.** The candidate set is a function of public
  information and public seeds, and every candidate is judged on every sample, so no action uses a per-sample
  choice. That meets Sol r2's condition. Adequacy needs B4. Cost and noise are should-fix 1 and 8.
- **Q4 (full controls): ACCEPT.** SkipBlind and RedeemVoucher are live in the network's mask (engine probe Part 5).
  A Boss Tag rerolls the boss (`tags.rs:192-195`, `select.rs:112-129`). The glyph vouchers lower the ante
  (`vouchers.rs:98-108`). Masking them would change the recipe, and an unproved screen would hide differences. The
  boss-list agreement check is a good addition.
- **Q5 (Stage A on 697 spent pairs, S1-S5, target +0.06, cap 2,500): ACCEPT, with should-fix 1 and 2.**
  - I reproduced the sizing arithmetic: s_A 0.77 gives N 1,600, and 1.11 gives 3,300.
  - The stop rules are sensible. Assuming an exact-pair SE of about 0.015 (not measured), S3 has about a 2% chance of
    stopping a true 4.5-point cut.
  - The cap matches the reserved block.

## What I verified

My own checks:
- Plan text against the facts files, section by section. Section 0's mapping matches my r1 premises (r1 lines
  165-176, 186-192) and Sol r2's conditions.
- LH v2 code: `lookahead_hand_rule.py:253-278` (view, step-aside order), `:281-335` (`LookaheadV2` options and value),
  `:338-491` (v2 `choose`, `_check_draws`, note).
- Shared helpers: `rust_baselines.py:96-123` (`DecisionLive.node`), `:320-327` (draw), `:450-457` (`pick_discard`).
  `public_view.py:138-178` (gates, `scores_allowed`), `:189-263` (candidate helpers). `rust_score.py:540-570` (the
  sort-id pool, last entry wins).
- Play loop and permissions: `rust_scripted_shop.py:1552-1572` (routing, note, `changed`), `:384-394`
  (`check_deal`); `rust_shop_panel.py:745-760` (route choice).
- Vanilla Lua, extracted from the exe (sha256 `0d75fe16...`, `VERSION = '1.0.1o'`): `cardarea.lua:30-50`, `:577-590`;
  `card.lua:950-969`, `:4112-4122`; `blind.lua:362-374`, `:605-622`; `functions/state_events.lua:305-310`;
  `functions/UI_definitions.lua:511-515`, `:3262-3266`; `functions/common_events.lua:410-422`.
- Engine: `run.rs:591-640` (deck made in sort order), `card.rs:925-932` and `flow.rs:355-385` (sort key and
  `sort_hand`), `snapshot.rs:867` (`hand_sort`), `select.rs:110-130`, `tags.rs:190-196`, `vouchers.rs:98-108`.
- Data, stdlib Python on committed `data/round27_rr78_966000`: 697 eligible pairs (226 / 231 / 240), 387 of them
  `control_fill`; the 86-88% LH-changed share at non-F bosses.
- Synthetic diagnostics: the |C| ratios, the rejection acceptance rates and the per-run feasibility above. The scripts
  are in the session scratchpad and are not kept:
  - `/tmp/claude-1000/-home-lostcase--t3-worktrees-balatro-rl-round29-d0b6d924b04f5652/fb4abced-4228-490c-9c59-bb1a8eb46098/scratchpad/cand_union.py`
  - `/tmp/claude-1000/-home-lostcase--t3-worktrees-balatro-rl-round29-d0b6d924b04f5652/fb4abced-4228-490c-9c59-bb1a8eb46098/scratchpad/order_accept.py`
  - `/tmp/claude-1000/-home-lostcase--t3-worktrees-balatro-rl-round29-d0b6d924b04f5652/fb4abced-4228-490c-9c59-bb1a8eb46098/scratchpad/order_runs.py`
- Arithmetic: sizing N, the forecast range, and Stage A and Stage B cost per 100 deals from data facts Q6.

Taken from the facts files, not re-run:
- The boss list's 3,785-pair agreement and the 0 escapes in 2,425 games (engine facts C8-C9).
- The F loss shares and the continuation gains (data facts Q1, Q4).
- The Mac and Linux timings (data facts Q6).
- The free status of 980000-982499 (data facts Q7). My own `git grep` agrees.
