# Round 29 (LHF) engine and real-game facts

Facts for the plan council on two questions: which unseen-card pool a real player can read at The Wheel, The House,
The Mark and The Fish (the honesty contract), and whether fresh deals can be screened by their Antes 4-7 bosses
without playing them. Facts and options only, no plan. Gathered 21 Nov 2026 by a Round 29 facts worker (Opus 5.5).

**Labels.** *read*: I read the code at the cited line. *measured*: `engine_probe.py` printed it
(`engine_probe.out`). *inferred*: follows from read facts, not run.

**Sources and versions.**
- Repo: `round29` worktree at 181df5bdc. Python `~/.cache/jdvenvs/py-rust023/bin/python`, jackdaw wheel 0.2.3 from
  `~/.cache/jdrust/wheel023/jackdaw-0.2.3-cp312-abi3-manylinux_2_28_x86_64.whl` (`_core.abi3.so` sha256 db408f98...).
- Engine source: `~/personal_projects/jackdaw-wt/score-api-023` at **cb107f4** (v0.2.3 plus the score API). Against
  tag v0.2.3, only `blind.rs` (one line, Wheel `random` -> `chance`), `card.rs` (Lucky Card, same change) and `rng.rs`
  (+122 lines, roll-bound mode) differ among the files cited here (measured, `git diff --stat v0.2.3 HEAD`). In live
  play `chance` equals `random` (`rng.rs:744-750`), so the cited behaviour is the wheel's (inferred).
  Engine paths below are relative to `crates/jackdaw-core/src/` unless named.
- **Vanilla game: Balatro 1.0.1o** (`globals.lua:1`), extracted read-only from the owner's
  `~/.local/share/Steam/steamapps/common/Balatro/Balatro.exe` (sha256
  `0d75fe164accf3312734d4b37ac98788dd15f0b8e4f9bb8b7f90c4e59de93f47`) with
  `unzip -o -q Balatro.exe '*.lua'` into a scratch folder. Lua citations are **vanilla line numbers**, with the
  lovely game-dump line in brackets where it differs, written `[dump N]`.

## Surprises first

1. **The lovely game-dump is not vanilla.** Its `.lua.json` sidecars list no patches (`"entries": []`), but the files
   contain Steamodded code (`SMODS.pseudorandom_probability`, `SMODS.to_area`, `obj.stay_flipped` hooks; read,
   `game-dump/blind.lua:661-678`, `functions/common_events.lua:402-411`). The owner's install runs smods and
   balatrobot (`Mods/`). I cite the vanilla extract. For every function cited below I diffed vanilla against the dump:
   `CardArea:emplace`, `Card:flip`, `G.UIDEF.deck_preview` and the cited part of `G.UIDEF.view_deck` are identical
   (measured, empty `diff`). `Blind:stay_flipped`, `Blind:disable`, `draw_card`, `CardArea:draw_card_from`,
   `Card:is_face` and `Card:get_nominal` differ only by Steamodded hooks and scaling, with the same meaning for vanilla
   bosses and cards (inferred).
2. **Hand order is a public channel for face-down cards.** Every draw into the hand re-sorts the whole hand by
   `get_nominal` (rank, then suit), and the sort ignores facing (read, vanilla `cardarea.lua:577-590`,
   `common_events.lua:418-420` [dump 420], `card.lua:950-955` [dump 1158]). jackdaw does the same
   (`flow.rs:357-383`). Measured on deal 966000 under a forced House: after a discard the hand reads
   `AceC:f KingC:b 10C:b 9S:b 9H:f 8S:b 4S:b 2S:b`, so each face-down card's slot between face-up cards bounds its
   rank. The real player sees this. The multiset pool below is therefore not all the public information; using only
   the pool withholds the order channel (honest, less informed).
