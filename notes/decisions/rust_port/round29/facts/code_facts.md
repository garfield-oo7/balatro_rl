# Round 29 (LHF): Python-side code facts

21 Nov 2026. Fact-gathering for LHF: LH v2 plays the face-down-card boss blinds (gate F: The Wheel, The House, The Mark,
The Fish) at Antes 4-7 instead of stepping aside. Baseline arm LH2RR78AOa4, proposed arm LHF2RR78AOa4. Read-only on
code. No game, panel or training. Small diagnostics on recorded data only (stdlib Python or a venv import, nice 19,
one core). Paths are relative to the repository root unless they start with `~` or `/`.

**Line numbers.** Repo at `181df5bdc` (branch `round29`). Engine source: `~/personal_projects/jackdaw-wt/score-api-023/
crates/` at `cb107f4` (label `0.2.3+scoreapi.597d581`), written `engine:` below. The venv wheel reports
`jackdaw 0.2.3`, official, wheel sha256 `07d093d1…` (measured, `balatro_wrappers.engine_provenance()`). I did not
prove that this wheel was built from `cb107f4`. The recorded baseline used here is the Round 27 Mac panel of
LH2RR78AOa4 (`~/personal_projects/balatro_rl/archive/round27/from_mac/panel_LH2RR78AOa4/results.json.gz`, 3 copies x
300 panel deals), written `R27 panel`.

