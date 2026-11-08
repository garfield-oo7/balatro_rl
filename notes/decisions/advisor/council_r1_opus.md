# Council round 1: review of the jackdaw Rust porting plan (reviewer "Opus", Claude Opus 5.5)

8 Nov 2026, about 23:25-00:05 SGT. Brief: `notes/decisions/advisor/council_brief_r1.md`. Plan under review:
`notes/decisions/advisor/jackdaw_rust_upgrade_plan.md` (cited below as "plan:<line>"). This review is read-only: I edited
no repo file except this one. Probes ran on one core (`taskset -c 7`) while the box load was 4.5-11 (other projects).
Game seeds used: `OPUSR1A`-`OPUSR1F`, `NOPEEK5` and `NOPEEK123456` (no panel or pilot seeds). The probe scripts are
inlined under "What I verified".

## Verdict

**AGREE WITH CHANGES.** The overall shape is right: the stages, the Python-table path through a composition adapter, the
empty-hand board route, the `won` and `_MASK_TABLE` fixes, the version break and the install plan. I agree to freeze once
the changes below are made. Objection 1 is the change I require before I agree; objections 2-7 are the rest of the list. The plan asks the owner to approve a listed difference
(the bounds interim, decision 3) that is **avoidable on 0.2.3**: I computed exact bounds by editing the board. Objections 2
and 3 remove a second listed difference and overturn a premise that the facts and the plan share ("a seed deals a different
game"). That premise shapes the parity design (section 5) and the reporting (section 7).

## Objections (numbered; each with evidence and the exact change I want)

### 1. The bounds interim (decision 3, listed difference 4) is avoidable. Exact bounds are possible on 0.2.3 by editing the board.

*Evidence.* Python's `Scorer.bounds` (`scripts/pure_score.py:43-50`, `_BoundRandom` at 79-95) scores with every chance
firing ("high": roll 0) and with only certain effects firing ("low": roll just below 1). Range rolls take their max or min.
The snapshot carries the two numbers this needs. One is `game.probabilities_normal`, the "normal" in "normal in odds". The
other is each joker's own odds and range in `ability.extra`: Bloodstone `{'Xmult': 1.5, 'odds': 2}`, Misprint
`{'max': 23, 'min': 0}`. Probe `rs_bounds.py` (below) used a Bloodstone + Misprint board with High Card on H_Q:
- high board (`probabilities_normal = 1e9`, Misprint `min = max = 23`): **367** = 15 x (1 x 1.5 + 23);
- low board (`probabilities_normal = 1e-9`, Misprint `max = min = 0`): **15** = 15 x 1.

Both equal what `_BoundRandom` gives by hand (Bloodstone fires or not; Misprint returns its max or min). The live preview
gave 60, inside the bounds. *Scope:* I did not run Python's `Scorer.bounds` on the same state. I compared against the
values worked out by hand.

*Known edges, for Stage 0 to settle.* (a) "Low" when an effect is certain (`probabilities_normal >= odds`, e.g. Bloodstone
under one Oops! All 6s). A tiny `normal` would wrongly stop it firing, so set that joker's own `odds` to a tiny value as
well, which keeps it certain. (b) Lucky cards have fixed odds (5 for mult, 15 for money). They are certain only when
`normal >= 5`, which takes three Oops! All 6s, so if this edge needs a fallback, the fallback is named and counted. (c) Space
Joker and any other scoring roll that 0.2.0's rule fixes added. The in-bounds check in play (Part C) is the detector.

*Change.* Replace decision 3's options with **(c) exact bounds by board edit**: build a high board and a low board only when
the board or hand has a chance effect, set `probabilities_normal`, the jokers' odds and the range fields as above, and
preview each combo on both. Delete listed difference 4 and the `menu_random` flag. Add a Stage 2 gate: on transferred
states, `rust low/high` equals `pure_score.Scorer.bounds` per combo, except on states a rule fix touches. Decision 3 then
leaves the owner list, and decision 6(a) (the RNG-modes issue) is no longer needed for the port. Cost: one export (about
1.4 ms) and two loads (about 2.5 ms each, measured) on random boards only. That is acceptable, because the plan already says
speed is not part of the "done" (plan:405). It is a speed term the plan's honest-menu forecast (plan:178-181) leaves out: about 6 ms per hand-play decision on a random board, against about 1.4 ms on Python. Stage 1's speed table must report the fraction of decisions on random boards and the honest-menu number with that cost included.

### 2. The per-board roll correlation (listed difference 6) is avoidable. A Rust board can roll exactly what Python's `NOPEEK` generator rolls.

*Evidence.* `snapshot.rs:1293-1307` (upstream/dev) requires `rng.seed == run.seed` but takes `hashed_seed` and `streams`
as given. `rng.rs:580-590`: a stream used for the first time starts at `pseudohash(key .. seed)`, as Lua does, and as the
Python `PseudoRandom(seed_str)` does. Probe `rs_seed.py`: I set `run.seed = rng.seed = "NOPEEK5"`,
`hashed_seed = pseudohash("NOPEEK5")` (taken from the 42404f6 engine) and `streams = {}`. The Misprint roll on the Rust
board was then **5** (mult 6, total 90), and with `NOPEEK123456` it was **12** (mult 13, total 195). Python's
`PseudoRandom("NOPEEK5").random("misprint", 0, 23)` gives 5, and `NOPEEK123456` gives 12 (`py_side.py`). This reproduces
`set_rng_mode("independent", seed_base)` exactly: hand k gets `NOPEEK{seed_base+k}`, and every combo starts from the same
state (`scripts/scripted_shop.py:219-228`, `pure_score._freeze`). It also makes gap 1 (stream coverage, plan:184-186)
unnecessary. With empty streams, nothing of the live game's RNG is left on the board, so nothing can leak, and no stream
list has to be maintained. *Scope:* verified on one stream, first roll, two seeds, on a hand-play board loaded with
`replace_state`. Not yet verified: several rolls on one stream, `lucky_mult`, a shop-phase board.

*Change.* Listed difference 6 goes. On boards with a chance effect, shop C (and the discard menu in independent mode) loads
one board per sampled hand, seeded `NOPEEK{seed_base+k}` with empty streams. On boards without one, it keeps the cheap
shared board, but seeded the same way. The seed and empty streams are plain dict fields and cost nothing, so every board gets them. A board wrongly classed as deterministic then costs correlated rolls, never a leak, and the classifier is not part of leak safety. Cost: about 2.5 ms per load x 32 hands = about 80 ms per random board, against about 32 x (70 us + 5 x 310 us) = about 50 ms on Python. Same order, so it is affordable. The leak-detector test stays, rewritten as: "a seeded board's streams contain no key or value taken from the
live game". Stage 0 extends the check to several rolls, `lucky_mult` and shop boards. Parity part A then expects shop C's
per-board `best` arrays to be **bit-identical**, not only its decisions, on every board no rule fix touches.

### 3. "A seed deals a different game on 0.2.3" is wrong at the start of a game. Use this for trajectory parity and paired reporting.

*Evidence.* `py_deal2.py` (42404f6) and `rs_deal2.py` (0.2.3) on seeds OPUSR1A, D, E and F: the **same Ante 1 boss**
(window, window, head, pillar), the **same first deal** (e.g. OPUSR1A: K♥ Q♥ 10♦ 9♦ 8♠ 7♥ 2♥ 2♦ on both), and the **same
first shop** (e.g. `j_droll`, `j_swashbuckler`), 4 of 4. Both engines are bit-exact ports of LuaJIT's RNG
(`rng.rs:1-13`), so a game stays identical until a rule fix changes an outcome or the RNG consumption. The facts
(`jackdaw_rust_upgrade_facts.md:28`, 187) and the plan (plan:253, 341: "no game pairs across the move") assume the
opposite. *Scope:* I measured the start of the game only. I did not measure how far the games stay identical.

*Change.* (a) Stage 0 adds: the greedy player on 30 non-panel seeds in both engines, reporting the first step where the
two games diverge (distribution) and the rule fix behind each divergence. (b) Part A of section 5 gains **trajectory
parity**: each scripted player (greedy, lookahead, greedy + C, lookahead + C) and the ported wrappers run on the same
non-panel seeds in both engines. Observation, menus, mask, table and action are compared step by step until the first
divergence, and each divergence is classified (rule fix, listed difference, bug). This is stronger and cheaper than the
converter for the early game, and the converter still covers the late states. (c) Section 7 item 2 and the page card
report **paired by-seed differences**, with the divergence depth beside them. Pairing by seed is valid with one game per
seed per arm, and the correlation will be high because the games open identically. Delete "no game pairs across the move".

### 4. The board design does not cover shop-phase states, which are shop C's main input.

*Evidence* (`rs_shop.py`): in the shop, `preview_play` raises `IllegalActionError: SelectingHand only (now Shop)`. The
shop snapshot's blind is empty (`key ''`, `chips 0`). `replace_state` refuses a phase change ("the snapshot is at
selecting_hand, the run at shop"). The stale counters remain (`hands_played 1`). `Game.from_dict` on the edited snapshot
works (Four of a Kind 1,568; 2.47 ms per load at load about 10). Banner read `discards_left = 4`, so the counters matter.
Mystic Summit and Acrobat read them too. `debug_add` outside `SelectingHand` puts a card in the **deck**, not the hand
(`debug.rs:199-200`). `debug_add` of a joker rolls `edi{ante}` (`debug.rs:145-149`). The plan's design (plan:157-163)
says `clone() + replace_state()`, and its numbers come from hand-play boards.

*Change.* Section 3's `Board` must specify all of these for shop boards:
- load with `Game.from_dict`, set `phase = "selecting_hand"`, and fill the blind as `Valuation` builds it (`bl_small` at
  the ante, `scripts/scripted_shop.py:162-163`);
- set `current_round` to match `Valuation._view` (`scripted_shop.py:185-191`): `hands_left = hands`, because the preview
  lowers it by one, `discards_left = discards`, `hands_played = 0`, chips 0;
- copy candidate jokers from `areas.shop_jokers` or pack entries as dicts, never through `debug_add`;
- apply candidate passives the way `_passives` does (`scripted_shop.py:124-136`: hand size, `probabilities`). For example,
  an Oops! All 6s candidate must double `probabilities_normal`, which copying a dict does not do;
- check that `sort_id`s stay unique when a joker is copied (`from_dict` validates them; untested).

Each item gets a Stage 0 test.

### 5. Gap 2 (tallies) is mis-scoped and its fallback is a threshold, not one-to-one.

*Evidence.* The `debug_add` signature (printed in `rs_seed.py`) is `(key, *, seal, edition, enhancement, eternal,
perishable, rental)`: it has no `perma_bonus`, although the snapshot cards carry `ability.perma_bonus`. Hiker's bonus lives
on the cards and stays after Hiker is sold, so this is a `debug_add` fidelity gap that applies to any deck Hiker ever
touched, not a tally on Hiker boards (plan:187-190). Python takes its full-deck counts from the live state, not from the
sampled hand (`pure_score.py:146-153`: `playing_cards_count`, `steel_tally`, `stone_tally`, `enhanced_card_count`). In the
shop, the live hand is empty and the deck holds all 52 cards (`rs_shop.py`: `hand 0 deck 52`). So a board with the sampled
cards added counts those cards twice. That affects Steel Joker and Stone Joker (listed), and also **Erosion** and
**Driver's License**, which the plan omits. "If it exceeds a few chips, those boards go through the slow path" is a
tolerance.

*Change.* Name the full list of jokers that read full-deck counts (Steel, Stone, Erosion, Driver's License, Blue, plus any
others the 0.2.3 source shows). Boards with any of them, and hands with any non-default per-card ability field
(`perma_bonus` and similar), go through the per-hand `from_dict` path **unconditionally**. If a case cannot be exact even
then (Blue's deck count against the tallies conflicts within Python's own semantics), list it as a difference with its
measured size. No chip tolerance.

### 6. Three more places where the plan changes behaviour without listing it, or offers a non-one-to-one option.

a. **Shop-view encoder rows** (plan:93): "rebuilt ... or dropped in favour of the key embedding (a design choice for the
   Stage 3 review)". Dropping is not one-to-one. *Change:* rebuild only, and let a later experiment decide whether to drop.