3. **Discarding a face-down card keeps it in the real game's "remaining" view, and jackdaw cannot reproduce that
   view from one snapshot.** The real game keeps a per-card flag `ability.wheel_flipped` through the discard
   (A1, A2). jackdaw has no such flag and writes discard cards face up in the snapshot (B5).
4. **The Mark's pattern reveals rank class.** Without Pareidolia, a face-down card under The Mark is exactly a J, Q
   or K (not Stone), and a face-up drawn card is not (read `card.lua:957-969`; measured on 966001). The other three
   bosses' patterns carry no identity information.
5. **Bosses are a pure function of the deal unless the network skips a blind or redeems Hieroglyph/Petroglyph.**
   Both actions are live in the network's mask on the panel's env stack (measured), so the deal screen is not proved
   under the current recipe (C8).
   Director's Cut and Retcon are harmless: the RerollBoss action is not in the action table.
6. **A no-play boss list exists and matches every recorded boss.** An engine chain (snapshot edit + CashOut, no hand
   played) and an independent Python replica agree on all 600 spent deals and with all 3,785 recorded
   (deal, ante) Boss pairs (C9).

## A. Real game: what a player sees

### A1. When `wheel_flipped` is set and cleared

- **Set** in exactly one place: `CardArea:emplace(card, location, stay_flipped)` sets `card.ability.wheel_flipped =
  true` when the area is `G.hand` and `stay_flipped` is true (read, `cardarea.lua:41-43` [dump 58-60]). The same call
  leaves the card face down (`cardarea.lua:38`).
- `stay_flipped` comes from `G.GAME.blind:stay_flipped(to, card)`, recomputed inside `draw_card`'s event and
  `CardArea:draw_card_from` for every card moved (read, `common_events.lua:402` [dump 402], `cardarea.lua:600`
  [dump 636]); the caller's `stay_flipped` argument is overwritten by this local. It is true only when `to == G.hand`
  and the blind is not disabled (`blind.lua:605-622` [dump 661-678]). So the flag covers **all four bosses alike**
  (and the `flipped_cards` challenge rule, `cardarea.lua:601-604`, outside this recipe). All hand draws go through
  these paths (`state_events.lua:355-377`, `draw_from_deck_to_hand`) (read).
- Cards put straight into the hand bypass `stay_flipped` and arrive face up: Cryptid copies (`card.lua:1212`) and
  DNA copies (`card.lua:3508`) (read). Cryptid copies the source card's whole `ability` table
  (`common_events.lua:2161-2167`), so a Cryptid on a face-down card makes face-up copies that still carry the flag
  (inferred; edge case).
- **Cleared** by:
  - `Card:flip()` from back to front (read, `card.lua:4118-4119` [dump 4470-4471]). This covers a card **played**
    (moved to `G.play`, type `play`, so `emplace` flips it, `cardarea.lua:38`; `game.lua:2262`), the hand flip in
    `Blind:disable`, and a Tarot or Spectral that flips its targets over and back (`card.lua:1108`, `1148`): the card
    ends face down but without the flag (inferred).
  - `Blind:disable()` for The Wheel, House, Mark or Fish: flips face-down hand cards up and clears the flag on **every**
    playing card, discards included (read, `blind.lua:364-373` [dump 406-415]).
  - `new_round()`: clears the flag on every playing card at the start of each round (read,
    `state_events.lua:307-309` [dump 255-257]).
- **Not cleared** by a discard, by the end of the round (`end_round` moves hand to discard to deck,
  `state_events.lua:237`, `250`), or by the shop (read). The flag lingers until the next `new_round`, but the
  remaining view is only offered during a round (A2).

### A2. Discards, plays and the views

- **A face-down discard stays "remaining".** Discard moves cards with `draw_card(G.hand, G.discard, ...)`
  (read, `state_events.lua:420`). `emplace` into a `discard` area does not flip a face-down card
  (`cardarea.lua:38`), and `align_cards` turns discard cards face down with `flip()` from front to back, which never
  clears the flag (`cardarea.lua:425-427`, `card.lua:4114-4116`). Both views count a card as remaining when
  `card.area == G.deck or card.ability.wheel_flipped` (read, `UI_definitions.lua:513` [dump 570] and `3264`, `3295`
  [dump 3491, 3522]). So a face-down discard is never subtracted out; its identity stays hidden (inferred).
