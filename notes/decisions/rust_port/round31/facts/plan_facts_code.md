# Round 31 facts plan: code facts for LD (last-hand dig)

Written 23 Nov 2026 by a read-only facts agent (Opus 5.5, high) for the Round 31 facts plan. This note gathers facts
only. It does not make the plan. Inputs: `round31/lever_decision.md`, `round31/lever_brief_r3.md` items 1-7, and
`advisor/round31_lever_{sol,opus}_r{2,3}.md`.

**Sources and paths.** Repository paths are relative to the round31-notes worktree (head 1a9c87e7a). The engine source
is `/home/lostcase/personal_projects/jackdaw-wt/score-api-023/crates/jackdaw-core/src/` (written below as `jd/`). That
checkout is at cb107f4, labelled "jackdaw 0.2.3+scoreapi.597d581". The vanilla Lua quotes come from the scratch copy
`/tmp/tmp.iGF2euy74c/`, which is not in the repository.

**Engine provenance (checked).** The production engine is the official jackdaw 0.2.3 wheel, not the score-API build:
- The Round 29 archive's `identity.engine` is `jackdaw-0.2.3-cp312-abi3-macosx_11_0_arm64.whl`, sha256 `cded1ff5...`
  (`ident.py`).
- `/home/lostcase/.cache/jdvenvs/py-rust023` reports `jackdaw 0.2.3` and `rust_score.api_available() == False`. The
  separate venv `py-rust023-scoreapi` reports `0.2.3+scoreapi.597d581` and `True`.
- `git diff --stat v0.2.3 cb107f4 -- crates/jackdaw-core/src` touches 7 files. The only edits are the analysis API:
  `random` swapped for `chance` or `chance_range`, one line each, in `joker/api.rs:147`, `joker/batch_b.rs:116`,
  `blind.rs:447`, `card.rs` (2 lines) and `scoring.rs:602`, plus additions to `rng.rs` and `debug.rs`.
- With no bound set, `chance` is `random` (`jd/rng.rs:742-746`). So game behaviour is the same in both builds, and the
  line numbers cited below for `blind.rs`, `scoring.rs`, `card.rs`, `flow.rs`, `event.rs`, `game.rs` and `joker/*.rs`
  hold for v0.2.3. `RollBound` and the `roll_bound` setter exist only in the score-API build.

**Diagnostics run.** Five small scripts in `/tmp/round31_facts_code/` (`keys.py`, `keys2.py`, `hookcount.py`, `lhfcount.py`,
`ident.py`). They read the Round 29 Stage B archive
(`~/personal_projects/balatro_rl/archive/round29/out/B??_{control,treatment}/ckpt/*.jsonl.gz`) and Opus r2's pickles
in `/tmp/round31_lever_opus/`. Two one-line version probes imported `rust_score` in the two venvs. No game, engine
step or training ran.

## Q1. LH v2's last-hand decision path

**Where the decision is made.** `LookaheadHandV2.choose`, `scripts/lookahead_hand_rule.py:356-396`. The arm uses
`LookaheadHandV2Var` (`:437-491`), which first runs `_check_draws` (a draw-convention counter that never affects the
choice, `:473-487`) and then calls the same `choose`.

1. Step-aside test first: `reason = step_aside_reason(game, ...)` (`:362`). If it fires, `choose` returns `None` and
   the network's own action stands (`:367-369`).
2. `k = self.k; self.k += 1` (`:364-365`). `k` advances on **every** routed call, step-asides included.
3. The view: `view = self._view(d)`, which is `player_view_v2(d)` (`:370`, `:353-354`). `need = blind.chips -
   game.chips`; `hands_left` and `discards_left` come from `current_round` (`:373-375`).
4. The legal moves: `offered_play` and `offered_disc` are maps from target tuple to table index. Each holds the entries
   of its type that pass the mask and contain Bell's forced card, if there is one (`:376-379`).
5. Seeds: `self.look.rng = np.random.default_rng([LH_SEED, k])` sets the hypothetical draws, and
   `rs.rng_context("independent", seed_base(LH_SEED, k))` wraps every preview (`:383-384`). `LH_SEED = 909_509`
   (`:223`). `seed_base(x, k) = x*10**12 + k*10**7` (`:106-107`). `SEED_SPAN = 10**7` is asserted after the decision
   (`:103`, `:394`). The deal is not used: "no seed reads it" (`:350`).
6. Root: `best, s = honest_best_play(live, hand, list(offered_play))`, the highest preview total over every legal play
   (`:385`, `:123-133`). It is stored as `self.last_best = (best, s)` (`:386`).
7. Shortcut: `if s >= need or discards_left == 0: out = offered_play[best]` (`:387-388`). No search runs, and
   `last_options` stays `[]`.
