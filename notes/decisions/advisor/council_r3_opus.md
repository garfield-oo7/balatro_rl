# Council round 3: review of the jackdaw Rust porting plan v3 (reviewer "Opus", Claude Opus 5.5)

9 Nov 2026, about 00:20-01:10 SGT. Brief: `notes/decisions/advisor/council_brief_r3.md`. Plan under review:
`notes/decisions/advisor/jackdaw_rust_upgrade_plan.md` v3 (cited as "plan:<line>"). Read-only: I edited no repo file except
this one. One small probe on one core (`taskset -c 7`, load 0.56), game seeds `OPUSR3A` and `OPUSR3B` only. Scripts are in
`/tmp/opus_r3/`. I read both round-2 reviews (Sol's and my own) and both round-1 reviews.

## Verdict

**AGREE WITH CHANGES.** All six changes below are **non-blocking**. Each is a plan-text edit that the coordinator can apply
when freezing the plan. None needs a fourth round or a new design, and none is an owner question now. v3 closes every
round-2 objection from both reviewers. The allowed-difference list now holds two items, every residual fails closed, the
frozen scoring view is right, `_passives` keeps Python's two outputs, `BoardSequence` is specified, and the full
enumeration copy uses 42404f6's sampler. What remains are six places where the spec still says something the code
contradicts. If they are left as they are, the plan's own fail-closed gates would catch each one. Some would then reach
the owner as avoidable questions, and one would arrive as a surprise. Fixing the text now avoids that. With these edits I
would sign AGREE.

## Objections (numbered; all non-blocking; evidence and the exact change)

### 1. (non-blocking) Rust's Bull and Bootstraps count money earned earlier in the same hand. The frozen-money row and the Lucky bounds text both miss this.

*Evidence.*
- Rust: `bull` and Bootstraps read `dollars_with_buffer(g) = gs.dollars + rt.dollar_buffer`, "money held plus money
  earned earlier in the hand being scored" (upstream `crates/jackdaw-core/src/joker/batch_b.rs:72-75, 165-169`, citing
  card.lua:3936-3942). Jokers and cards add to `dollar_buffer` while scoring (`joker/api.rs:155-158`, `card.rs:1046`).
- Python 42404f6: `_bootstraps` reads `ctx.game.money // per` (`jackdaw/engine/jokers.py:1187-1196`). `ctx.game.money`
  is the frozen `gs["money"]` (`scoring.py:474`; `pure_score.scoring_view` sets it at `pure_score.py:145`), so money
  earned during the hand never reaches it.
- The facts already list Bull and Bootstraps among 0.2.0's rule fixes
  (`notes/decisions/jackdaw_rust_upgrade_facts.md:166-168`).

What follows:
- (a) The frozen-context paragraph (plan:192-195) says every reader of the frozen fields "must read Python's value",
  and it names "Bull, Bootstraps: money". On Rust these two read Python's money **plus** the in-hand earnings (Gold seal
  +3, a Lucky card's +20, Business Card, Reserved Parking, Rough Gem). This is a named Rust rule fix, so it is allowed. But
  it will show up on **common** boards, such as Bull with a Gold-seal card, in every per-combo gate of Stage 2 and
  Stage 3. On those boards no Python reference value exists. The plan never says what "exact" means for such a board.
- (b) The Lucky bounds paragraph (plan:174-181) claims that when `normal` is at least 5 every scoring roll is certain, and
  that only `dollars` would remain under `lucky_money` for 5 <= `normal` < 15. With the buffer rule, `lucky_money`
  (odds 15, `card.rs:1057`) **changes the score** whenever Bull or Bootstraps is held. No single `probabilities_normal`
  makes `lucky_mult` certain (needs `normal` >= 5) while keeping `lucky_money` impossible (needs `normal / 15` <= 0).
  So for a Lucky card with Bull or Bootstraps at `normal` 8, no `probabilities_normal` edit gives the low bound. The
  only snapshot edit left is to the `lucky_money` stream state itself (a state whose next roll is at least
  `normal / 15`). That edit is fragile, and it must still pass the provenance test. Stage 0 (i) may try it; if it fails,
  the case becomes an owner question. That board needs three copies of Oops! All 6s, so it is rare, but it is a
  predictable owner question rather than an open "if". Lucky Cat is
  **not** affected: the certain mult roll already sets `lucky_trigger` (`card.rs:1005`; Python `card.py:643`,
  `jokers.py:1672`).