- **A face-down card that is played is revealed** before scoring: `play_cards_from_highlighted` draws it to `G.play`
  (`state_events.lua:483`), where `emplace` flips it face up (read). While selected in hand, a face-down selection
  shows hand name `????` (read, `cardarea.lua:174-180` [dump ~201]).
- **The discard pile has no view.** `G.discard` sits off screen (`x = jokers.x + jokers.w/2 + 0.3 + 15`, read,
  `common_events.lua:18`), its cards are face down (`cardarea.lua:425-427`), and no UI lists it (read: no other
  reference found). The "Remaining" tab greys every card that is neither in the draw pile nor flagged, so face-up
  hand cards, played cards and face-up discards appear together as greyed (read, `UI_definitions.lua:3264-3266`).
- **The two views.** (a) Hovering the deck during `SELECTING_HAND` shows `G.UIDEF.deck_preview`: rank counts, suit
  counts with "effective" counts in brackets (`is_suit`, e.g. Wild), a Stone count, and the text "Numbers may be lower
  due to the N cards drawn face down" (read, `game.lua:3010-3019`, `UI_definitions.lua:469-615`,
  `localization/en-us.lua:4213-4214`). (b) The View Deck button opens `deck_info` with a "Remaining" tab whenever
  the state is `SELECTING_HAND`, `HAND_PLAYED` or `DRAW_TO_HAND` (read, `button_callbacks.lua:1408-1419` [dump 1423],
  `UI_definitions.lua:3104-3127`). It draws a copy of every playing card, greyed unless remaining, with tallies.

### A3. The public unseen pool

At any decision inside a face-down boss blind, the real player can read this multiset (inferred from A1-A2):

```
Pool = Deck (draw pile)
     ⊎ { c in Hand    : c.facing == back }
     ⊎ { c in Discard : c entered the hand face down this round, has not flipped face up since,
                        and the blind has not been disabled }
     = Owned − FaceUpHand − Play − { c in Discard : not flagged }
```

- `|Pool|` and the flagged count N (`|face-down hand| + |face-down discards|`) are shown. The player knows how many
  hand cards are face down, so the number of face-down discards is public too (inferred).
- After `Blind:disable` (Chicot, Luchador) all flags clear: the pool becomes the draw pile alone, and the identities of
  the face-down discards become public by subtraction (inferred from `blind.lua:364-373`).
- **What the view shows per card.** The Remaining tab shows full card copies: enhancement, edition, seal and debuff are
  copied (read, `copy_card`, `common_events.lua:2156-2181`, debuff at `:2178`). Stone Cards: counted under "Stones" in
  the preview (`UI_definitions.lua:508-516`), left out of the tab's tallies (`:3295`), but the tab groups every card,
  Stones included, by its base suit (`:3245-3247`), which is the Stone suit leak shop09 already disclosed. Debuffed
  cards are counted normally (no debuff test in either tally) (read).
- **Draw-pile order is never shown.** Deck cards are kept face down (`cardarea.lua:412-415`), and both views sort
  `G.playing_cards` by suit nominal, not pile order (`UI_definitions.lua:491`, `3237`) (read). The jackdaw snapshot's
  `areas.deck` is in pile order and must only be used as a multiset (inferred).
- **Beyond the pool**, also public (not part of the formula): the hand order of face-down cards among face-up cards
  (Surprise 2), and side channels I did not chase: joker reactions to discarded cards (e.g. Mail-In Rebate, Castle,
  Faceless Joker, Hit the Road, Trading Card) and held-in-hand effects at scoring (Baron, Shoot the Moon, Raised Fist,
  Steel and Gold cards).