b. **jackdaw's own observation encoder.** The base observation (`observation_buffer`) differs in values from the 42404f6
   encoder for the same state (plan:288, 283-284). The plan samples 20 states, "reported, not gated". The observation is
   upstream's, but it is part of what the agent sees, and under the owner's rule every difference must be listed.
   *Change:* make it a listed difference ("upstream encoder changes"), with a field-by-field classification on at least
   200 transferred or trajectory-matched states, gated on "every differing field is explained".
c. **Cerulean Bell menu slots** (listed difference 5). Python's menu holds scores in slots the mask hides; Rust would hold 0.
   This is avoidable on a board with the cards' `ability.forced_selection` cleared. I have not verified this route; Stage 2
   should test it. The Psychic is probably 0 in Python already, because the blind debuffs the hand; Stage 2 should confirm.
   *Change:* score the Bell slots the Python way, or show in Stage 2 that the route fails and keep the difference listed.

### 7. Process and hygiene corrections.

a. Plan:126-127 and plan:403 say "one reconciliation round, then the owner". The owner's rule in
   `jackdaw_rust_upgrade_campaign.tsv` row 4 says **3 rounds maximum**, then an owner question. *Change:* write 3.
b. Stage 0 (i) and Part A take states from `data/jackdaw_42404f6/shop_baseline/*/`. Those are **panel** games
   (`visits.csv`/`events.csv` start at seed 100000). *Change:* build every port diagnostic and parity input from non-panel
   seeds. The teacher's non-panel decisions or fresh seeds through trajectory parity both work, so no port decision is
   tuned on panel games.