Labels: **read** (from the code), **measured** (a command's output), **inferred** (a conclusion from reading, not run).

## Surprises first

1. **Hand order leaks face-down identities (read, engine).** After every draw the engine sorts the hand by
   `Card::get_nominal`, which reads the true base and has no facing check (engine `jackdaw-core/src/flow.rs:357-382`,
   `card.rs:928-932`). A face-down card therefore sits in its true rank (or suit) position between its face-up
   neighbours. The network already sees that position: a face-down hand card row carries column 7 = 1 and its
   position, column 12 (engine `jackdaw-env/src/observation.rs:867-874`). Whether the real game sorts face-down cards
   the same way is not checkable from this repo (inferred: jackdaw ports Lua's `CardArea:sort`). The plan must say
   whether LHF may use hand positions.
2. **The project already wrote that the deck view reveals the face-down set (read).** `honest_view.py:18-19`: "A
   careful player can deduce the hidden cards as a set from the deck view; this view is stricter than that, by
   choice." shop09 then withheld deck tallies under F (`shop09_plan.md` section 2, decision 1 in section 10). An
   "unseen pool" made of the engine's draw pile plus the face-down hand cards is the same multiset that deduction
   gives. Whether LHF samples identities from that pool or knows the face-down set exactly is a contract decision.
3. **The snapshot cannot tell seen discards from unseen ones (read, engine).** Deck and discard areas force
   `Facing::Back` on every card (engine `area.rs:252-254`, `:847-851`). The snapshot then rewrites their `facing` to
   `"front"` (engine `snapshot.rs:740-748`); `CardView.face_down` comes from that same dict (`Game._view` ->
   engine `snapshot.rs:788-791` `view` -> `area_json`; installed `jackdaw/core/views.py:63`, `core/game.py:237-262`). A face-down card that is discarded unseen keeps no mark. A
   face-down card that is played flips face up (engine `blind.rs:441-468`: `stay_flipped` is true only for the hand;
   `area.rs:849`), so played cards are seen. A stateless pool "owned minus face-up hand minus discard area" therefore
   subtracts unseen discards too (Sol's objection, `advisor/next_after_round27_sol_r2.md:17`).
4. **The Mark constrains the sample (read, engine).** Under The Mark a drawn card stays face down exactly when
   `is_face(true, pareidolia)`: J, Q or K (not a Stone), or every card with Pareidolia held (engine `blind.rs:454`,
   `card.rs:979-984`, `:918-923`). Without Pareidolia, a face-down card is a face card and a face-up drawn card is not.
   The House: the opening hand only (`hands_played == 0 && discards_used == 0`, `blind.rs:450-453`). The Fish: cards
   drawn after a played hand (`prepped` set by `press_play`, cleared at the end of `blind_drawn_to_hand`, `blind.rs:350`, `:390`, `:434-436`,
   `:455`). The Wheel: each drawn card with probability `probabilities_normal / 7` from the game stream `"wheel"`
   (`blind.rs:446-448`).
5. **Gate F is keyed on the blind key alone (read).** `public_view.gate_f` is `game.blind.key in GATED_BOSSES`,
   disabled or not (`scripts/public_view.py:41`, `:138-140`). LH v2 steps aside for the whole blind, also when no hand
   card is face down: The House after its first hand, The Fish before its first play, and after a Chicot or Luchador
   disable. A disable flips every hand card face up and stops new flips (engine `blind.rs:510-515`, `active_boss` ""
   when disabled `:67-71`).
6. **No identity catches a change to LH's behaviour (read).** The baseline's `lh` identity block is the config dict
   `config_v2_variant(8, 2, 4, False, 8)` (`scripts/rust_scripted_shop.py:151-156`,
   `scripts/lookahead_hand_rule.py:406-415`). It hashes no source file. An in-place edit to `LookaheadHandV2.choose`,
   `step_aside_reason` or `scrub` changes the baseline's play while every identity stays equal. Only a replay against
   recorded games would catch it. `scrub` is also used by RR (`scripts/replacement_rule.py:220`).
7. **A suppression rule LH has never reached (read).** `scores_allowed` turns scores off under F when a face-down
   hand card meets Steel Joker, Stone Joker or Driver's License (`public_view.py:47`, `:177-178`). `step_aside_reason`
   returns `gate_f` before it gets there (`lookahead_hand_rule.py:271-277`). An LHF that skips the gate-F test reaches
   this rule for the first time.
8. **LH v1 already had a face-down mode (read).** `player_view` replaces each face-down hand card by a fixed
   placeholder, a base 2 of Spades kept face up with only its sort id and forced flag (`lookahead_hand_rule.py:51-60`,
   `:71-100`). `tests/test_shop07_lh.py:198-260` checks that face-down identities do not change v1's choice. The
   placeholder is honest but wrong as a model: several placeholders look like a pair or trips of 2s and a Spade flush
   draw to the rank and suit helpers (inferred from `hand_combos.py:28-62`, `:79-119`).

## Q1. Gate F routing

**Where LH is called (read).** `play_seed` asks the network first (`rust_scripted_shop.py:1552`). If the phase is
`selecting_hand` and `lh_player.routed(...)` holds (ante in `[from_ante, to_ante]` and the network chose PlayHand or
Discard, `lookahead_hand_rule.py:461-463`), it calls `choose` inside `isolation_state` asserts
(`rust_scripted_shop.py:1554-1559`). For LH2RR78AOa4 the player is `LookaheadHandV2Var(8, 2, 4, False, 8)`
(`rust_scripted_shop.py:125`, `:857-858`).

**How LH v2 steps aside (read).** `LookaheadHandV2.choose` first calls `step_aside_reason(game, any_phase_hand(...))`
(`lookahead_hand_rule.py:361-362`). The order is gate F, then gate J (`pv.gate_j`: any joker face down,
`public_view.py:143-144`), then `not scores_allowed` ("suppressed") (`lookahead_hand_rule.py:268-278`). On any reason
it increments `self.k` and `counts["stepped_aside"]` and returns None (`:364-369`). `LookaheadHandV2Var.choose` runs
`_check_draws` (counters only) before that (`:489-491`).

**Keyed on what (read).** The blind key only, disabled or not (Surprise 5). A face-down card outside gate F raises
in two places: `player_view_v2` (`lookahead_hand_rule.py:259-260`) and the obs route's `check_fail_closed`
(`public_view.py:147-154`, called at `hand_features.py:347`).

**Who plays when LH steps aside (read).** The network. `a_lh is None` leaves `a` as the network's greedy choice
(`rust_scripted_shop.py:1565-1572`).

**Is the step-aside logged (read, measured).**
- No `lh_log` row. `note()` runs only when `a_lh is not None` (`rust_scripted_shop.py:1565-1567`).
- The per-game row field `lh_stepped_aside` counts all three reasons together (`lookahead_hand_rule.py:211-212`,
  `:344`, `:368`). The reason is kept only in `last_reason`, which only the teacher sink reads (`lh_teacher.py:59`).
- Measured on the R27 panel: 0 `lh_log` rows at F blinds in 900 games; `lh_stepped_aside` totals 706 / 611 / 648 per
  copy. In every game the k values missing below the last logged k number at most `lh_stepped_aside`. Step-asides
  after the last logged decision leave no gap.
- `lh_decisions.csv` is written from the same `lh_log` rows with the `DECISION_COLUMNS` header
  (`rust_shop_panel.py:599`; listed among the record files at `round27_record.py:216`).

## Q2. What LH v2 reads

**Input (read).** `d_lh = snapshot_of(rw.cache).d`, one full `Game.to_dict()` per decision
(`rust_scripted_shop.py:1555`, `rust_shop_state.py:321-330`). Every card dict carries `sort_id`, `center`, `front`,
`base`, `ability`, `edition`, `seal`, `debuff`, `added_to_deck`, `facing`, `costs`, `stickers` (engine
`snapshot.rs:471-495`). A face-down card's dict keeps its full identity; only `facing` is `"back"`.

**Where `facing == "back"` can appear (read).** In the hand (the four bosses) and in jokers (Amber Acorn). Never in
deck or discard dicts (Surprise 3). The play area flips cards face up on entry (engine `area.rs:849`, `blind.rs:443`).
Pack and consumables: not read.

**`player_view_v2` (read, `lookahead_hand_rule.py:253-265`).** A deep copy. Raises on a face-down hand card. Every
card in `hand`, `deck`, `discard`, `play` goes through `scrub` (`:238-250`): `times_played` 0, `suit_nominal_original`
from the current suit, a Stone's base replaced by `STONE_BASE`. Then `deck` is sorted by `public_view.public_key`
(rank, suit, center, edition, seal, debuff, bonus + perma_bonus; Stone rankless, `public_view.py:116-125`).

**The draw pool today (read).** `deck = [card(c) for c in view["areas"]["deck"]]` (`lookahead_hand_rule.py:372`):
the engine's draw pile, exactly, sorted by the public key. Not owned cards minus hand minus discard. The hypothetical
draws pick indices from that list (`rust_baselines.py:320-327`).

**Deck order (read).** Not used. The public-key sort is stable, so tied cards keep pile order
(`public_view.py:386-389` says the interchangeability rule makes that irrelevant). `tests/test_shop09_lh.py:54-64`
checks the choice is unchanged under pile permutations. Only the diagnostic peek variant reads true order
(`lookahead_hand_rule.py:418-434`), and `record` refuses peek arms (`tests/test_shop20_arms.py:100-103`).

**Other reads (read).** Need, hands and discards left from the view (`:373-375`). The forced card from
`rw.forced_card_index()` (`:376`). Legal plays and discards from the action table and the agent's mask (`:378-379`).
Gates read the live game: `game.blind`, `game.jokers`, `game.deck`, `game.discard_pile`, `game._view("play")`
(`public_view.py:138-178`).

**`honest_view.py` (read).** Not on LH's path. It builds the network's honest summary and menus
(`honest_view.py:99-204`). Its `player_view(live)` returns the face-up hand cards and their indices (`:64-68`).

## Q3. Candidates and scoring with unknown cards

**Root candidates (read).** All legal PlayHand entries of the action table (`offered_play`,
`lookahead_hand_rule.py:378`), scored by `honest_best_play` (`:123-133`, `:385`). Face-down indices are legal table
entries. The action table has 640 slots (`flags.actions`, R27 identity, measured), so an 8-card hand's 218 plays and
218 discards all fit (inferred).

**Search candidates (read).** `structural_combos_v2` (`public_view.py:189-205`) and `keep_sets_v2` (`:220-263`), which
call `hand_combos.structural_combos` / `keep_sets` (`hand_combos.py:24-63`, `:79-119`). Every one reads `base.id`,
`base.suit` and `base.nominal` of every card. None takes a card whose identity is unknown. Given a face-down card's
true dict, they would use its identity silently. Given a placeholder, they would group placeholders by its fixed
rank and suit (Surprise 8, inferred).

**The scorer (read).** `honest_best_play` builds one `rust_score.Scorer(live.node(hand), hand, view="honest")` per
call (`lookahead_hand_rule.py:127`). Under the independent RNG it always takes the dict route (`rust_score.py:604-605`):
the node's dict, edited, `replace_state` on a clone, then each combo scored by a real `PlayHand` step on a clone of
that board (`rust_score.py:540-570`, `:648-662`, `:704-721`). So every card on the board needs a concrete full dict.
The node hand's cards are looked up by sort id in the view's hand plus deck (`rust_score.py:553-555`); an unknown sort
id raises KeyError.

**Face-down cards on the honest board (read).** `drop_face_down` removes `facing == "back"` hand cards from the
cards that go back to the deck (`rust_score.py:546-547`, `:557`). With an explicit node hand, a face-down card that
is in the node hand stays on the board with its dict (`:553-555`), and one that is not vanishes from the board. A
face-down card left in the view with its true dict and in the node hand would be scored by its true identity
(inferred from these lines; no test covers it). v1's placeholder route avoids this; `tests/test_shop07_lh.py:198-260`
is the evidence that it is identity-free.

**One fixed best play (read).** `choose` computes one `best, s` and then `options(...)` with `best` fixed
(`lookahead_hand_rule.py:385-393`). The rule "play if `s >= need` or no discard left" assumes a known score. With
hidden cards, `s` and `best` depend on the hidden identities (inferred). The node structure is `rust_baselines.
Lookahead` (`rust_baselines.py:314-375`) with v2's candidate helpers (`lookahead_hand_rule.py:281-335`).

**Search size (read).** `DRAWS, DEPTH = 8, 2` (`lookahead_hand_rule.py:44`; LH2RR78AOa4 keeps 8, 2). Root: one Scorer
over all legal plays. If neither shortcut fires: the play option takes 8 draws x a depth-1 value; each keep set takes
8 draws x a depth-1 value; each depth-1 value runs one Scorer plus its own options at depth 0, which end in
`greedy_playout` (`rust_baselines.py:342-375`).

**Recorded cost per decision (measured, R27 panel, Mac, 12 chunk files per copy, wall clock inside the panel).**

| copy | LH rows | seconds mean / median / p99 / max | searched rows, mean s | Scorer builds mean / p99 / max |
|---|---|---|---|---|
| s1 | 7,165 | 3.85 / 2.43 / 17.3 / 28.8 | 4,664, 5.90 | 2,667 / 11,961 / 18,346 |
| s2 | 6,940 | 3.89 / 2.34 / 18.1 / 28.2 | 4,504, 6.00 | 2,622 / 12,001 / 17,630 |
| s3 | 7,000 | 3.93 / 2.39 / 18.9 / 30.2 | 4,494, 6.11 | 2,593 / 12,143 / 18,593 |

`seeds` (NOPEEK seeds, one per Scorer build, `rust_score.py:530`) correlates 0.996 with `seconds` over 21,105 rows,
1.48 ms per build. The limiter is Scorer builds. No row has 0 seeds (the search ran). The span per decision is 10^7
(`lookahead_hand_rule.py:103`, asserted `:394`), about 540 times the largest recorded use. One panel, no repeat; the
Mac's worker count is inferred from the 12 chunk files (`finalized.json`).

**Native crate (read, by grep).** `native/crates/balatro_native/src/{combos,public,discard,bounds,py}.rs` mirror
the obs v2 route for training. No LH file imports `balatro_native` (grep over `lookahead_hand_rule.py`,
`rust_baselines.py`, `hand_combos.py`, `public_view.py`, `rust_score.py`, `rust_shop_state.py`). `combos.rs` reads the
true base and carries a `face_down` flag (`combos.rs:29-42`); the honest bounds take the dict route on any face-down
hand card (`bounds.rs:89-92`). `discard_menu.py` feeds the obs discard menu (`public_view.py:392-427`), not LH. I did
not read these files beyond those lines. All of them are inside the obs v2 digest (Q6).

## Q4. Seeding

**What feeds the RNG (read).**
- Draws: `self.look.rng = np.random.default_rng([LH_SEED, k])` with `LH_SEED = 909_509` (`lookahead_hand_rule.py:223`,
  `:383`).
- Previews: `rs.rng_context("independent", seed_base(LH_SEED, k))`, base `909509 x 10^12 + k x 10^7`
  (`:106-107`, `:384`). Each Scorer takes the next `NOPEEK<n>` and builds a fresh engine RNG from that string alone
  (`rust_score.py:154-163`, `:566-569`). The previous mode and counter are restored afterwards (`:139-151`).
- `k` is the game's count of routed decisions from 0 (`start` resets it, `:151-154`, `:349-350`). It increments
  before the step-aside test (`:364-365`), so step-asides consume a k. The deal is kept for the log only.

**Would sampling hidden identities change non-F behaviour (inferred).** No, if the non-F path stays byte-identical.
Each decision reseeds both generators from `(LH_SEED, k)` and keeps no state across decisions. k counts routed
decisions, step-asides included, so an F decision that LHF plays consumes the same k as the baseline's step-aside.
Extra draws inside an F decision cannot reach the next decision. Up to the first F decision, k values are equal in
both arms. LHF must not use the global numpy, Python or torch generators: `isolation_state` checks them
(`rust_scripted_shop.py:1364-1376`).

## Q5. Network observation under gate F

What obs v2 shows the policy (read, `hand_features.py:336-370`):
- Face-down hand card rows: column 7 = 1 and the position in column 12 only (engine `observation.rs:867-874`).
  `scrub_card_rows` zeroes column 11 and leaves face-down rows otherwise alone (`public_view.py:339-353`).
- `hand_summary[60]`: face-down hand cards / 8 (`honest_view.py:182`).
- Deck rank and suit tallies `hand_summary[28:45]`: zero under F. The pile size `[45]` stays
  (`public_view.py:365-377`).
- `global` discard histogram `[159:211]`, draw proximity `[227:229]` and outs `[230:232]`: zero under F
  (`public_view.py:312-318`).
- Score fields and `menu` / `menu_high`: scored over the face-up cards only (the honest board drops face-down cards,
  `honest_view.py:126-151`). Off when `scores_allowed` is false, including the F tally rule (`public_view.py:171-179`).
  When every hand card is face down, no candidate exists and the score fields stay 0 (`honest_view.py:164`).
- `menu_hidden`: 1 for PlayHand slots whose combo holds a face-down card (`honest_view.py:16-17`, `:198-204`).
- Discard menu: zero under F (`hand_features.py:363-369`).
- The native route mirrors this (`public.rs:284-286`, `:332`, `:347`, `:377`; `public_view.py:3-5`).

So "public" under F in this project already means: face-up identities, positions of face-down cards, counts, pile
size; no deck composition and no discard identities.

## Q6. Arm plumbing

**Registering an arm (read).** `ARMS` is a dict of plain entries (`rust_scripted_shop.py:51-138`). LH2RR78AOa4 is
`dict(scripted=False, money=False, lh=2, ao=True, lh_var=(8, 2, 4, False, 8), rr78=True)` (`:125`). The controller
builds `LookaheadHandV2Var(*lh_var)` (`:857-858`). "From Ante 4" comes from `lh_var[2]`; the module's `FROM_ANTE = 5`
is unused on this path.

**Identity blocks (read, measured).**
- `lh`: `identity()` stores `rss.lh_config(arm)` as a dict (`rust_shop_panel.py:244-245`). At head it equals the R27
  panel's recorded block (measured, True). It is hashed only inside the manifest's per-arm identity sha256
  (`rust_shop_panel.py:964-965`).
- `obs.v2_digest`: sha256 over the whole bytes of the 12 `V2_SOURCES` (`public_view.py`, `hand_features.py`,
  `honest_view.py`, `discard_menu.py`, `hand_combos.py`, `compat_env.py`, `rust_shop_view.py`, `obs_exposure.py`,
  `evaluate.py`, `balatro_wrappers.py`, `rust_score.py`, `rust_view.py`), every `native/crates/balatro_native/src/*.rs`,
  and the constants `GATED_BOSSES`, `STONE_SUPPRESS`, `TALLY_SUPPRESS`, `S9_SEED` (`public_view.py:436-460`). At head:
  `7d6e289596972040…`, equal to the recorded value (measured).
- `rr.digest`: `c0a5989a4cf8…` in the R27 panel's identity and from `rr_config()` at head (measured); built from
  constants only (`replacement_rule.py:1336-1341`). RR78's `rr78_config()` digest is `8c0bc9282171…` at head (measured,
  `replacement_rule.py:1354`).
- `lookahead_hand_rule.py` and `rust_baselines.py` are in no baseline digest. They are in `shop26_stage_b.CODE_FILES`
  (`shop26_stage_b.py:46-55`), which reaches the identity of s26 arms only.

**What the identity guards (read).** Checkpoint resume refuses a different identity (`rust_shop_panel.py:342-354`).
A restart must match the first start's manifest (`:975-979`). The checkers compare the gameplay identity with the
recorded one (`round27_check.py:321-334`, `round28_check.py:321-338`).

**Manifests and permissions (read).** `round27_manifest` checks git HEAD against the logged head, no dirty tracked
file under `scripts/`, `native/` or requirements, each arm's identity sha, the engine and the lists
(`rust_shop_panel.py:932-982`). `round28_manifest` reuses it (`:1198-1210`). Route choice: `r28` first, then any of
`--round27-production`, `--lh-deal-list`, `--round27-head`, `--list-sha256` selects Round 27 (`:752-756`). A Round 29
route must be checked before `:755`. `check_deal` runs per game (`rust_scripted_shop.py:384-394`, `:901`) and refuses
the reserved blocks of shop20-25, Round 27 and Round 28 (976200-979999).

**Sparse lists and zero fill (read).** `round27_check.expected_treatment` (`:203-222`), `filled` (an unplayed pair
takes the control's game, `:561-563`), `deal_diff` / `win_diff` (`:566-585`), gates `round27_check.GATES` (`:108`),
`round28_check.GATES` (`:130`).

**What changes the baseline if edited in place (read).**
- `config_v2` / `config_v2_variant` output: the `lh` block changes; pins and manifests fail.
- Any byte of a `V2_SOURCES` file or a native `.rs`: `v2_digest` changes for every +ov2 arm.
- `LookaheadHandV2.choose`, `step_aside_reason`, `scrub`, `player_view_v2`: play changes, no identity changes
  (Surprise 6).
- A new key in the `counts` dict of `LookaheadHandV2`: a new `lh_*` row field in every LH v2 arm (`:211-212`,
  `:344`); `tests/test_shop11.py:36-37` fails.
- A new name in `DECISION_COLUMNS`: the `lh_decisions.csv` header changes for every LH arm
  (`rust_shop_panel.py:599`); `tests/test_shop07_lh.py:291` fails. A subclass `note()` can add keys for its own
  arm, as `LookaheadHandV2Var.note` adds `best_value`, `best_score` (`lookahead_hand_rule.py:465-468`).

**Minimal LHF footprint (inferred).** An ARMS entry with a new flag; a subclass of `LookaheadHandV2Var` that
overrides `choose` (and `note` for new keys), picked at `rust_scripted_shop.py:857-858`; `lh_config` branching on the
flag to its own config while `config_v2_variant` keeps its output; a Round 29 panel route; a `round29_check.py`. The
existing `n_face_down` column and `lh_face_down` counter can carry face-down counts; v2 sets them to 0 today
(`lookahead_hand_rule.py:366`).

## Q7. Divergence point and prefix identity

**Per-decision rows (read, measured).** `lh_log` rows: `DECISION_COLUMNS` (`lookahead_hand_rule.py:47-48`) plus
`best_value`, `best_score`: seed, step, k, ante, blind_key, net and LH type and targets, changed, need, hands_left,
discards_left, n_face_down, n_hand, seeds, seconds (measured on the R27 panel). `seconds` is stripped in comparisons
(`shop22_check.py:104`).

**Other streams (read, measured).**
- `blinds`: ante, blind_no, blind_key, entry_step, end_step, entry and end fields (`blind_recorder.py:43-46`;
  measured keys on the R27 panel).
- `hands`: one row per played hand with `step` (`blind_recorder.py:47-48`). Discards have no row.
- `events`: shop phases, no step column (`rust_scripted_shop.py:1757-1760`; `rust_shop_panel.py:120`).
- `hand_events`: ante and a boss flag, no step (`rust_shop_panel.py:104-107`).
- `ao_log`, `rr_log`, `rr_track`: `step` and `events_before`.
- No per-step action or state-hash record for non-s26 arms (`rust_scripted_shop.py:1818-1822`, `:1835-1836`).

**Two cut points (read, inferred).**
- *Control side, the earliest possible divergence:* the first routed decision at an F blind (Ante 4-7) where LH
  stepped aside. The baseline writes no row for it (Q1). It can be located only as the first hand-play step inside a
  `blinds` row with an F key, and only approximately (discards have no row). It is the first step where LHF can act.
- *Treatment side, the actual divergence:* the first LHF `lh_log` row with `blind_key` in `GATED_BOSSES` and
  `changed = 1`. Rows with `changed = 0` keep the games identical (`rust_scripted_shop.py:1570-1572`). The treatment's
  `lh_log` is the stream that marks it, via its `step` and `k`.

**How Rounds 27 and 28 cut (read).** `round27_check.prefix_failures` (`:469-505`) cuts at the first Ante 7-8 RR step
(`late_steps` `:440-444`) and compares events and blind rows before it. `round28_check.pair_failures` (`:835-877`)
cuts at the control's exit-23 firing (`cut_of` `:630-635`). Neither has a hand-play label, so neither transfers
as is. A prefix check for LHF can compare, below step S of the first changed F row: `lh_log` rows whose `blind_key` is
outside `GATED_BOSSES` (LHF writes a row at every F decision it plays, `changed = 0` included, and the baseline writes
none there), `hands` rows, `blinds` rows before that blind plus its entry fields, and `ao_log` / `rr_log` / `rr_track`
rows (inferred). `events` and `hand_events` can be cut only by ante (no step).

**Per-game counters differ even without a changed action (inferred from `lookahead_hand_rule.py:195-200`, `:368`).**
Every F decision LHF plays moves one count from `lh_stepped_aside` to `lh_decisions` and `lh_replaced` (and may add to
`lh_face_down`). A whole-game comparison (what Rounds 27 and 28 do when there is no cut, `round28_check.py:840-842`)
and the zero fill must strip or remap these four fields and the F-blind `lh_log` rows; otherwise a game whose LHF
choices all equal the network's fails as different.

**The game's RNG before divergence (read).** LH acts on the game only through the returned action.
`isolation_state` (game `state_hash`, which covers the RNG streams, engine `snapshot.rs:952-956`; the env's table
generator; numpy, Python and torch generators; wrapper counters) is asserted around every `choose`
(`rust_scripted_shop.py:1364-1376`, `:1557-1559`). Engine shuffles and draws, The Wheel's flips included, therefore
follow the actions only. After divergence The Wheel's `"wheel"` stream advances per card drawn (engine
`blind.rs:447`), so the flips differ between arms (inferred).

## Q8. Tests the build must keep green

- `notes/minimum_tests.md`: unit tests of changed files, one smoke at the final code, start models and module pinned,
  panel validity. The golden-record check only if `native/` or the observation code changes.
- `tests/test_shop09_lh.py`: LH v2 steps aside on `L3_wheel_exchange`, `L4_house_discard_after_luchador`,
  `L7_wheel_steel_tally` and the Acorn and Stone fixtures (`:45-51`); active invariance (`:54-64`); no deal read
  (`:67-69`). An LHF subclass must leave `LookaheadHandV2` passing these.
- `tests/test_shop20_arms.py`: pins `config_v2` and the variant configs and identity blocks (`:17-43`, `:106-115`).
- `tests/test_shop07_lh.py`: v1 placeholder, isolation, seeding, `DECISION_COLUMNS` header (`:25-46`, `:198-291`).
- `tests/test_rs_lookahead.py`: `rust_baselines.Lookahead` node for node against the recorded 42404f6 traces.
- `tests/test_shop11.py:36-37`: the LH v2 row fields.
- `tests/test_round27.py:45`, `tests/test_round28.py:65-67`, `tests/test_shop25.py:137`: the ARMS entries they pin.
- The `tests/test_shop09_*.py` set (gates, Stone, native parity) runs only if public_view or native code changes.

## Implications for the plan

Facts only: what a build must do or avoid.

1. Put all LHF code in `scripts/lookahead_hand_rule.py` (new subclass, new view, new config) and
   `scripts/rust_scripted_shop.py` (ARMS entry, player choice, `lh_config` branch), plus the panel route and a new
   checker. Do not edit any `V2_SOURCES` file or `native/*.rs`: that changes `v2_digest` for the baseline.
2. Do not edit `LookaheadHandV2`, `LookaheadHandV2Var`, `step_aside_reason`, `scrub`, `player_view_v2`,
   `config_v2`, `config_v2_variant`, the `counts` keys or `DECISION_COLUMNS`. No identity would catch a behaviour
   change there (Surprise 6); counter and column changes break recorded rows and tests.
3. Editing `lookahead_hand_rule.py` changes the shop26 arms' `CODE_FILES` hash. Say so if shop26 caches are still
   in use.
4. LHF's step-aside must keep gate J and the suppression rules. Skipping only the gate-F test makes the F tally rule
   reachable (Surprise 7).
5. LHF needs its own view: `player_view_v2` raises on a face-down card. Every card on a scoring board needs a full
   concrete dict, and node cards are looked up by sort id in the view's hand plus deck. A face-down card's true dict
   must never reach a board or a candidate helper; set `facing` explicitly on any stand-in.
6. The candidate helpers group by rank and suit. They need a stated rule for unknown cards, or per-sample identities.
   The current `best, s` then `options` structure assumes one known score; with hidden cards the action must be
   judged across samples, not chosen per sample (Sol r2).
7. The pool contract must settle three facts: the engine's draw pile excludes face-down hand cards (so pile plus
   face-down hand is the exact hidden multiset); the discard area cannot separate unseen discards; hand order encodes
   face-down ranks. The Mark's flip rule and The House's and The Fish's timing constrain any sample.
8. Seeding: keep `(LH_SEED, k)` per decision and the increment of `k` on every routed decision. Draw any hidden
   identity samples from the per-decision generator only. Then non-F decisions stay identical.
9. Cost: a decision costs about 1.5 ms per Scorer build, about 3.9 s mean on the Mac. S identity samples multiply the
   builds by about S (inferred). The 10^7 seed span holds for S up to several hundred at the recorded maximum.
10. Prefix checks must cut from the treatment's first changed F row. The baseline has no row at its F step-asides.
    Below the cut, compare `lh_log` rows outside F blinds only, and strip or remap `lh_decisions`, `lh_replaced`,
    `lh_face_down` and `lh_stepped_aside` in whole-game and zero-fill comparisons. Consider an LHF-only log key for the
    step-aside reason and the face-down count, added in the subclass's `note`.