### A4. Each boss's flip rule and what the pattern reveals

All four are in `Blind:stay_flipped` (read, `blind.lua:605-622` [dump 661-678]), only for cards entering `G.hand`,
only while the blind is not disabled.

| Boss | Rule | Identity information in the pattern |
|---|---|---|
| The Wheel | each card drawn: `pseudorandom(pseudoseed('wheel')) < G.GAME.probabilities.normal/7` (`:608`) | none (independent roll per card). Base 1 in 7; each Oops! All 6s doubles `probabilities.normal` (`card.lua:610`), so 2 in 7, 4 in 7 |
| The House | `hands_played == 0 and discards_used == 0` (`:611`) | none: the whole first hand is face down; draws after the first play or discard are face up (`discards_used` rises before the redraw, `state_events.lua:437`) |
| The Mark | `card:is_face(true)` (`:614`) | **rank class.** J, Q, K by `base.id`, debuff ignored (`from_boss`), Stone never face (random negative id) unless Pareidolia; with Pareidolia every card is face, so every draw is face down and the pattern says nothing (`card.lua:957-969`) |
| The Fish | `self.prepped` (`:617`): set by `press_play` (`blind.lua:494-496` [dump 529]), cleared at the end of each `drawn_to_hand` (`:602`); off for the first draw (`:94` then `:176-178`) | none: cards drawn after a **play** are face down, after a **discard** face up |

## B. jackdaw: does it match, and can the pool be computed statelessly

### B5. Face-down implementation

- **Storage:** `Card.facing` (`Front`/`Back`, read, `card.rs:630-650`). No `wheel_flipped`-like flag: the word does
  not occur in jackdaw-core outside boss names, and `Ability` has no such field (read, grep; `card.rs:576-621`).
- **Flip rules:** `Game::stay_flipped` ports `blind.lua:605-622` line for line (read, `blind.rs:439-469`): Wheel
  `rng.chance("wheel") < probabilities_normal/7`, House `hands_played == 0 && discards_used == 0`, Mark
  `is_face(true, pareidolia)` (`card.rs:979-984`), Fish `prepped`. `prepped` starts true (`blind.rs:48`), is cleared at
  Fish `set_blind` (`:123`), set by `press_play` (`:350`) and cleared after each draw (`:434-436`). Bulk draws use
  `uniform_stay_flipped` only when the answer is the same for every card (House, Fish; Wheel and Mark go card by card)
  (read, `blind.rs:471-494`, `flow.rs:296-318`).
- **Movement:** every move into the deck or discard sets `Back`; into any other area a `Back` card turns `Front`
  unless `stay_flipped` (read, `area.rs:252-254`, `844-851`, `866-871`, `958-963`). So a played face-down card turns
  face up (matches the real game); a discarded one is `Back` like every discard card, and nothing records that it
  was face down in hand.
- **Disable:** flips face-down hand cards up (read, `blind.rs:496-520`), matching `blind.lua:364-370`; there is no
  flag to clear.
- **Snapshot:** deck and discard cards are written `"facing": "front"` (read, `snapshot.rs:740-748`) and read back as
  `Back` (`snapshot.rs:1262-1270`). Measured: two face-down cards discarded under a forced House show as `AceH:f AceD:f`
  in the snapshot's discard, with no flip-related ability key.
- **Hand order:** `sort_hand` sorts by `get_nominal` ignoring facing (read, `flow.rs:357-383`); measured
  rank-descending across face-up and face-down cards on 966000 and 966002. The project masks the idle sort and swap
  actions (`table.rs:68-71`, RunWrapper `mask_idle`), so the hand stays in the default rank order (inferred).

**Mismatches with the real game:**
1. No `wheel_flipped`: the real remaining view (flagged discards) cannot be rebuilt from jackdaw state (read).
2. The two `flip` passes around a Tarot/Spectral card change are not modelled (read, `consumables.rs:12-15`). In the
   real game the target is shown face up during the change and loses its flag (inferred from `card.lua:1108`, `1148`,
   `4118-4119`); in jackdaw it stays hidden. jackdaw reveals less, never more.