*Change.*
- In section 1 or section 3, pre-name "Bull and Bootstraps count `dollar_buffer`" as a known candidate rule fix, with
  `batch_b.rs:72-75, 165-169` and a Stage 0 reproducer: Bull with a Gold-seal card, scored on both engines.
- In plan:194, change the money reader to "Python's money, plus the in-hand earnings under the admitted rule fix".
- For boards where an admitted rule fix changes the score, define the gate like this. Python's value is reproduced with
  the fixed effect switched off: for example, re-score the same board without the in-hand dollar sources, and the
  totals must be bit-equal. Then Rust's own bounds must contain Rust's real plays (part C) and equal the extreme
  board edits.
- In plan:174-181, replace "What would remain is `dollars`" with this case: Lucky with Bull or Bootstraps at
  5 <= `normal` < 15. Add it to Stage 0 (i) as an expected owner-question candidate, with its count on the parity inputs.

### 2. (non-blocking) Compatibility encoder class (ii) contradicts the header rule. I withdraw what I proposed in round 2.

*Evidence.* plan:12-16 allows exactly two kinds of difference: a named game-rule fix, and Aura. It says "nothing else
is a listed difference ... not upstream's env code (sampler, encoder formulas)". plan:275-276 still passes class
(ii), "upstream fixed a **wrong feature value**", without the owner. That clause came from my round-2 objection 1b. On
reflection it is neither a game-rule fix nor Aura. It changes what the policy sees for the same game state.

*Change.* At plan:275-276, class (ii) is **rebuilt project-side to 42404f6's value**, like class (iii). If a stage report
wants to keep upstream's corrected value, that field goes to the owner as one question at the stage gate. Disregard
(ii) as I wrote it in round 2.

### 3. (non-blocking) The RNG contract leaves out the scripted players and the global NOPEEK counter.

*Evidence.*
- `best_play` builds `Scorer(gs, hand)` (`scripts/baselines.py:61`). `_freeze` pickles `gs["rng"]` in copy mode
  (`pure_score.py:181-184`), and copy mode is the module default (`pure_score.py:72`). `gs` is
  `prepare_state(raw)` = `scoring_view(deepcopy(raw))` (`diagnose_hand_play.py:48-50`). So greedy, greedy-discard,
  lookahead, menu-argmax, `failure_analysis.py:210, 244` and `diagnose_hand_play.py:131, 143` score **every node and
  every combo from the same, never-advanced copy of the live RNG**.
- plan:159-165 assigns copy mode only to "legacy pass, `nopeek_check`'s first arm". The lookahead row (plan:203) says
  nothing about RNG. The scripted players are exactly what Stage 5 replays and what T compares step by step.
- Independent mode is not always `seed_base + k`. `nopeek_check` calls `set_rng_mode(mode)` with no base
  (`nopeek_check.py:75`), so the seeds come from one process-wide counter starting at 0. Every `Scorer`
  construction and every `pure_score` call takes the next value (`pure_score.py:184`). So does every `best_low` call,
  which consumes one only to keep the sequence aligned (`discard_menu.py:66-67`).

*Change.*
- Add a row to the RNG contract: greedy, greedy-discard, lookahead (every node), menu-argmax and the readouts use copy
  mode. The board carries the live RNG, unadvanced, for every node and every combo.
- Specify the port's independent mode as a process-wide counter with Python's consumption points: each `Scorer`
  build, each `pure_score` call, each `best_low` call. `set_rng_mode(mode, base)` restarts it. `seed_base + k` is the
  special case that shop C stage 1, `hand_pool` and `deck_value` get from it.
- Add a Stage 2 test: a `nopeek_check`-style run on non-panel seeds whose NOPEEK seed sequence matches Python's call
  for call.

### 4. (non-blocking) `BoardSequence`: Rust's real round end does things Python's step never did.

*Evidence.*
- Rust's `end_round` re-rolls the Idol, Mail-In, Ancient and Castle targets. Each re-roll draws on its own RNG stream
  (upstream `crates/jackdaw-core/src/round.rs:214-217`). It also resets `played_this_ante`, the temporary hand size,
  and `discarded` and `forced_selection` on cards (`:200-223`).
- Python's sequence ran only `_joker_end_of_round_effects` (`pure_score.py:340-355`). That function fires every
  joker's `end_of_round` handler plus perishable and rental processing (42404f6 `engine/game.py`,
  `_joker_end_of_round_effects` → `on_end_of_round`, including Gift Card's bump). It does not re-roll targets.
  `self.gs`, which holds `idol_card`, `ancient_suit` and `mail_card_id` (`pure_score.py:152-154`), stays frozen for the
  whole sequence.