8. Search: `acts = self.look.options(...)`. Each option's value is stored as `self.last_options =
   [((kind, target), v), ...]` (`:390-391`).
9. Choice: `max(acts, key=lambda kv: (kv[1], kv[0][0] == "play"))` (`:392`). **On a tie the play wins.** A discard
   goes through `ScriptedPlayer.pick_discard(offered_disc, target, offered_play, best)` (`:393`).

**What "every searched option valued 0" means in code.** The search is `LookaheadV2._L.options`
(`lookahead_hand_rule.py:312-334`).
- The play option, when `hands_left - 1 == 0`, is `v = 1.0 if s >= need else 0.0` (`:314-315`). At `hands_left == 1`,
  play valued 0 is the same as `s < need`, and the shortcut already sent `s >= need` away.
- Each discard option uses a keep set from `pv.keep_sets_v2(hand, best)` (`:325`). Its value is the mean over
  `self.draws` (8) draws of `value(nh, rest, hands_left, discards_left - 1, need, depth - 1)` (`:327-332`).
  `value` returns 1 when some continuation reaches `need`, else 0 or a mean of means (`:302-310`, greedy playout
  `:289-300`).
- So the all-zero state is: `last_options` is non-empty and `max(v for _, v in last_options) == 0`. With 8 draws and
  depth 2, every value is a multiple of 1/64, so a rounded 0.0 is an exact 0.
- The log shows this as `best_value`, which is `round(max(v for _, v in last_options), 6)`, or -1 when no search ran
  (`:467`). All 1,245 plain-path triggers in Opus r2's set have `best_value == 0.0`, `hands_left == 1`,
  `discards_left > 0` and `lh_type == 0` (play) (`lhfcount.py`).
- The search uses `discards_left`, **not** `offered_disc` (`:324`). If the mask offers no discard, the search still
  values discard options, and `pick_discard` then falls back to the play (`scripts/rust_baselines.py:449-457`). So
  LD's "legal discard" test must read `offered_disc`, not `discards_left`.

**The public view.** `player_view_v2` (`lookahead_hand_rule.py:253-265`):
- It deep-copies `d`.
- It raises on a face-down hand card (`:259-260`).
- It scrubs every card in hand, deck, discard and play (`:261-263`). `scrub` sets `times_played = 0`, rebuilds
  `suit_nominal_original` from the current suit, and replaces a Stone's base with `STONE_BASE` (`:238-250`).
- It sorts the deck by `public_view.public_key` (`:264`). The key is (rank, suit, center, edition, seal, debuff,
  bonus + perma_bonus), with no rank or suit for a Stone (`scripts/public_view.py:116-125`).
- Python's `sorted` is stable, so cards with equal keys keep their live relative order, and their real `sort_id`s stay
  in the copy. The discard pile is scrubbed but keeps its live order.

**Step-asides.** `step_aside_reason` (`lookahead_hand_rule.py:268-278`) returns:
- `gate_f`: the blind key is The Wheel, The House, The Mark or The Fish, disabled or not (`public_view.py:41`,
  `:138-140`);
- `gate_j`: any joker is face down (Amber Acorn) (`:143-144`);
- `suppressed`: `scores_allowed` is false. That happens under gate J, or when the board holds Vampire or Midas Mask
  and the player owns any Stone card, or under F with a Steel Joker, Stone Joker or Driver's License and a face-down
  hand card (`:171-179`, sets `:45`, `:47`).

**Discard legality.**
- Engine: a Discard marker is legal when the hand is non-empty and `discards_left > 0` (`jd/legal.rs:61-67`). The env
  mask does the same and records the forced card's index (`crates/jackdaw-env/src/mask.rs:174-180`).
- Wrapper: under a forced card, every PlayHand or Discard entry without it is masked out
  (`scripts/balatro_wrappers.py:275-279`). `forced_card_index()` is `cache.forced_card` (`:259-262`).
- Controller: LH receives `m`, the controller-restricted mask (`scripts/rust_scripted_shop.py:1815`, `:1834`).
- LH's own filter is the `ok` lambda (`lookahead_hand_rule.py:377-379`).
- Hand size: discard entries come from the action table's card subsets. The table is capped by a combo budget:
  `LEGACY_COMBO_BUDGET = 200` ("random dropout of 18 combos per step") or `FULL_COMBO_BUDGET = 218` (every 1-5 card
  combo of an 8-card hand) (`scripts/compat_env.py:45-46`, `:121-124`; set in `balatro_wrappers.py:135-137`). I did not
  check which budget the arm runs or what a hand larger than 8 cards gets, so it is not established that every discard
  subset is in the table (Open 8).

**`keep_sets_v2`** (`public_view.py:220-263`). Without a Stone it is `hand_combos.keep_sets`
(`scripts/hand_combos.py:79-118`). The candidate keep sets are:
- the best play's cards, if there are at least 2;
- all paired cards;
- each 5-rank window with at least 4 ranks held (straight draws, at most 10);
- the top 5 cards of each suit with at least 4 cards (flush draws, at most 4);
- the top `max(3, n - 5)` cards by nominal.

A keep set that would discard nothing is dropped. One that would discard more than `MAX_DISCARD = 5` cards
(`hand_combos.py:21`) is padded with the highest other cards. The result is deduplicated and sorted, so at most 17
candidates and usually far fewer. The Stone branch applies the same rules with Stones last in the keep priority
(`public_view.py:227-263`).
- The preview board clears Bell's flag (`scripts/rust_score.py:563-565`, API route `:625-626`). That does not change
  scoring.

**Routing.**
- LH is called only when the network's own choice at a `selecting_hand` decision is a PlayHand or a Discard, and the
  ante is in `[from_ante, to_ante]` (`lookahead_hand_rule.py:461-463`; call site `rust_scripted_shop.py:1830-1834`).
- The live state hash, the env table generator, the global numpy, Python and torch generators, and the wrapper's
  counters are asserted unchanged around the call (`rust_scripted_shop.py:1833-1835`; `isolation_state` `:1569-1581`).
- The LH action must pass the mask (`:1844`) and replaces the network's (`:1850-1852`).

**The archived LH row.** It is written by `LookaheadHand.note` (`lookahead_hand_rule.py:195-209`) plus
`LookaheadHandV2Var.note` (`:465-468`), and stored per game as `lh_log` (`rust_scripted_shop.py:2200-2201`).
- Fields seen in the archive (`keys.py`): `seed, step, k, ante, blind_key, net_type, net_targets, lh_type, lh_targets,
  changed, need, hands_left, discards_left, n_face_down, n_hand, seeds` (NOPEEK seeds used), `seconds, best_value,
  best_score`.
- LHF rows add `lhf, path, pool_size, m_size, n_cand, guard_mark, guard_order, mark, v_gap, shortcut, h2_boards`
  (`lhf_rule.py:821-823`; `keys2.py`).
- F step-asides are separate rows with `row = "lhf_aside"` and `reason` (`lhf_rule.py:825-831`). Treatment records also
  hold `lhf_exec` (`rust_scripted_shop.py:2202`).
- Per game the record also holds `blinds` (with `entry_board` and `end_board` joker JSON, `outcome`, `chips`,
  `target`), `hands` (`total, chips, mult, hand_type, debuffed` per played hand), `game_end`, `row` and others
  (`keys.py`).

**Which first-trigger fields the archive can check** (for lever-decision check 6):
- Pre-action fields, checkable directly: `seed, step, k, ante, blind_key, net_type, net_targets, need, hands_left,
  discards_left, n_face_down, n_hand, seeds, best_value, best_score`, plus the LHF fields when present.
- Different by design at an LD trigger: `lh_type`, `lh_targets`, `changed` (LD discards), and `seconds` (wall time).
  `seeds` stays equal only if LD runs outside LH's `rng_context` (Q6).
- Absent from the archive: the hand and its cards, the mask and `offered_disc`, the forced card, the jokers at decision
  time (only blind-entry and blind-end boards exist), Lucky or Glass cards in hand, and the target of the best play
  when it differs from `lh_targets`. These need the instrumented control reruns.

## Q2. LHF: the plain path and the hidden path

**Scope.** `LHFHand(lhr.LookaheadHandV2Var)` (`scripts/lhf_rule.py:720-731`).
- Outside an F decision it calls LH v2 itself, `super().choose` (`:754-757`).
- An F decision is a Boss blind whose key is in `GATED_BOSSES` at ante 4-7, disabled or not (`:749-752`, `ANTES` at
  `:55`).
- At an Ante 8 Wheel, House, Mark or Fish, LH v2 steps aside with `gate_f`. **Every Ante 8 Boss trigger therefore runs
  through LH v2's own code, never LHF.**
- At an F decision, LHF steps aside on gate J or `suppressed` (`:763-773`). Gate F is not a step-aside there. `k`
  advances here too (`:766-767`).

**Path split.** `hidden = pub["n_face_down"] > 0 or pub["m_size"] > 0` (`:781`).
- Hidden path: `decide_hidden` (`:587-632`). It runs inside `rng_context("independent", seed_base(LH_SEED + 29, k))`
  with its own streams `default_rng([LH_SEED, k, 29, s, j])` (`:806`, `:558-560`).
- Plain path: `decide_plain` (`:689-716`). It runs inside `rng_context("independent", seed_base(LH_SEED, k))`, the same
  span as LH v2 (`:809-810`).

**Does "every option valued 0" mean the same on the plain path? Yes at the root.** I checked the code line by line:
- Same draw seed: `look.rng = np.random.default_rng([lhr.LH_SEED, k])` (`:701`).
- Same root: `best, s = lhr.honest_best_play(live, hand, list(play))` (`:704`).
- Same shortcut: `s >= need or dl == 0` (`:706-708`).
- Same option list: `look.options(...)` (`:709`). `LHFLook` subclasses `_LV2 = type(lhr.LookaheadV2(1, 1))` and does
  **not** override `options` (`:511-555`). The play value at `hands_left == 1` and the keep-set discards are therefore
  the same code as LH v2.
- Same tie to play: `max(acts, key=(v, kind == "play"))` (`:714-715`).
- What differs:
  1. `LHFLook.value` and `greedy_playout` add a terminal rule. They return 1 if `need <= 0`, and 0 if `hands_left <= 0`
     or the hand is empty, before scoring (`:529-555`). LH v2 would score an empty hand (`lookahead_hand_rule.py:289-310`).
     That happens only if a keep set is empty and the deck is empty.
  2. The board. The plain path builds its snapshot from public keys (`canonical_snapshot`, `:657-686`): the deck and
     known discards are `stand_in` cards with synthetic ids. LH v2 keeps the scrubbed real card dicts.
  3. The log. LHF rows record `best_value = ranked[0][1]`, the maximum (`:711-712`). `last_options` is set to
     `[(("f", ()), best_value)]` (`:798`). `last_best` is `((), best_score)`, so **the best combo is not stored**
     (`:799`). For a trigger state, read the control's combo from the returned index, `table[out].card_target`.
- Whether stand-ins and scrubbed dicts give equal search values is not established (see Open).
- Exposure: **7 of the 1,245** plain-path triggers are LHF-plain rows (`lhf == 1, path == "plain"`). The other 1,238
  are LH v2 rows (`lhfcount.py`).

**Where a new module hooks in.** Round 30's DC is the precedent: `dc_rule.py` has `module_sha256()` and `config()`
(`scripts/dc_rule.py:58-67`), an arm flag `dc=True`, `dc_arm()` (`rust_scripted_shop.py:480`), and an import for that
arm only (`:1060-1066`). For LD:
- A new `scripts/ld_rule.py` with `class LDHand(lhf_rule.LHFHand)`.
- Override `choose(rw, d, table, mask)`:
  1. `out = super().choose(...)`, exactly once, so `k` advances once.
  2. Return `out` unchanged unless every trigger test holds: `out is not None`; `self.last_reason == ""`; `self.last_f
     is None` or `self.last_f["path"] == "plain"`; `hands_left == 1`; `offered_disc` non-empty; `last_options`
     non-empty with a maximum value of 0; `table[out]` is a PlayHand; no Mr. Bones; and the bound is below `need`.
- Override `note` to add LD fields after `super().note(...)`, and `row_fields` and `start` for counters.
- Before `note()` runs, LD must not overwrite `last_options`, `last_best`, `last_f`, `last_reason`, `seeds_used`,
  `n_face_down` or `k`. The row is built from them (`lookahead_hand_rule.py:195-209`, `:465-468`;
  `lhf_rule.py:813-823`).
- Wiring needs edits to `rust_scripted_shop.py`, which is not pinned:
  - a new arm in `ARMS` that keeps `lhf=True` (the tracker hooks at `:1784`, `:2108` and `note_aside` at `:1841` key
    on `ctrl.lhf`) and `ao=True` (`tests/test_ao_rule.py`);
  - an `ld` flag that replaces `self.lh_player` after the LHF line (`:1042-1045`);
  - an `out["ld"] = ld_rule.config()` block in `rust_shop_panel.identity` (`scripts/rust_shop_panel.py:285-292`);
  - the Round 31 admission and the reserved-range edits.

**The arm.** `"LHF2RR78AOa4": dict(scripted=False, money=False, lh=2, ao=True, lh_var=(8, 2, 4, False, 8),
rr78=True, lhf=True)` (`rust_scripted_shop.py:132-133`).
- `lh_var` is `LookaheadHandV2Var(draws=8, depth=2, from_ante=4, peek=False, to_ante=8)`
  (`lookahead_hand_rule.py:445-450`).
- It is passed to `LHFHand(*lh_var)` (`rust_scripted_shop.py:1040-1045`). The plain path reuses
  `self.look.draws/depth` (`lhf_rule.py:810`).
- Its identity: `lh_config(arm) = config_v2_variant(*lh_var)` (`rust_scripted_shop.py:164-169`;
  `lookahead_hand_rule.py:406-415`) and `lhf_rule.config(*lh_var[:2])` (`rust_shop_panel.py:289`;
  `lhf_rule.py:72-77`).

**Pins.**
- `tests/test_round30.py:147-156`: no `git diff` since `FREEZE = "f6b0baa46"` (`:28`) in `native/`, the `V2_SOURCES`
  (which include `rust_score.py`, `public_view.py:438-439`), `lookahead_hand_rule.py`, `lhf_rule.py`,
  `rust_baselines.py`, `obs_compat.py`, `blind_recorder.py` and `crash_capture.py`; plus `pv.digest() == V2`, the rr78
  digest, and `lhf_rule.module_sha256() == LHF = 36fd7ed3...` (`:29-31`).
- The current `sha256(lhf_rule.py)` is `36fd7ed3ad7c...60fe`, which matches. `git diff --stat f6b0baa46` on the four
  hand-play files is empty.
- `tests/test_round29.py:970-980` pins `lh_config` by `LH_BLOCK_SHA`, and the `lhf` identity block and its module hash.
- **`rust_score.py` is pinned too.** LD must use its public and private API without editing it.

## Q3. The score previews and a public-information upper bound

**The two preview routes** (both disable The Hook):
- Dict route: `Scorer._edited_dict` sets `b["disabled"] = True` for `bl_hook` (`rust_score.py:560-562`), clears Bell's
  flags (`:563-565`), and in independent mode replaces `rng` with `fresh_rng(seed)` (`:566-569`).
- API route: `_init_api` calls `debug_set_blind_disabled(True)` (`:621-624`). It returns False, so the dict route is
  used, whenever `self.seed is not None`, which is always the case in independent mode (`:604`). **LH and LHF previews
  therefore always take the dict route.** The production wheel has no score API anyway (`api_available() == False`;
  see Engine provenance), so in production only the dict route exists.

**Independent mode.** `rng_context(mode, seed_base)` saves the module's mode and counter, sets both, and restores them
in `finally` (`:138-151`). Each `Scorer` build takes one `NOPEEK<n>` seed (`take_seed`, `:154-158`; `:530`). The
board's RNG is built from that string alone (`fresh_rng`, `:161-163`). Nothing is read from the live streams.

**Constants.**
- `SCORE_ROLL_KEYS = {misprint, lucky_mult, bloodstone, space}` (`:83`).
- `CONSTANT_ODDS` (glass 4, lucky_mult 5, lucky_money 15) (`:259`).
- `OWN_ODDS` (`:260-263`).
- `CHANCE_JOKERS = {misprint, bloodstone, space, business, reserved_parking, 8_ball}` (`:264`).
- `CHANCE_CARDS = {m_lucky, m_glass}` (`:265`).
- `HIGH_N = 1e9` (`:268`).
- `DOLLAR_JOKERS = {bull, bootstraps}` (`:270`).
- `mismatch_reasons` names "random" (Misprint, Bloodstone, Space Joker, or a played Lucky card), "hands_left" (Acrobat,
  Dusk) and "the_hook" (`:919-934`).
- `lucky_roll_bound` counts the worst-case Lucky rolls with retriggers (`:374-399`).

**The existing upper-bound machinery.** `Scorer.bounds(combo)` returns (low, high) (`:822-837`).
- High board, dict route: `_apply_high` sets `probabilities_normal = 1e9` and Misprint `min = max` (`:459-463`).
- High board, API route (score-API build only, never in production): a clone with `roll_bound = "high"`
  (`:638-645`). In the engine, `Rng::chance` returns 0.0 and `chance_range` returns `max` (`jd/rng.rs:480-495`,
  `:742-760`; Python setter `crates/jackdaw-py/src/lib.rs:463-490`).
- On a board with no chance joker and no Lucky or Glass card in the hand (`is_static_deterministic`, `:466-470`),
  `bounds` returns the plain preview for both ends (`:831-833`).
- `honest_view.score_bounds` already uses `bounds` for obs features (`scripts/honest_view.py:121`, `:149`).
- Empirical support: `test_rust_bounds_contain_rusts_own_play` asserts `lo <= real play <= hi` on more than 5,000
  fixture combos, excluding live Hook and face-down cases (`tests/test_rs_score_bounds.py:230-252`). **It skips on this
  box**: `JRU_S2DATA` and `JRU_S54DATA` default to `/tmp/jru/...`, which is missing (`tests/test_rs_score_support.py:53-54`).

**Every random step between pressing play and the score** (untruncated grep of `rng.` and `.roll(` across `jd/`,
classified by when each runs):
- **Before scoring:** The Hook's pair pick, `rng.seed("hook")` + `element_index` (`jd/blind.rs:360-377`).
- **During scoring:**
  - Space Joker in the `Before` context (`jd/joker/batch_b.rs:368-379`), followed by `level_up_hand`
    (`jd/scoring.rs:292-297`);
  - Lucky mult (`jd/card.rs:999-1004`);
  - Lucky money (`jd/card.rs:1047-1063`);
  - Bloodstone (`jd/joker/batch_c.rs:312-315`);
  - Business Card (`:259-262`);
  - Reserved Parking on held face cards (`:372-375`);
  - Misprint (`jd/joker/batch_b.rs:110-117`);
  - 8 Ball (`jd/joker/batch_c.rs:181-187`; makes a Tarot, no score effect).
- **After the total's inputs are fixed:** the Glass shatter roll (`jd/scoring.rs:598-606`). The loop at `:586-635` does
  not change `hand_chips` or `mult`, and `total` is computed at `:660`. A shatter cannot change the same hand's total.
- **Elsewhere, outside play:** packs, shop, pools, selection, round start, Gros Michel and Cavendish at round end
  (`jd/joker/batch_a.rs:63`), Madness, Certificate, To Do List, Invisible Joker, Perkeo, deck shuffles; and
  Cerulean Bell, Crimson Heart and The Wheel at `drawn_to_hand` (`jd/blind.rs:403`, `:427`, `:447`). Crimson Heart's
  debuffed joker is chosen after the previous hand, so it is in the snapshot at decision time.
- **Readers of `probabilities_normal`:** only chance checks (`jd/joker/api.rs:140-148`, `jd/card.rs:1004`, `:1057`,
  `jd/scoring.rs:603`, The Wheel `jd/blind.rs:448`) and the Oops! All 6s toggles (`jd/cards.rs:122`, `:188`). So 1e9
  changes nothing besides chance outcomes.

**(a) Rolls at their maximum.** The high board makes every chance roll succeed on every retrigger, Blueprint and
Brainstorm copies included, and sets every Misprint roll to `max`. Each listed success raises or keeps the total:
- Misprint gives +mult;
- Bloodstone gives ×1.5;
- Space Joker levels the hand up in `Before`, which runs after The Arm's level-down in `blind_debuff_hand`
  (`jd/scoring.rs:277-298`);
- a Lucky card gives +mult;
- Lucky Cat gains XMult on a Lucky trigger before its main step (`jd/joker/batch_c.rs:142-151`);
- money effects only add to Bull and Bootstraps (see (c)).

Oops! All 6s is subsumed by `N = 1e9`. On that reading, the high board is a **candidate** upper bound for every roll
case. It is conditional on this monotonicity reading and on an acceptance replay (Open). The archive holds no board
state at the trigger, so the replay must recreate the state.

**(b) The Hook.** The engine:
- `press_play` queues `HookDiscard` before `PlayHandQueued` (`jd/flow.rs:414-440`, `jd/blind.rs:338-343`).
- The queue is FIFO (`jd/game.rs:266-272`, `:307`), so the discard runs before `evaluate_play`.
- `hook_discard` picks `min(2, held)` distinct held cards with `rng.seed("hook")` (`jd/blind.rs:360-377`).
- It discards them through `discard_cards_from_highlighted(true)`. That fires `PreDiscard` (with `hook`) and `Discard`
  on every joker, and `RemovePlayingCards` for destroyed cards. It skips only the discard counter (`jd/flow.rs:453-516`).
- It sets `triggered = true` (`jd/blind.rs:342`).
- A disabled Hook does nothing: `active_boss()` returns `""` when `disabled` (`jd/blind.rs:67-72`). Vanilla Lua also
  returns early, `if self.disabled then return end` (`blind.lua:465`).

Effects that can make the live total **higher** than the Hook-disabled preview:
- held-card readers that rise when cards leave: Raised Fist (lowest held rank, `jd/joker/batch_c.rs:387-391`) and
  Blackboard (every held card black, an empty hand qualifies, `jd/joker/batch_b.rs:207-216`);
- discard scaling read in the same hand: Castle (`jd/joker/batch_d.rs:627-649`), Hit the Road (`:654-672`) and Yorick
  (`:694-708`);
- money that lands before scoring and feeds Bull or Bootstraps: Mail-In Rebate's `ease_dollars` (`:589-602`) is queued
  behind `PlayHandQueued` and so lands before `EvaluatePlay`; Trading Card pays and destroys a single first-discard card
  (`:607-622`). Faceless Joker pays through a nested event that lands after scoring, and it needs 3 face cards anyway
  (`:562-583`);
- Matador, which pays when `blind.triggered` (`jd/joker/batch_d.rs:408-419`). The Hook sets that flag, the
  Hook-disabled preview does not, and `pay_now` buffers the money for a later Bull or Bootstraps (`:87-91`);
- Canio, when Trading Card destroys a face card: its `RemovePlayingCards` branch raises `caino_xmult` at once
  (`jd/joker/batch_d.rs:508-517`, read at `JokerMain` `:518-521`; fired from `jd/flow.rs:499-504`).
- Glass Joker does **not** gain within the hand. Its gain goes through two nested events (`:430-438`, `:473-482`),
  and FIFO order puts the inner one behind `EvaluatePlay`. I read this from the queue order; no test has checked it.

Effects that can only lower it: Baron, Shoot the Moon, Mime, Steel held cards, Red-seal held repeats, Reserved Parking
money, Green Joker (`jd/joker/batch_b.rs:434-452`) and Ramen (`jd/joker/batch_d.rs:678-690`).

**A maximum over all pairs of discarded held cards is not enough by itself.** Each pair must be scored with the discard
contexts and the `triggered` flag. No forcing hook exists for the pair: `roll_bound` covers only `chance` and
`chance_range`, not `rng.seed("hook")` (`jd/rng.rs:742-760`). The repository has no helper that searches a "hook"
stream state for a chosen pair. `stream_state_with_rolls_at_least` handles chance thresholds only
(`rust_score.py:405-418`).

Exposure: **12 of the 1,245** plain-path triggers are at `bl_hook`. One of them has Raised Fist on the blind-entry or
blind-end board, so decision-time jokers are not established (`hookcount.py`). Opus r2: the 4 lower real totals on
no-roll boards are all at The Hook, and none is higher.

**(c) Money inside the hand.** The engine scores it within the hand:
- Bull and Bootstraps read `dollars + dollar_buffer` at `JokerMain` (`jd/joker/batch_b.rs:72-75`, `:165-170`,
  `:197-205`). Vanilla Lua does the same (`card.lua:3936` for Bull).
- Played cards feed the buffer at once: a Gold seal's $3 and Lucky money (`jd/scoring.rs:191-197`, `jd/card.rs:1047-1063`).
- So do Golden Ticket, Business Card, Rough Gem and Reserved Parking through `dollars()` → `buffer_dollars`
  (`jd/joker/batch_c.rs:94-102`, `jd/joker/api.rs:155-159`), and Matador and To Do List through `pay_now`
  (`jd/joker/batch_d.rs:87-91`). All of these run before the `JokerMain` loop (`jd/scoring.rs:517`), except Matador,
  which pays inside it and therefore counts for a Bull or Bootstraps placed after it.
- Gold cards held in hand pay only at round end (`h_dollars`, `jd/round.rs:119-137`). They are not in the hand's score.
- The Tooth queues one `EaseDollars(-1)` per played card when it runs (`jd/event.rs:264-268`). That lands before
  `EvaluatePlay` (FIFO), and the honest view lets the engine charge it (`rust_score.py:12-13`, VIEWS `:326-330`). So
  the preview models it.
- The Ox sets `dollars = 0` at the start of `evaluate_play` when the most-played hand is played (`jd/blind.rs:324-333`
  via `jd/scoring.rs:277`). The preview models that too.
- Random money (Lucky money, Business Card, Reserved Parking) is covered by the high board: N = 1e9 makes every one
  pay. Bull and Bootstraps never fall when money rises.
- Exposure (blind-entry or blind-end boards): Bull or Bootstraps on 196 of the 1,245 triggers, 5 of them with Business
  Card or Reserved Parking (`hookcount.py`). Lucky cards in hand are not logged.

**(d) Other sources checked.** All deterministic at the decision and run by the preview's real engine step:
- Hiker (`jd/joker/batch_c.rs:130-138`), Vampire (`jd/joker/batch_b.rs:545`; Stone cases are step-asides), Midas Mask
  (`:527-541`), Ride the Bus (`:340`), Hologram (only on `PlayingCardAdded`, `jd/joker/batch_e.rs:93-99`);
- Acrobat and Dusk: the engine lowers `hands_left` before scoring (`jd/flow.rs:424`), and the honest view adds nothing;
- The Arm, Flint, Psychic, Eye, Mouth, Ox and Tooth;
- Crimson Heart and Verdant Leaf debuffs, which are in the snapshot;
- Glass destruction and card destruction, which happen after the total.

The only view edits besides The Hook and Bell are the scrubbed `times_played` (no engine scoring code reads it;
`suit_nominal_original` feeds only the sort key, `jd/card.rs:254`), the Stone base, the deck order and the RNG. Mr.
Bones is a round-end save. The preview's `saved` reads it separately (`rust_score.py:773-784`).

**The list for item 1** (the same hand's score is random, or depends on in-hand state the preview does not model):

| Source | Covered by the high board? | Cheap bound | Cost |
|---|---|---|---|
| Misprint, Bloodstone, Space Joker, Lucky mult (incl. retriggers, copies, Lucky Cat) | yes | `Scorer.bounds(combo)[1]` | one extra Scorer build (one NOPEEK seed), one board, one preview |
| Lucky money, Business Card, Reserved Parking feeding Bull or Bootstraps | yes | same | same |
| The Hook's pair, with Raised Fist, Blackboard, Castle, Hit the Road, Yorick, Mail-In Rebate or Trading Card money, Matador's trigger, or Canio | **no** | none in code | exclusion: 0; pair enumeration needs a new stream-forcing helper |
| Glass shatter, 8 Ball, Crimson Heart, Wheel, Bell | n/a: no effect on this hand's total | — | — |

**Caveats on the bound call.**
- `bounds()` builds the **low board first** (`rust_score.py:834-835`). That can run the stream search and raise
  `BoundsRouteError` (`:405-418`, `:806-811`). There is no public high-only call: `low()` exists (`:839-845`), `high()`
  does not.
- A high-only bound needs the private `_high_pair()` and `_play()`, or `_board("high", rs._apply_high)`
  (`:648-662`, `:685-688`, `:704-747`). They are readable from a new module without editing the pinned file.
- The combo to bound is the control's executed play, `table[out].card_target`, which is LH's `best`.

## Q4. A forced-roll or max-roll helper

- **Yes, one exists.** `Scorer.bounds` with `_apply_high` (dict route) or `roll_bound = "high"` (API route), as
  described in Q3. Only the dict route is available on the production wheel and in independent mode.
- Pinning streams one at a time is not needed for rolls. The high mode forces every chance roll and every range roll at
  once.
  - The engine's mode is global on the board's RNG (`jd/rng.rs:731-760`).
  - The dict route reaches the same result through `probabilities_normal` and Misprint's `min/max` (`rust_score.py:459-463`).
  - The two routes are tested equal (module docstring `:27-36`; `tests/test_rs_score_api.py`).
- The independent mode builds each board's RNG from a NOPEEK string (`:161-163`, `:566-569`). On the high board, the
  chance rolls no longer depend on that RNG.
- The only per-stream forcing in the code is the low plan's `stream_state_with_rolls_at_least`. It searches for a
  stream value whose next n rolls clear a threshold (`:405-418`, used at `:455-456`).
- No forcing exists for `rng.seed` pick streams such as `hook`.

## Q5. Mr. Bones at decision time

- In the decision snapshot `d` (`rs3.snapshot_of(rw.cache).d`, `rust_scripted_shop.py:1831`), look for any entry of
  `d["areas"]["jokers"]` with `center == "j_mr_bones"`. That is the constant `MR_BONES` (`rust_score.py:256`), and
  `_saved` uses the same test plus `not j.get("debuff")` (`:783`).
- On the live game: `str(j.key)` over `rw.cache.game.jokers`, as `public_view.joker_keys` does (`public_view.py:167-168`).
- A routed decision never has a face-down joker, because gate J steps aside (`lookahead_hand_rule.py:274-275`).
- In the archive, jokers appear only on the blind-entry and blind-end boards (`blinds[*].entry_board`, `end_board`,
  key `key`) and in `row.jokers_at_end`.
- Suggested test for LD: presence, debuffed or not. A debuff can change by the next hand.
- Opus r2's trigger set covers lost games only (`/tmp/round31_lever_opus/trig.py:21-36`), so a game Mr. Bones saved
  never enters it. None of its 1,245 plain triggers has Mr. Bones on the entry or end board (`hookcount.py`).

## Q6. Determinism

**No choice reads the wall clock or a live generator.**
- LH v2 seeds come from `[LH_SEED, k]` and `seed_base(LH_SEED, k)` only (`lookahead_hand_rule.py:383-384`).
- LHF plain uses the same seeds (`lhf_rule.py:701`, `:809`). LHF hidden uses `[LH_SEED, k, 29, s, j]` and
  `seed_base(LH_SEED + 29, k)` (`:558-560`, `:806`).
- `project` replaces the board RNG with `fresh_rng("LHF29")` (`lhf_rule.py:302`).
- `seconds` (`time.perf_counter`) is logged only (`rust_scripted_shop.py:1833`, `:1845`).
- `isolation_state` asserts the global and live generators unchanged (`:1833-1835`).
- The network acts with `deterministic=True` (`:1828`).

**What LD must avoid so that the prefix up to the trigger is unchanged** (Opus r2's argument):
1. Call `super().choose` exactly once per decision. A second call advances `k` and shifts every later seed.
2. Run its own previews in its own `rng_context` with a base outside `seed_base(LH_SEED, k)` and
   `seed_base(LH_SEED + 29, k)`, and after LH's context has closed. Then LH's `used` count, and the `seeds` field, stay
   the same. `rng_context` restores the counter (`rust_score.py:143-151`).
   **Every LD Scorer must be built inside an independent context, or it leaks hidden information.** The default mode
   is copy (`rust_score.py:93`), where `take_seed` returns None (`:156-157`). `_edited_dict` then keeps the snapshot's
   own `rng` section, the live streams, because it replaces `rng` only when a seed was taken (`:566-569`). On a
   score-API build, copy mode would also take the API route, which clones the live game and bypasses the view
   (`:604-612`; `lookahead_hand_rule.py:22-24`). Either way the preview would roll the real live rolls. That is the
   information-leak stop in lever item 4.
3. Draw samples only from its own `np.random.default_rng([...])`. Global numpy, Python or torch would fail the
   isolation assert. Do not reuse `self.look.rng`. LH reseeds it per decision (`lookahead_hand_rule.py:383`), so reuse
   would not leak forward, but it would tie LD's samples to LH's.
4. Read only `d` through a deep-copying view (`player_view_v2` copies, `:257`), plus board clones. Never step the live
   game or the env, whose table generator is in `isolation_state`.
5. Cap work by counts, never seconds (lever-decision check 3).
6. Leave the logged state untouched (Q2), and leave the LHF tracker untouched. Its `before_live` runs on the executed
   action after `choose` (`rust_scripted_shop.py:2108-2109`).

If LD declines at a candidate (the bound fails or Mr. Bones is present), it returns `out` unchanged and the replay
equals the control.

## Open for the facts stage (needs a test or a probe)

1. **Acceptance replay of the high bound.** Recreate each archived roll-board trigger by replaying the control to its
   terminal decision. Check `high >= real total` (`hands[-1].total`) on all 334, and `high == preview` on the no-roll
   boards. The archive has no board state, so this costs a replay per game. Also restore `/tmp/jru` stage-2 data, or set
   `JRU_S2DATA` and `JRU_S54DATA`, so `test_rust_bounds_contain_rusts_own_play` runs instead of skipping.
2. **Monotonicity of the high board.** No code proves that every chance success raises the total. A probe should
   compare `high` against forced-miss boards on fixtures holding Bull or Bootstraps with Lucky, Business or Parking, and
   Lucky Cat.
3. **High-only call.** Decide between `bounds()`, which builds the low board and can raise `BoundsRouteError`, and the
   private `_high_pair`/`_play`. Test the chosen call on fixtures, including a node holder from `ViewLive`.
4. **Cost per trigger** of the bound and of LD's discard ranking, timed on the Mac and Linux at the 99th percentile.
   Not measured here.
5. **The Hook.** Exclude all 12 (recommended), or build and test a hook-stream forcing helper with the discard contexts
   and `triggered` included.
6. **LHF plain against LH v2.** Do stand-in cards and scrubbed cards give equal search values? 7 triggers are affected.
   Also the empty-hand branch, where LH v2 scores an empty hand and LHF returns 0.
7. **Unseen-order invariance.** Reordering equal-key deck cards keeps their real `sort_id`s in LH v2's view. Test that
   permuting the true pile leaves LH's options and LD's choice unchanged. LD can make this structural by sampling from
   public keys only.
8. **`offered_disc` non-empty** at each archived trigger. The archive lacks the mask, so the instrumented reruns must
   check it. Also find out which combo budget the arm runs (200 with random dropout, or 218), so the plan knows whether
   every discard subset is in the table.
9. **Decision-time jokers.** Mr. Bones, Hook-sensitive and roll jokers at the trigger. The archive has only blind-entry
   and blind-end boards, plus no Lucky or Glass cards in hand.
10. **Engine provenance.** Settled at the version level (production is official 0.2.3; the core diff to cb107f4 is the
    analysis API only). Not done: a read of the official v0.2.3 tree's `rng.rs` (its line numbers differ) and a
    re-check on the Mac wheel that the pilot will use.