c. Install (section 8): put the sha256 in the URL (`...whl#sha256=<hash>`) so pip and uv enforce it, rather than in a
   comment.

## Answers to questions 1-5

**Q1. Faithful one-to-one?** Not yet, but it can be. Each change against the owner's rule:

| Plan item | Unavoidable on 0.2.3? | Verdict |
|---|---|---|
| Bounds interim (decision 3, listed 4) | No: exact by board edit (objection 1) | Make it exact; drop from the list |
| Per-board roll correlation (listed 6) | No: NOPEEK seeding reproduces Python's rolls (objection 2) | Make it exact; drop from the list |
| Scope cuts (decision 5) | Not a technical constraint | The legacy hand-summary pass and `nopeek_check.py` cost almost nothing on the new route: copy mode is a preview on the live game, independent mode is a NOPEEK board. Port them. `bounds_field_check.py`'s job moves into the harness; fine if the harness test names it. C2/C2s/D2 (`BoardSequence`, needs round-end effects on a board) and C3's deck valuation are real work and contradict the owner's explicit rule, so they go to the owner. |
| Types 21/22 masked (listed 2) | Masking keeps Python's behaviour (no such actions on 42404f6); correctly listed | Keep. Add a test that `RerollBoss`/`BuyAndUse` are never legal through the wrapper |
| Joker reordering, 10-free-move cap, refusal truncation (listed 2) | Upstream table version 2; the cap is unreachable while idle actions are masked | Keep listed; a test that the dead-end counter catches any refusal truncation |
| `preview_play` raising on refused selections (listed 5) | Bell: probably avoidable (objection 6c); Psychic: probably no difference | Stage 2 settles it |
| Shop-view encoder rows "or dropped" | Avoidable | Rebuild only (6a) |
| Upstream encoder values | Unavoidable (upstream code) | List and classify (6b) |
| Tally and `perma_bonus` boards | Mostly avoidable with the per-hand path | Exact path; list only what remains (objection 5) |
| Aura target | Owner's deliberate improvement | Correctly listed |