3. Under the score API's roll-bound mode (analysis clones only), the Wheel roll is fixed and its stream not advanced
   (read, `rng.rs:741-750`; `debug.rs:262-269`). Live play is unaffected.
4. The owner's modded game uses `SMODS.pseudorandom_probability` for the Wheel (read, dump `blind.lua:668`); same odds
   for vanilla play (inferred).

### B6. What one snapshot exposes, and which pools are stateless

- The binding returns the engine's full snapshot JSON (read, `native/crates/balatro_native/src/py.rs:228-229`,
  `363-364`): `areas.hand` with each card's identity and `facing`, `areas.deck` in pile order, `areas.discard`,
  `areas.play`, all with full identities. It is a private view; public views are built on top (obs v2 gate F,
  `native/.../public.rs:25-37`, `84-87`).
- **The exact A3 pool is not computable from one snapshot.** The flagged discards are indistinguishable from face-up
  discards (B5). Extra state needed: the set of sort ids discarded while face down in this blind, cleared at round start
  and when the blind is disabled, and dropped for a card that turns face up. This is public: the player knows which of
  their own selected cards were face down (A3 bullet 1). It is per-card memory in the wrapper or an engine flag
  (inferred).
- **Stateless options from one snapshot** (inferred):
  - **P-exact after disable:** if the blind is disabled, Pool = draw pile multiset. Stateless.
  - **P-coarse:** Deck ⊎ face-down Hand ⊎ the whole Discard pile (= Owned − face-up Hand − Play). A superset of the
    real pool: it withholds the face-up discards the real player can see greyed. Honest (less information), computable
    from `areas.deck`, `areas.hand[].facing`, `areas.discard` as multisets of public keys.
  - **Not honest:** Deck ⊎ face-down Hand alone (or Owned − Hand − Discard). It removes the face-down discards from the
    pool, which reveals their identities by exclusion. This is the leak Sol r2 flagged.
- Mark constraint: the pool is the same multiset, but with no Pareidolia each face-down hand card must be drawn from
  the pool's J/Q/K (non-Stone) part and the face-up hand is known non-face (A4). This needs `pareidolia` and the
  boss key, both public (inferred).

## C. Boss selection and the deal screen

### C7. When and how the boss is chosen

- **When:** Ante 1's boss at run start (read, `run.rs:322-324`). Each later ante's boss at `cash_out` after a defeated
  Boss (`shop.rs:34-40` -> `reset_blinds`, `select.rs:147-157`). By then `end_round` has already raised the ante
  (`round.rs:72`), so the pick for ante k is made at the cash-out of ante k−1's boss, before that shop (read).
  Vanilla is the same (`common_events.lua:2326-2336`).
- **How:** `get_new_boss` (read, `select.rs:159-201`; vanilla `common_events.lua:2338-2383`): eligible = non-showdown
  bosses with `min <= ante` on non-showdown antes, showdown bosses when `ante % win_ante == 0`; minus `banned_keys`
  (challenges only, `run.rs:555-570`); keep the least used (`bosses_used`); pick with
  `pseudorandom_element(eligible sorted by key, pseudoseed('boss'))`; increment `bosses_used`.
- **Stream:** `'boss'`, a per-key stream; its only consumer is `select.rs:198` (the other hit, `:271`, is a test)
  (read, grep). Inputs: the seed, the ante value at each pick, the earlier picks. Nothing from play enters (inferred).