- As specified, item 3 carries post-play state into the next hand, and item 8 compares "the RNG state after the round
  end". Then:
  - The Ancient Joker and The Idol would score the next round against new targets.
  - The RNG comparison would fail on streams Python never drew from.

  The first is a real mismatch the port can avoid. The second is a spurious block that would send an owner question.
- Item 6's joker list (Popcorn ... Turtle Bean, plan:248) copies the incomplete docstring. Python ran every
  `end_of_round` handler.

*Change.*
- Item 3: before every hand, the re-edit sets the `current_round` targets (idol, mail, ancient, castle) to the frozen
  view's values, along with every other field outside the carried set. The carried set is an explicit allowlist:
  playing cards by `sort_id`, joker dicts, and Python's `SEQ` streams.
- Item 6: "every joker's `end_of_round` handler plus perishable and rental processing, as
  `_joker_end_of_round_effects`".
- Item 8: compare RNG state **on the stream keys Python's `SEQ` generator drew**. Restore any other stream the Rust round
  end touched, and list each one with its source line.

### 5. (non-blocking) `_passives` via `BuyCard` / `SellJoker`: three preconditions the plan does not handle.

*Evidence.*
- Python `_passives` copies the card and calls `add_to_deck` / `remove_from_deck` on a scratch dict
  (`scripted_shop.py:124-136`). 42404f6's `add_to_deck` checks neither `debuff` nor `added_to_deck`
  (`jackdaw/engine/card.py:752-800`).
- Rust's real buy and sell paths follow vanilla's guards. The plan runs Rust's buy or sell on the actual dict
  (plan:215-221), so three cases need a decision:
  - (i) An Eternal joker cannot be sold, so `SellJoker` refuses it. Python's `remove_from_deck` works on it. There are
    no Eternal stickers at White Stake, but section 5's sticker fixtures include stickers.
  - (ii) On the remove path, the candidate is a held joker that is already in the live `areas.jokers`. Placing it there
    again duplicates its `sort_id`.
  - (iii) A debuffed or already-added candidate: Rust's guards may skip or double the passive where Python's ignored
    them.

*Change.*
- For (i), on the throwaway only: strip the `eternal` sticker before `SellJoker`. The sticker reads neither output field.
- For (ii): on the remove path, sell the held joker in place, without inserting a second copy.
- For (iii): Stage 0 (iii) records Rust's result for debuffed and `added_to_deck` candidates against Python's. A
  difference is a mismatch and goes to the owner unless a named rule fix covers it. This one does not belong in the
  generic "engine refusal" clause.

### 6. (non-blocking) The enumeration copy must also copy its helpers, and the project's seams must patch the copy.

*Evidence.* I compared 42404f6's `_enumerate_actions` (`py-42404f6 .../jackdaw/env/gymnasium_wrapper.py:329-385`) with
upstream's (`:512-571`).
- **The methods match in structure:** the same type loop, the same blocks, and the final `_subsample` at
  `MAX_ACTIONS`. They are called from the same places: once at `reset` and once per step that does not end the episode
  (42404f6 `:266, 284`; upstream `:356, 377`). So "a full copy of upstream's method" can reproduce 42404f6's call
  count and order. This confirms plan:289-297.
- Upstream's module-level `_card_actions` takes an `Xoshiro256` and calls upstream's `_subsample`. Our
  `install_full_card_table` patches `_jw._card_actions` (`scripts/balatro_wrappers.py:106-121`), and
  `set_combo_budget` writes `_jw.CARD_COMBO_BUDGET` (`:66-68`).
- Two things change between the engines:
  - Python's `get_consumable_target_info(card)` becomes `game._g.consumable_target_info(area, e_idx)`.
  - The forced card comes from the mask. Its legal-card set must match 42404f6's.

*Change.* At plan:289-297:
- `CompatGymEnv` also copies `_card_actions`, `_cached_card_actions` and 42404f6's `_subsample` onto the numpy
  generator.
- `install_full_card_table` and `set_combo_budget` patch the globals that the **copy** reads.
- The Stage 1 table gate also compares `consumable_target_info` against 42404f6's `get_consumable_target_info` for every
  targeted consumable.

## Answers to questions 0-5

### Q0. Earlier objections