**Q2. The hypothetical-state route and parity.**
- *No peeking:* the route peeks unless reseeded (the plan shows 12,646 = 12,646). Clearing streams and setting the seed
  (objection 2) closes this structurally, and needs no stream list.
- *Deck/tally fidelity:* right for hand-play boards (Blue Joker exact on the live deck). Wrong for shop boards and for
  `perma_bonus` (objections 4 and 5).
- *Face-down cards:* the design (a board with those cards removed, only when one is face down) matches `player_view`
  (`honest_view.py:50-57`): the cards are not scored, not held, and not in the tallies. Combo indices must be mapped back
  through `visible`, and the plan should say so.
- *Parity strength:* the converter alone, with "decisions equal", is too weak for "proven". With objections 1-3 the gates
  become: per-combo totals and bounds bit-equal, shop C's `best` arrays bit-equal, and trajectory parity to the first
  divergence with each divergence classified. That is strong enough. Keep Part B (matched boards) as the converter's
  honesty check.

**Q3. Env layer.** The composition adapter over `DirectAdapter` on the Python-table path is right: our 640/218/unfiltered
table stays and the fast path stays reachable through ask 10(c). The required fixes are right (`_MASK_TABLE`,
`game_state().won`, one hand read per step, `forced_card`, masking 21/22). Add three things: (i) the test "a table past 500
entries runs `reset`/`step` without an IndexError" (planned; keep it); (ii) a check that `ShopActionsWrapper` and
`HandSummaryWrapper` use the per-step cache, with a test that counts `Game.hand` reads per step; (iii) the trajectory-parity
run (objection 3b) as the env layer's cross-engine check, since Stage 1's tests today are within one engine only.