- **Events that can change the list:**
  - `reroll_boss` (read, `select.rs:112-129`): from the RerollBoss action with Director's Cut (once per ante) or Retcon,
    $10 (`select.rs:132-138`, `action.rs:476-479`), or free from a **Boss Tag** at `new_blind_choice` (`tags.rs:192-195`).
    Each reroll advances `'boss'` and `bosses_used`, so every later ante can change too (inferred).
  - Boss Tags come only from **SkipBlind** (`select.rs:80-89`). The Double Tag copies a tag only when another tag is
    added (`tags.rs:37-56`); Diet Cola and the Anaglyph Deck make Double Tags (`joker/batch_e.rs:115-120`,
    `tags.rs:327-333`). So without a skip, no Boss Tag (read). Boss Tag has no `min_ante` (read,
    `jackdaw-data/src/generated.rs:11258-11262`).
  - **Ante changes:** `EaseAnte` comes only from `end_round` (+1, `round.rs:72`) and **Hieroglyph/Petroglyph** (−1,
    `vouchers.rs:98-108`) (read, grep). A −1 makes later picks run at a lower ante value, which changes eligibility and
    adds a pick (inferred).
  - Chicot and Luchador disable a boss; they do not reroll (read, `blind.rs:496-540` has no boss pick).

### C8. Can the agents reach those events?

- **RerollBoss is structurally out.** Types 21 (RerollBoss) and 22 (BuyAndUse) are dropped from the action table on
  both routes (read, `native/crates/balatro_native/src/table.rs:33-34`, `144-146`; `scripts/compat_env.py:57`). So
  Director's Cut and Retcon, if redeemed, cannot reroll (inferred).
- **SkipBlind is reachable.** Type 3 is in the table and the vanilla mask (only `SKIPPED` types are dropped). The
  wrapper layers drop only idle types and, with a forced card, card selections (read,
  `scripts/balatro_wrappers.py:264-292`; `hand_features.py:229-230` and `rust_shop_view.py:387-388` pass the mask
  through). In LH2RR78AOa4 no rule acts at `blind_select`; the network picks with the env mask, and `restrict`
  returns the mask unchanged for arms with `money=False` (read, `scripts/rust_scripted_shop.py:125`, `1011-1017`,
  `1537-1552`). Measured on the panel stack (`evaluate.make_env` with the Round 27 identity flags: 640 actions,
  honest and discard menus, obs v2, shop actions): after reset on 966000-966002 the table is
  `[(SelectBlind, legal), (SkipBlind, legal)]` (`engine_probe.out` Part 5).
- **RedeemVoucher is reachable.** Type 12 is in the network's shop mask under the same `restrict`. The voucher rule
  whose EXCLUDED list holds Director's Cut, Hieroglyph, Petroglyph and Retcon (`scripts/voucher_rule.py:36-38`) runs
  only for arms with `aov` (`rust_scripted_shop.py:99`, `849`, `1530`); LH2RR78AOa4 has none (read, `:125`).
  Hieroglyph has no prerequisite (`requires: &[]`), Petroglyph requires Hieroglyph (read,
  `jackdaw-data/src/generated.rs:7590-7644`). Measured: in the first shop of 966000-966002 (one Small blind forced won,
  $50 set, one Reroll to re-enumerate the table) the offered voucher's RedeemVoucher entry is legal in the mask on all
  three; 966001 offered Director's Cut (`engine_probe.out` Part 5).
- RR78, AO and LH act only in the shop or at `selecting_hand` (read, `rust_scripted_shop.py:1522-1566`, `1588-1710`), so no
  scripted rule skips or redeems.
- **Measured:** 0 skipped blinds and 0 RedeemVoucher / SkipBlind / RerollBoss events in **2,425 distinct played
  games** of Round 27 (1,800 control games plus 625 played treatment games; the 1,175 control-fill copies excluded)
  (`engine_probe.out` Part 2). A skip or an ante change is detected as a break in the Small/Big/Boss cycle or the
  ante sequence of `blinds.csv.gz`, whose `slot` and `ante` come from game state (`game.blind_on_deck`,
  `round_resets.ante`; read, `scripts/blind_recorder.py:7`, `129-133`). `events.csv` logs shop-phase actions only, so it
  counts RedeemVoucher, not skips.