The brief's wording ("resolved by v2") is carried over from round 2. Here I rule on the round-2 objections against v3.
Every round-1 item that round 2 marked PARTLY or NOT RESOLVED is closed in v3 section 14, and I agree with each closure
except where a row below narrows it.

| # | Status in v3 | Note |
|---|---|---|
| Sol r2 1 sampler, encoder | RESOLVED | numpy subsampler and seeding reproduced (plan:294-297); encoder class (ii) still needs my objection 2 |
| Sol r2 2 residual hatches | RESOLVED | header rule plan:16-18; bounds, tallies and sequence all block and go to the owner; Lucky case sharpened by my objection 1b |
| Sol r2 3 frozen context | RESOLVED | plan:186-209; the money reader needs objection 1a |
| Sol r2 4 `BoardSequence` | RESOLVED, with objection 4 | items 1-8 match `pure_score.py:270-345` except the target re-rolls and the RNG comparison |
| Sol r2 5 `_passives` | RESOLVED, with objection 5 | actual dict, two fields, both directions; preconditions of the buy/sell route |
| Opus r2 1a sampler | RESOLVED | |
| Opus r2 1b encoder | PARTLY, withdrawn by me | objection 2 |
| Opus r2 1c residuals | RESOLVED | |
| Opus r2 2 tallies, swap and pad | RESOLVED | routes and the derived-`tally` check in Stage 0 (iv) |
| Opus r2 3 `_passives` | RESOLVED | |
| Opus r2 4 `BoardSequence` | RESOLVED, with objection 4 | |
| Opus r2 5 enumeration override | RESOLVED, with objection 6 | |
| Opus r2 6 Matador | RESOLVED | plan:267-269, 340-341 |
| Round-1 items (Sol 1-11, Opus 1-7) | all RESOLVED | |

### Q1. Faithful one-to-one?

Yes, once the six text changes are made. Changes in behaviour beyond the allowed differences, and their status:

| Item | Avoidable on 0.2.3? | Disposition in v3 |
|---|---|---|
| Sampler (xoshiro vs numpy) | yes | reproduced (resolved) |
| Upstream encoder values | yes | rebuilt, except class (ii) (objection 2) |
| Residual hatches (Lucky, tallies, sequence) | n/a | removed; block and go to the owner (resolved) |
| Bull and Bootstraps `dollar_buffer` | no: Rust rule fix (CHANGELOG list) | allowed, but must be named and its gate defined (objection 1a) |
| Lucky with Bull or Bootstraps at `normal` >= 5, low bound | no `probabilities_normal` route; a stream-state edit is untested | predictable owner question (objection 1b) |
| `BoardSequence` target re-rolls at round end | yes, by re-edit | objection 4 |
| `_passives` preconditions (Eternal, held, debuffed) | yes (i, ii); to measure (iii) | objection 5 |
| Scripted players' RNG, global NOPEEK counter | yes | objection 3 |
| Types 21/22, idle types, cap, refusal | n/a: compatibility measures preserving 42404f6 | resolved, with tests |
| Per-board RNG correlation, `preview_play` refusals, bounds interim | n/a | resolved in v2 |
| Aura expansion (including downstream sampler drift) | allowed | correctly stated (plan:304-307) |

### Q2. Hypothetical-state route and parity strength

- *No peeking:* sound for copy, independent and sequence modes. Add the scripted players' copy mode and the global
  counter (objection 3).
- *Deck and tally fidelity:* the swap and pad routes are right as Stage 0 candidates. My probe shows that the
  snapshot's `areas.deck` order equals 42404f6's `raw_state["deck"]` order after the first deal on two seeds. That
  matters because the lookahead and the discard menu sample deck indices (`baselines.py:118-122`,
  `discard_menu.py:108`). The port must read the deck in that order, and a T or A check should assert it once
  per stage.
- *Face-down cards:* right.
- *Parity strength:* T, A, B and C together are strong enough, now that every unexplained mismatch blocks. One gap: a
  board where an admitted rule fix changes the score has no Python reference.
  Section 1 lets such a fix be admitted (plan:97-99), but the plan does not say what the per-combo gate then compares on that board; objection 1a supplies that.

### Q3. Env layer

The composition adapter onto the Python-table path is correct. The required fixes are complete:
- `_MASK_TABLE` with `MAX_ACTIONS`;
- `game_state().won` / `.done`;
- one state read per step;
- cache invalidation;
- seeded and unseeded `reset` handling of the numpy generator (plan:295-296).