**Q4. Stages, retrain chain, reporting, install, Spectral/Aura, upstream.**
- Stages and gates: sound, with the additions above. Stage 0 gains the shop-board items (objection 4), the NOPEEK and
  exact-bounds checks (objections 1 and 2) and the divergence-depth run (objection 3a). The gate's "the owner's answers"
  shrinks to the items listed under Q5.
- Retrain chain (section 6): no error; option B is a reasonable minimum. No fine-tuning of 42404f6 networks: agreed.
- Version break and reporting (section 7): fine except the pairing (objection 3c).
- Install (section 8): fine (objection 7c).
- Spectral/Aura (section 9): fine. The Aura test must also cover the pack path (`PickPackCard` per editionless hand card),
  and the mask must refuse editioned targets.
- Upstream (section 10): (a) is no longer needed for the port (objection 1); file it only as a community nice-to-have, if
  the owner wants it.

**Q5. The six "Decision needed" items: owner or council?**
1. *When (shop03 first or not):* **council settles (a).** shop03 is owner-approved (`handoff.md:3`, round 3, 8 Nov) and
   the GO decision does not cancel it. Continuing it needs no new decision; cancelling it would.
2. *Hypothetical states:* **council settles (a)**, with the NOPEEK seeding and shop-board design of objections 2 and 4.
3. *Bounds:* **council settles: neither (a) nor (b), but exact bounds (objection 1).** No owner approval is needed because
   it is one-to-one. It goes back to the owner only if Stage 0 shows the exact route fails.
4. *Which networks retrain:* **owner.** It defines what "replay the baselines" means for trained recipes and costs 30-40
   against 80-120 box-hours. Recommend B.
5. *Scope cuts and naming:* split. **Naming: council settles** (version-named folders, as the 42404f6 move did). **Legacy
   pass, `nopeek_check.py`, `proto_discard_feature.py`, `bounds_field_check.py`: council settles "port"** (cheap on the
   new route; `bounds_field_check` moves into the harness). **C2/C2s/D2 and C3: owner**, because they contradict the
   explicit one-to-one rule. Recommend cut, and record them as not ported.
6. *Upstream:* (b) the Aura PR is **settled by the owner's existing rule** (filed when the council agrees,
   `jackdaw_rust_upgrade_campaign.tsv` row 5). (a) the RNG-modes issue is **owner**, and no longer needed (recommend
   hold). (c)/(d) are **owner, later**.

## What I verified (commands and results)

Environment: `uptime` gave load 9.9-11.3 at the start and 4.6 later. Every probe ran under `taskset -c 7`. Scripts were in
`/tmp/opus_r1/`; I inline them here so they can be checked.

1. **NOPEEK rolls, Python side** (`~/.cache/jdvenvs/py-42404f6/bin/python -I py_side.py`):
   ```python
   from jackdaw.engine.rng import PseudoRandom, pseudohash
   for k in ("NOPEEK5","NOPEEK123456"):
       r = PseudoRandom(k)
       print(k, "hashed", repr(pseudohash(k)), "misprint", [r.random("misprint", 0, 23) for _ in range(3)])
   ```
   Output: `NOPEEK5 hashed 0.5969851467757508 misprint [5, 2, 16]`; `NOPEEK123456 hashed 0.4881463364041565 misprint [12, 10, 22]`.
2. **NOPEEK rolls, Rust side** (`~/.cache/jdvenvs/py-rust023/bin/python -I rs_seed.py`):
   ```python
   import copy
   from jackdaw.core import GameBuilder
   g = GameBuilder(seed="OPUSR1A").select_blind().joker("j_misprint").build(); d0 = g.to_dict()
   def board(seed, hashed, streams):
       d = copy.deepcopy(d0); d["run"]["seed"] = seed; d["rng"]["seed"] = seed
       d["rng"]["hashed_seed"] = hashed; d["rng"]["streams"] = streams
       b = g.clone(); b.replace_state(d); return b
   for name, hashed in (("NOPEEK5", 0.5969851467757508), ("NOPEEK123456", 0.4881463364041565)):
       r = board(name, hashed, {}).clone().preview_play((0,)); print(name, r.total, r.chips, r.mult)
   ```
   Output: `NOPEEK5 90 15 6` (Misprint +5), `NOPEEK123456 195 15 13` (+12), the same again on a second clone; the live game gave 75.
   `inspect.signature(g.debug_add)` printed `(key, *, seal, edition, enhancement, eternal, perishable, rental)`.