- **Verdict:** no proof under the current recipe. The exact gap is two network actions: SkipBlind (a Boss Tag
  rerolls) and RedeemVoucher of Hieroglyph or Petroglyph (ante −1). Everything else is closed by code. Direction of
  harm: an escape on a deal the screen excludes can only hide a difference (the excluded deal is zero-filled while its
  real game could meet a face-down boss); deals the screen includes are played in both arms. Before the first LH
  decision under gate F both arms are identical, so an escape there happens in both (inferred).

### C9. Computing a deal's boss list without playing

- No binding call returns later bosses (read: `jackdaw._core.Game` methods; `Game.new` exposes only Ante 1's boss in
  `round_resets.blind_choices`). Two no-play routes, both in `engine_probe.py`:
  - **Engine chain:** take `Game.new("b_red", 1, str(deal))`'s snapshot; for k = 2..8 set phase `round_eval`, ante k
    and all blind states `Defeated`, load it with `Game.from_snapshot`, step `["CashOut"]`, read the new Boss. This runs
    jackdaw's own `reset_blinds -> get_new_boss` on the real `'boss'` stream. No hand is played.
  - **Replica:** pseudohash, the stream advance (`%.13f`), LuaJIT TW223 seeding and `pseudorandom_element`, from the
    seed string alone (~60 lines of Python).
- **Validation on the spent deals 966000-966599 (measured):** replica `hashed_seed` and `'boss'` stream state match the
  snapshot 600/600; replica Ante 1 boss matches 600/600; replica Antes 1-8 equal the engine chain 600/600. Against the
  six Round 27 cells' `blinds.csv.gz`: 3,785 distinct recorded (deal, ante) Boss pairs, **0 disagree**, no pair with two
  recorded keys. Coverage by ante: 599 / 599 / 595 / 586 / 557 / 452 / 262 / 135 pairs at Antes 1-8.
- First deals (measured): 966000 `hook goad window needle head house eye final_acorn`; 966002
  `goad house eye wheel psychic mark head final_heart`; 966003 `club window wheel fish arm plant water final_leaf`.
- **Screen sizing (measured, spent deals only):** 343 of 600 deals have at least one face-down boss at Antes 4-7
  (1: 277, 2: 58, 3: 8; none: 257). The reserved fresh ranges were not touched.

## Implications for the honesty contract and the deal screen

Facts and options only.

**Honesty contract.**
- Exact real-game pool = A3. It needs one piece of public memory per blind: which hand cards were discarded while face
  down. Options: (a) a wrapper-side set of sort ids, updated at each Discard from the visible facing, cleared at round
  start and on disable; (b) P-coarse, stateless, honest but blind to the face-up discards; (c) after a disable, the draw
  pile alone (stateless, exact).
- Must not use: the draw pile plus face-down hand alone (excludes face-down discards by identity), pile order, or any
  snapshot field of a face-down card other than its slot and facing.
- Optional public refinements the contract can accept or decline: The Mark's rank-class constraint (needs Pareidolia
  status); the hand-order bounds (Surprise 2). Declining either is honest.
- jackdaw reveals less than the real game at Tarot flips (B5 mismatch 2), never more.

**Deal screen.**
- A no-play boss list is available and validated (C9). It is exact for any game in which the network never skips a
  blind and never redeems Hieroglyph or Petroglyph before the face-down fights.
- Options: (a) mask SkipBlind and the two glyph vouchers in both arms. With greedy play, masking an action the
  network would not choose leaves its choice unchanged (inferred from argmax under a mask), so games differ from
  today's baseline only where the network would have escaped, and the screen becomes a proof for the recipe as run.
  (b) Keep the recipe, screen, and play a hash-chosen sample of excluded deals as a check, logging any skip or glyph
  redemption (Round 27's zero-fill check pattern); the measured rate so far is 0 in 2,425 games. (c) Play every
  control game.