Add the copied helpers and the re-pointed seams (objection 6).

### Q4. Stages, retrain chain, reporting, install, Aura, upstream

- *Stages and gates:* sound. Stage 0 (i) gains the Lucky with Bull or Bootstraps case and the buffer reproducer (1).
  Stage 0 (iii) gains the three `_passives` preconditions (5). Stage 0 (x) and Stage 3 gain the re-edited targets and
  the per-key RNG comparison (4). Stage 1 gains the target-info comparison (6). Stage 2 gains the NOPEEK-sequence test (3).
- *Retrain chain:* no error; no network transfers.
- *Version break and reporting:* right. Section 7's attributions should name the buffer rule fix explicitly. It is the
  likeliest rule-fix cause of a by-seed move in greedy + C and lookahead + C (Bull and Bootstraps are shop-C-valued
  jokers).
- *Install:* right (hashed URL; uv refusal verified in round 2; pip and MacBook in Stage 4).
- *Aura:* right; executable on 0.2.3.
- *Upstream:* the Aura PR only. No filing is needed for anything in this review.

### Q5. Decisions for the owner

The brief says six; v3 has two. My answers are the same as in round 2:
- **Decision 1, retrain scope:** the owner decides. I agree with (B) first, with the backlog kept and dated.
- **Decision 2, new upstream filings:** the owner decides, because filing is outward-facing. I agree with "none now".
  If Stage 0 confirms the case in objection 1b, the `preview_play` RNG-mode remedy falls under this decision.

v1's other four (shop03 timing, route, bounds interim, cuts and naming) are settled by the owner's rules and the
council. The council can settle all six of my objections by editing the plan text.

## What I verified

Load: `uptime` 0.56 at the start. Probe under `taskset -c 7`, `-I`.

1. **Deck order on both engines** (`/tmp/opus_r3/deck_py.py` in `py-42404f6`, `deck_rs.py` in `py-rust023`; seeds
   OPUSR3A, OPUSR3B; `select_blind` and then the first deal):
   - The hands are equal: OPUSR3A `S_Q S_J D_J H_T S_7 H_6 S_3 D_2`; OPUSR3B `S_A C_K H_Q H_8 S_5 H_5 H_4 D_3`.
   - The remaining decks have 44 cards, and their first six and last six cards are equal **in order** between
     `raw_state["deck"]` and `to_dict()["areas"]["deck"]`. For example, OPUSR3A starts `D_4 S_2 D_T D_3 C_3 C_6` and
     ends `... H_2 C_5`.
2. **Source reads, upstream** (`git show upstream/dev:`, checkout untouched):
   - `crates/jackdaw-core/src/joker/batch_b.rs` 60-80, 160-172;
   - the grep for `dollar_buffer` (`game.rs:111-112, 353`, `event.rs:40, 208`, `joker/api.rs:155-158`, `card.rs:1046`);
   - `lucky_trigger` (`card.rs:660, 1005, 1058`, `batch_c.rs:144`, `scoring.rs:362`);
   - `round.rs` 195-225 and the `reset_*` grep;
   - `jackdaw/env/gymnasium_wrapper.py` 140-175, 512-571, and the call sites at 318-391.
3. **Source reads, 42404f6** (`py-42404f6` site-packages):
   - `env/gymnasium_wrapper.py` 113-156, 266-286, 329-385;
   - `engine/jokers.py` 1185-1200 (Bootstraps), 1664-1680 (Lucky Cat);
   - `engine/card.py` 624-643, 705-735, 752-800;
   - `engine/game.py` `_joker_end_of_round_effects` (whole function).
4. **Project code:**
   - `pure_score.py` 1-355;
   - `baselines.py` 40-75, 95-232;
   - `discard_menu.py` 55-113;
   - `scripted_shop.py` 120-140, 205-345;
   - `nopeek_check.py` 60-90;
   - `balatro_wrappers.py` 55-130;
   - the grep of every `set_rng_mode`, `Scorer(`, `_passives` and `score_bounds` call site.
5. **Facts:** `jackdaw_rust_upgrade_facts.md` 160-175 (Bull and Bootstraps in 0.2.0's rule list).

Not verified, left to the stages: a runtime Bull with a Gold seal on Rust (objection 1a's reproducer); the `BuyCard` /
`SellJoker` route for `_passives`; any `BoardSequence` run on Rust; the swap and pad routes. I ran no scoring probe this
round.