3. **Exact bounds by board edit** (`rs_bounds.py`, game seed OPUSR1B, `j_bloodstone` + `j_misprint`, hand
   `H_Q S_T S_9 C_6 H_5 S_3 H_3 C_2`, combo `(0, 4, 6)` = High Card):
   ```python
   def high(d):
       d["game"]["probabilities_normal"] = 1e9
       for j in d["areas"]["jokers"]:
           if j["center"] == "j_misprint": j["ability"]["extra"]["min"] = j["ability"]["extra"]["max"]
   def low(d):
       d["game"]["probabilities_normal"] = 1e-9
       for j in d["areas"]["jokers"]:
           if j["center"] == "j_misprint": j["ability"]["extra"]["max"] = j["ability"]["extra"]["min"]
   # board(edit): deepcopy(to_dict), edit, clone().replace_state(d), preview_play(combo)
   ```
   Output: `high High Card 367 15 24.5`, `low High Card 15 15 1`, live 60. The search for the field found it at
   `/game/probabilities_normal` = 1.
4. **Shop-phase board** (`rs_shop.py`, seed OPUSR1C, Mystic Summit + Banner, `chips(100000)`, play one card, `CashOut`):
   `shop ... hand 0 deck 52 discard 0`; blind `{'key': '', 'chips': 0, 'boss': False, ...}`; `current_round`
   `{'discards_left': 4, 'hands_left': 4, 'hands_played': 1, ...}`; `preview_play` on a clone with five `debug_add` cards:
   `IllegalActionError SelectingHand only (now Shop)`. Editing `phase`, `blind` and `hands_played` and then calling
   `replace_state`: `ValueError replace_state: the snapshot is at selecting_hand, the run at shop`. `Game.from_dict` on the
   same dict, then 5 `debug_add` cards: `Four of a Kind 1568 224 7` (60 + 44 + Banner 30 x 4 discards = 224 chips), and
   `from_dict` took 2.47 ms.
5. **Same seed, same opening on both engines** (`py_deal2.py` on 42404f6 via `DirectAdapter().reset("b_red", 1, s)`,
   `SelectBlind`, chips set high, `PlayHand((0,))`, `CashOut`; `rs_deal2.py` on 0.2.3 via `GameBuilder(seed=s)`):
   ```
   42404f6 OPUSR1A bl_window ['H_King','H_Queen','D_10','D_9'] shop ['j_droll','j_swashbuckler']
   0.2.3   OPUSR1A bl_window ['H_K','H_Q','D_T','D_9']         shop ['j_droll','j_swashbuckler']
   (and the same for OPUSR1D: window / D_A D_K D_Q C_J / j_sock_and_buskin c_strength;
    OPUSR1E: head / H_A H_K C_Q H_9 / c_venus j_crazy; OPUSR1F: pillar / H_K S_Q H_J D_T / j_hallucination c_jupiter)
   ```
   The full first hand of OPUSR1A matched as well (8 of 8 cards).
6. **Source reads** (`git -C ~/personal_projects/jackdaw-balatro show upstream/dev:<path>`): `snapshot.rs:1293-1307`
   (only `rng.seed == run.seed` is enforced; `hashed_seed` and `streams` are taken as given); `rng.rs:1-13, 580-590`
   (LuaJIT-exact; first use of a stream = `pseudohash(key .. seed)`); `debug.rs:112-215` (`debug_add`: no `perma_bonus`;
   jokers roll `edi{ante}`; playing cards go to the deck outside `SelectingHand`); `docs/snapshot-schema.md:58, 183-187`.
7. **Project code reads:** `pure_score.py` (bounds, `_freeze`, `scoring_view` tallies), `honest_view.py` (`player_view`,
   `score_bounds`, The Tooth patch, `hands_left - 1`), `scripted_shop.py:126-240` (`Valuation`: composition draws,
   `independent` mode with `seed_base`, `_view` counters, `_passives`), `hand_pool.py` header, `handoff.md:3`, the
   campaign log, and the first lines of `data/jackdaw_42404f6/shop_baseline/run07_s1+shopC/events.csv` (seed 100000).

Not verified, and left to Stage 0/2 as stated above: several NOPEEK rolls on one stream and on `lucky_mult`; the exact
low bound with certain effects and with Lucky cards; how far the games stay identical; `sort_id` handling when a joker is
copied; the Bell board with `forced_selection` cleared; the Psychic's Python menu value.
