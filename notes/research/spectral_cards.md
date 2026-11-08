# Spectral cards in jackdaw 42404f6: what they do, how often a Red Deck run meets one, and what our agents can do with them

Owner's request, 7 Nov 2026: explore the Spectral cards without the owner and report what they do. Exploration
only: no training, no change to any experiment, no reward ideas. Strategy ideas enter only as features, teachers or
baselines.

**Sources and trust.** Every claim below rests on one of three primary sources, in this order of trust:

1. **Vanilla Balatro 1.0.1o source** (`VERSION = '1.0.1o'`, `globals.lua:1`), unpacked at `/tmp/balatro_src/` (re-extracted on 8 Nov to `/tmp/balatro_src_1.0.1o/` from
   `steamapps/common/Balatro/Balatro.exe`, same version)
   (no Steamodded patches: `grep -c SMODS card.lua` = 0). `/tmp` is temporary, so the deciding Lua lines are quoted
   below. The lovely dump under the Steam prefix (`.../Mods/lovely/game-dump/card.lua`) is patched by Steamodded and
   has different line numbers; it is not used here. Line numbers are for `/tmp/balatro_src/card.lua` unless named.
2. **jackdaw 42404f6 source**, installed at `.balatro/lib/python3.13/site-packages/jackdaw/` (written `jackdaw/`
   below).
3. **Probes run for this note** (scripts in `notes/research/spectral_probe/`, outputs in `logs/spectral/`), each
   driving jackdaw's own `step()` on non-panel seeds.

No published write-up was used; the Balatro wiki was not consulted, so where this note says "the real game" it
means the 1.0.1o Lua above.

## 1. The 18 Spectral cards

All 18 exist in jackdaw (`jackdaw/engine/consumables.py:845-1200`, one handler each; prototypes in
`jackdaw.engine.data.prototypes.SPECTRALS`). Every Spectral costs $4 (`game.lua:571-588`; same in jackdaw).
"Targets" is what the player chooses; "Hand" means it needs a dealt hand, so it can be used only during a blind or
inside an Arcana/Spectral pack (which deals a hand).

| Card | Effect (1.0.1o) | Targets | jackdaw | Probe (`logs/spectral/probe_mismatches.txt`) |
|---|---|---|---|---|
| Familiar | Destroy 1 random hand card; add 3 random face cards (J/Q/K) with a random enhancement (not Stone) | Hand, no choice | `consumables.py:983` | 52 → 54 cards; new K♠ Mult, Q♦ Steel, J♥ Wild |
| Grim | Destroy 1 random hand card; add 2 Aces with a random enhancement | Hand, no choice | `:1001` | matches |
| Incantation | Destroy 1 random hand card; add 4 number cards (2-10) with a random enhancement | Hand, no choice | `:1016` | matches |
| Talisman | Gold Seal on 1 card ($3 when the card scores) | 1 hand card | `:878` | seal Gold |
| Deja Vu | Red Seal on 1 card (the card retriggers) | 1 hand card | `:879` | seal Red |
| Trance | Blue Seal on 1 card (held at round end: creates the Planet of the last hand played) | 1 hand card | `:880` | seal Blue |
| Medium | Purple Seal on 1 card (discarded: creates a Tarot) | 1 hand card | `:881` | seal Purple |
| Aura | Foil, Holographic or Polychrome on 1 card without an edition | 1 hand card | `:1108` | Foil |
| Cryptid | 2 exact copies of 1 card, added to the hand | 1 hand card | `:891` | hand 8 → 10 |
| Sigil | Every hand card becomes one random suit | Hand, no choice | `:1065` | all Diamonds |
| Ouija | Every hand card becomes one random rank; hand size −1 | Hand, no choice | `:1086` | all 9s, hand size 8 → 7 |
| Immolate | Destroy 5 random hand cards; +$20 | Hand, no choice | `:1041` | $4 → $24, hand 8 → 3 |
| Wraith | Create a Rare joker; money set to $0 | Needs a free joker slot | `:1164` | Campfire (Rare), $25 → $0 |
| The Soul | Create a Legendary joker | Needs a free joker slot | `:1192` | Canio, Perkeo, Chicot, Triboulet, Perkeo on 5 seeds |
| Black Hole | Every poker hand +1 level | none | `:845` | all 12 hands level 1 → 2 |
| Ectoplasm | Negative on a random joker without an edition (+1 joker slot); hand size −1, **−2 on the second use, −3 on the third** | Needs an editionless joker | `:1121` | **−1 every time** (mismatch M1) |
| Hex | Polychrome (X1.5 mult) on a random editionless joker; destroy every other non-Eternal joker | Needs an editionless joker | `:1140` | matches (see M4) |
| Ankh | Copy a random joker (the copy loses Negative); destroy every other non-Eternal joker; refused when joker slots are full | Needs a joker | `:1176` | **mismatches M2, M3** |

The five Legendary jokers The Soul can make are all implemented (`jackdaw/engine/jokers.py`: `j_caino:1776`,
`j_triboulet:886`, `j_yorick:1907`, `j_chicot:2266`, `j_perkeo:2644`).

### Mismatches with the real game (upstream bug-report candidates)

Each was confirmed by running jackdaw (probe output in brackets) against the quoted 1.0.1o lines.

- **M1. Ectoplasm's hand-size cost does not grow.** 1.0.1o, `card.lua:1495-1497`:
  `G.GAME.ecto_minus = G.GAME.ecto_minus or 1; G.hand:change_size(-G.GAME.ecto_minus); G.GAME.ecto_minus = G.GAME.ecto_minus + 1`.
  jackdaw sets `ecto_minus = 1` at run start (`run_init.py:94`) but never reads it; the handler returns
  `hand_size_mod=-1` (`consumables.py:1136`) and `game.py:2728-2729` applies it. Three uses: 8 → 7 → 6 → 5 in
  jackdaw, 8 → 7 → 5 → 2 in the real game. [probe 1] Effect: extra joker slots are much cheaper in jackdaw.
  **Upstream (8 Nov 2026):** already fixed in the Rust jackdaw (0.2.0 onward), run on 0.2.2: 8 → 7 → 5 → 2. No PR filed; `notes/upstream/jackdaw_spectral_fixes.md`.
- **M2. Ankh at full joker slots destroys every joker but one and makes no copy.** 1.0.1o refuses the use:
  `Card:check_use` (`card.lua:1581-1588`) (called from `G.FUNCS.use_card`, `button_callbacks.lua:2163`, which aborts the use) raises `alert_no_space` when `#G.jokers.cards >= G.jokers.config.card_limit`.
  jackdaw's gate (`consumables.py:460-461`: `len(jokers) > 0 and joker_limit > 1`) has no slot check, so the mask
  offers it; the result applies `create` (step g, `game.py:2640`) before `destroy_jokers` (step m), and the create
  is skipped at full slots (`game.py:2770-2772`). With 5/5 jokers: 5 jokers → 1, no copy. [probe 2] An agent that uses
  Ankh at full slots loses four jokers for nothing, a trap the real game does not have. (In the real game Ankh is still a gamble: the surviving joker is random
  over all jokers, `card.lua:1434`.)
  **Settled (8 Nov 2026): the slot check is right.** The owner first disputed it, then confirmed it against the Balatro
  wiki (https://balatrowiki.org/w/Ankh; the page could not be fetched from here, so this rests on the owner's reading).
  The original dispute, kept for the record: The owner's experience is that a full row of jokers
  does not block Ankh: it keeps one joker plus a copy and leaves Eternal jokers alone, and Ankh is blocked only when
  every joker is Eternal and no slot is free. The developer's comment inside Ankh's use code describes that design
  (`card.lua:1427-1429`: "if there are max Jokers and all are eternal ... this isn't possible already; if there are
  max Jokers and exactly 1 is not eternal, that joker cannot be the one selected"). But in 1.0.1o that branch is not
  reached at full slots: `check_use` runs first and aborts on `#G.jokers.cards >= G.jokers.config.card_limit` with
  no Eternal test, and the Steamodded-patched game on this box has the same check (`lovely/game-dump/card.lua:1901-1908`,
  called at `button_callbacks.lua:2178`). Reading the code alone, the slot check wins; the comment looks like an earlier
  design. jackdaw matches neither reading (it destroys and makes no copy). M2 is cleared for an upstream report.
  **Upstream (8 Nov 2026):** already fixed in the Rust jackdaw: refused by the mask and the executor at 5/5 (run on 0.2.2). No PR filed; `notes/upstream/jackdaw_spectral_fixes.md`.
- **M3. Ankh's copy of a Negative joker stays Negative.** 1.0.1o strips the edition
  (`card.lua:1445-1449`: `copy_card(chosen_joker, nil, nil, nil, chosen_joker.edition and chosen_joker.edition.negative)`
  and `set_edition(nil)`). jackdaw deep-copies (`card_factory.py:636-638`). Result: two Negative jokers and the slot
  cap 6 → 7. [probe 3] A small free joker slot; a loophole candidate if an agent ever learns it.
  **Upstream (8 Nov 2026):** already fixed in the Rust jackdaw: the copy has no edition, cap stays 6 (run on 0.2.2). No PR filed; `notes/upstream/jackdaw_spectral_fixes.md`.
- **M4. Hex and Ectoplasm (and the Tarot The Wheel of Fortune) skip debuffed jokers.** jackdaw requires
  `not j.edition and not j.debuff` (`consumables.py:457, 1130, 1148`); 1.0.1o builds its candidate lists with only
  `v.ability.set == 'Joker' and (not v.edition)` (`card.lua:4210-4223`, the same test for Wheel of Fortune's list),
  checks them for use at `card.lua:1534, 1548`, and picks from them at `card.lua:1468-1469`. No debuff test appears
  on that path, so in the real game a debuffed joker can be chosen. With a single debuffed joker jackdaw refuses both
  cards [probe 5]. Asked by the owner (8 Nov) whether the real game really allows it: the code says yes, but it has
  not been seen in the real game. Rare in practice: on White Stake the only thing that debuffs a joker is the
  Ante 8 showdown boss Crimson Heart (`game.lua:294`; Perishable stickers start at higher stakes), and Verdant Leaf
  debuffs playing cards, not jokers (`blind.lua:650`).
  **Settled (8 Nov 2026):** the Ectoplasm wiki page (https://balatrowiki.org/w/Ectoplasm, quoted by the owner)
  confirms the real game targets debuffed jokers, and reports a bug in the real game: Ectoplasm on a debuffed joker
  (e.g. an expired Perishable) gives no slot, and selling it later loses a slot permanently. Cause in 1.0.1o:
  `set_edition` grants the Negative slot only if `added_to_deck` (`card.lua:405-416`), which a debuffed joker lacks
  (`card.lua:526-536`), while the removal paths still subtract later (`card.lua:686-697, 689, 4732-4737`). Whether
  jackdaw should copy that bug: **owner's decision (8 Nov): copy it exactly, do not fix it.** Real-game evidence the
  owner found: r/balatro post by u/timlil, "PSA: Ectoplasm does not give you an extra joker slot if it hits a
  debuffed joker" (screenshot: joker row 6/6 with a Debuffed, Negative, Perishable Sixth Sense).
  **Upstream (8 Nov 2026):** the Rust jackdaw already targets debuffed jokers (Hex, Ectoplasm, Wheel of Fortune) and mirrors the vanilla slot bug exactly (option a; run on 0.2.2: lift then sell, net −1). The owner chose to keep the bug (option a); tests pinning it were filed as https://github.com/TylerFlar/jackdaw-balatro/pull/45; `notes/upstream/jackdaw_spectral_fixes.md`.
- **M6 (RNG order only, not checked by a probe). Immolate picks its five cards from a differently ordered list.**
  1.0.1o sorts the hand by `playing_card` id before `pseudoshuffle(temp_hand, pseudoseed('immolate'))`
  (`card.lua:1342-1344`); jackdaw shuffles the hand as held, rank-sorted (`consumables.py:1053-1054`). Counts and
  money match (probe 8); which five cards burn on a given seed may differ from the real game.
  **Dropped (8 Nov 2026): not a bug.** `pseudoshuffle` re-sorts by `sort_id` first (`misc_functions.lua:209-211`), and jackdaw 42404f6's `shuffle` does the same (`rng.py:467-471`); 30 of 30 probe seeds burn the same cards in any hand order. `notes/upstream/jackdaw_spectral_fixes.md`.
- **M5. Cards made by Familiar, Grim, Incantation and Cryptid do not count as "added to the deck".** 1.0.1o calls
  `playing_card_joker_effects` after creating them (`card.lua:1217` for Cryptid, `:1338` for the other three; `misc_functions.lua:1580-1584` sends
  `playing_card_added`), which grows Hologram by X0.25 per card. jackdaw fires `playing_card_added` only for a
  playing card bought in the shop or taken from a Standard pack (`game.py:1279, 1731`). With Hologram held: Familiar
  adds 3 cards and Cryptid 2, Hologram stays X1. [probe 6, 7] This matters for the owner's Hologram plan
  (`notes/design_ideas.md`).
  **Upstream (8 Nov 2026):** already fixed in the Rust jackdaw: Familiar and Cryptid grow Hologram to X1.75 then X2.25 (run on 0.2.2). No PR filed; `notes/upstream/jackdaw_spectral_fixes.md`.

jackdaw's own scenario file says Familiar, Grim and Incantation are expected to differ from a Steamodded live game
in RNG order (`jackdaw/cli/scenarios/spectrals.py:49-58`); that is a different issue from M5.

Matches worth recording: Immolate, Sigil, Ouija, Aura, the four seal cards, Black Hole, Wraith (Rare via rarity 3;
1.0.1o uses `create_card(..., 0.99, ...)`, the Rare band) and The Soul behave as in 1.0.1o. The Soul and Black Hole
are `hidden` (`game.lua:587-588`) and never drawn from the normal Spectral pool (`pools.py:452-457`).

## 2. Where Spectral cards come from

On Red Deck, White Stake:

- **Not in shop card slots.** Red Deck's `spectral_rate` is 0 (`jackdaw/engine/shop.py:66`, default 0.0; only Ghost Deck raises
  it, `back.py:122-124`). A loose Spectral never appears for sale.
- **Spectral packs in the two booster slots.** 1.0.1o `game.lua:681-684`, identical in jackdaw's `BOOSTERS`:

  | Pack | Cost | Cards shown | Pick | Weight |
  |---|---|---|---|---|
  | Spectral Pack (two art variants) | $4 | 2 | 1 | 0.3 each |
  | Jumbo Spectral Pack | $6 | 4 | 1 | 0.3 |
  | Mega Spectral Pack | $8 | 4 | 2 | 0.07 |

  The Spectral weights sum to 0.97 of a total of 22.42, so each booster slot is a Spectral pack with probability
  0.043. The first shop of a run always has a Buffoon pack in slot 1 (`common_events.lua:1945-1947`).
- **The Soul and Black Hole as rare replacements.** Every card generated for an Arcana or Spectral pack has a 0.3%
  chance to be The Soul, and every card for a Celestial or Spectral pack a 0.3% chance to be Black Hole
  (`jackdaw/engine/pools.py:181, 219-227`, a port of `common_events.lua:2088-2100`). Each is excluded only while a
  copy exists, on display in an open pack or held (`card.lua:349-354` sets `used_jokers`, `card.lua:4741-4748`
  clears it on removal; jackdaw `_release_used_key`, `game.py:1200`); after it is used it can appear again. The
  docstring at `pools.py:199` calls this a "once-per-run gate", which is loose. The Soul therefore also turns up in Arcana packs, which C3 opens.
- **Omen Globe voucher** (requires Crystal Ball): each Arcana pack card has a 20% chance to be a Spectral instead
  (`jackdaw/engine/packs.py:150-160`). Shop C never redeems vouchers (`notes/decisions/shop01_facts.md:66-68`).
- **Ethereal Tag**: a free Spectral Pack, offered from Ante 2 (`game.lua:240`, `min_ante = 2`;
  `jackdaw/engine/tags.py:266-267`). A tag is won only by skipping a blind.
- **Seance** (Uncommon joker, $6): a Straight Flush creates a random Spectral if a consumable slot is free
  (`card.lua:3787`; `jokers.py:2149`). **Sixth Sense** (Uncommon, $6): a first hand of exactly one 6 destroys the 6
  and creates a Spectral (`card.lua:2604-2614`; `jokers.py:2167`).

### How often a run meets one (measured)

Measured on 300 fresh seeds (6000-6299; no panel or pilot seeds), Red Deck, White Stake, with shop01b_s1's hand play
and shop C in the shop (`notes/research/spectral_probe/measure_sources.py`, one core, 1,141 s; summary
`logs/spectral/analyse_sources.txt`, rows in `logs/spectral/{visits,games,pack_contents}.csv`). The runs reached
Ante 4.11 on average (1 win), so the later antes have few runs in them. At the first look at every shop visit the
probe logged the booster slots and, for every Spectral, Arcana and Celestial pack on offer, generated the pack's
cards on a deep copy of the game state (the real game is untouched). Rerolls do not change booster slots, so the
first look is the whole offer. Caveat on the contents: a pack's cards come from RNG streams keyed by pack kind and
ante, and shop C opens no Arcana, Celestial or Spectral pack, so those streams never advance within an ante. Every
later pack of the same kind in the same ante therefore replays the first one's draw (1,512 of 1,619 such later packs
share their first two cards). The contents measure what **one pack of each kind per ante** would hold, not what
opening every pack would give.

- **Spectral packs per booster slot: 249 of 6,472 = 0.038.** The weights predict 0.043, or 0.041 once the forced
  Buffoon pack in each run's first shop is taken out (about 267 expected, 249 seen, about one standard deviation
  low). Per shop visit: 0.077 (245 of 3,236 visits had one; 95% CI 0.067-0.085).
- **Per game: 0.83 Spectral packs offered on average; 154 of 300 games (51%) were offered at least one.**
  Distribution: 0 packs 146 games, 1: 89, 2: 42, 3: 18, 4: 3, 5: 2. Sizes: normal 166, jumbo 67, mega 16.
  239 of 249 were affordable when offered.
- **Per ante**, the share of runs offered at least one Spectral pack during that ante: Ante 1 0.14 (43/297),
  Ante 2 0.23 (61/270), Ante 3 0.19 (44/236), Ante 4 0.21 (44/213), Ante 5 0.17 (25/148), Ante 6 0.10 (5/52),
  Ante 7 3/11, Ante 8 1/1. About one ante in five, flat across the antes with enough runs. The weights predict about 0.22 for an ante
  with three shops (six slots at 0.041); Ante 1's 0.14 is below that, only partly explained by its first shop's slot
  fixed to Buffoon (which predicts about 0.19).
- **What the packs held**: 664 cards, the 16 ordinary Spectrals 36-49 times each (uniform, as the pool is),
  Black Hole 4 times and The Soul once.
- **The Soul and Black Hole across all pack kinds.** Opening the first pack of each kind in each ante would have
  shown The Soul in **8 of 300 games (2.7%)** (seven via Arcana, one via Spectral; five of the games in Ante 1) and
  Black Hole in **17 of 300 games (5.7%)** (mostly Celestial). The raw counts in `logs/spectral/analyse_sources.txt`
  (8 Arcana and 23 Celestial packs) include repeat sightings of the same draw. Opening *every* pack draws fresh
  cards each time; at 22.4 Arcana and 22.5 Celestial cards offered per game and 0.3% per card, that gives about
  **6.5% of games for The Soul (via Arcana) and 6.5% for Black Hole (via Celestial)** (arithmetic, not
  measured); Spectral packs alone add about 0.7% each. Shop C reaches none of this: it opens no Spectral or
  Celestial pack, and C3 opens 0.79 Arcana packs per game (`README.md`, C3 row).
- **Other sources never fired**: no run held Seance or Sixth Sense at any shop visit, no Spectral entered a
  consumable slot, and no tag was awarded at all: shop01b_s1 skipped no blind in these 300 games, so the Ethereal Tag
  never arose. (Other networks were not checked.)

What this does and does not show: the frequencies are a property of the game's pack weights and of how far the
runs get; a stronger agent reaching Ante 8 more often meets more packs, at about 0.077 per shop visit. They are not
a measure of what any agent gains from opening the packs.

## 3. How the environment exposes Spectral cards

- **Actions.** Picking from an open pack is `PickPackCard` (type 14) and using a held one is `UseConsumable`
  (type 11). For a card that targets one hand card (the four seals, Cryptid) jackdaw's flat action table lists
  one action per legal hand card (`jackdaw/env/gymnasium_wrapper.py:361-378`, using `get_consumable_target_info`), so
  the agent chooses the target. **Aura is the exception** (corrected 8 Nov, found by the Rust-upgrade thread):
  its config has no `max_highlighted`, so `get_consumable_target_info` returns no targets
  (`jackdaw/env/action_space.py:519-522`) and Aura is one action applied to the default card, the first editionless
  one (`default_use_targets`, `consumables.py:313-354`). The Rust 0.2.3 env behaves the same, per that thread.
  This is an env gap, not game behaviour: in 1.0.1o the player picks Aura's card (`can_use_consumeable` requires
  exactly one highlighted editionless card), and the 42404f6 engine applies a chosen target correctly
  (`UseConsumable(card_index=0, target_indices=(5,))` put Foil on hand card 5). Owner, 8 Nov: the agent should
  choose. Passed to the Rust-upgrade thread for the port and for an upstream PR.
  Cards without a choice (Familiar, Immolate, Sigil, The Soul, ...) are one action.
  `SellConsumable` (type 10) sells a held one.
- **Masks.** Both the mask and the executor go through `consumable_block_reason` → `can_use_consumable`
  (`consumables.py:232-285, 397-478`), so an offered action never raises. Hand cards need a dealt hand: outside a
  blind or a pack, Familiar, Immolate, Cryptid and the seal cards are masked ("needs more than one card in hand",
  "no legal target in hand"; probe 14). Bugs M2 and M4 live in this gate.
- **Observation, jackdaw default.** A held Spectral is a 7-number row (`encode_consumable`,
  `jackdaw/env/observation.py:489-527`): its identity as one scaled float (`center_key_id / NUM_CENTER_KEYS`), its
  set, sell value, a usable-now flag, and target counts. Cards **inside an open pack** go through the playing-card
  encoder (`observation.py:1196-1197`); a Spectral has no rank or suit, so it reads as a face-down card: only the
  face-down flag and its position (`observation.py:1029-1032`). This is the same blind spot
  `notes/decisions/shop01_facts.md:85-88` found for jokers in Buffoon packs.
- **Observation, `shop_actions` (shop01, shop01b).** `scripts/shop_view.py` adds one row per shop-phase action; a
  `PickPackCard` on a Spectral carries `encode_consumable`, its integer key for an embedding, and the number of card
  targets (`shop_view.py:1-30`). Only the recipes with `shop_actions=True` read it (`scripts/scripted_shop.py:918-919`
  at commit time: shop01 and shop01b). Every earlier network picks Spectrals blind.

### What our agents do with them (recorded panel games)

Counted from the shop-phase events every panel job already logged (`runs/*/ckpt/*.jsonl`, read only;
`notes/research/spectral_probe/count_recorded.py`, output `logs/spectral/count_recorded.txt`). Arm A is the
network's own shop; C is shop C.

- **Shop C never opens a Spectral pack** (0 in every C, C2, C3 job) and never sees a Spectral from Seance or Sixth
  Sense inside the shop phases. Its code skips every pack that is not Buffoon, or Arcana under C3
  (`scripted_shop.py:685-690`). A Spectral that reached a held slot would be left to the network outside the shop.
- **shop01 and shop01b in their own shop open only Buffoon packs** (355-369 per 300 games, no other kind): the shop
  head was cloned from C and copied that habit.
- **Older own-shop networks open Spectral packs at random-looking rates**: for example run10_s1 17 Spectral packs
  in 300 games, run09m_s4 22, run07_s1 42 in 600 rows. (Blank rows in `count_recorded.txt`, such as ft01, gapw01, run08 and slot01 arm A, mean that network opened no pack of
  any kind in its own shop.) Their picks are mostly the seal cards (Deja Vu, Talisman,
  Trance, Medium), then Cryptid; Black Hole was taken 10 times in total across all jobs and The Soul
  never appears. These networks could not see what was in the pack (above), so the pick is not informed.

## 4. Which Spectrals could help win Red Deck, and what it would take

Hypotheses only; nothing here was built. "Cost" is engineering plus evaluation compute.

The background: C3, which added Arcana packs valued by a before/after deck test to shop C, measured **no
difference** from C (+0.18 ± 0.27 blinds, `README.md`, entry 38), with 0.79 Arcana packs per game. Spectral packs
are offered less than one per game (0.83), so any Spectral teacher starts from a smaller base. Ordered by what I
would do first.

1. **Report M1-M5 upstream and guard the two that can become loopholes (M1, M3) before any agent learns to use
   Spectrals.** Hypothesis: an agent that finds Ectoplasm costs only one hand-size point per use (M1), or that Ankh
   keeps Negative (M3), would gain joker slots the real game prices much higher; under goal 2 that is a loophole,
   not a result. M2 is the opposite: a trap that destroys four jokers for nothing, which would teach an agent to
   avoid Ankh for the wrong reason. Cost: low. A repro script per bug in the style of `notes/upstream/` (the probe
   already has the five cases) and an issue on jackdaw; no compute. Goal 3 piece.
2. **A pack rule for the rare jackpots: inside any open pack, take The Soul or Black Hole if shown.** Hypothesis:
   a Legendary joker (Triboulet X2 per King or Queen scored, Chicot disabling every boss) or +1 level on every hand
   is worth more than any other card in the pack, so a teacher should always take it. It cannot be bought into: no
   peeking means the rule fires only in packs C already opens (Buffoon, and Arcana under C3). Reach if every pack
   were opened: about 6.5% of games each for The Soul and Black Hole (section 2); with C3's 0.79 Arcana packs per
   game, far less.
   Cost: a few lines in `scripted_shop._decide_pack` and a C3-style panel to confirm nothing breaks; the expected
   effect on the win rate is too small to measure on 300 seeds, so it is worth doing only alongside another change.
3. **A Spectral-pack teacher arm (C3 extended): open Spectral packs and value the deck-building cards with the
   same before/after deck test.** Hypothesis: Deja Vu (Red Seal: the card scores twice), Cryptid (two copies of
   the best card), Familiar/Grim/Incantation (enhanced cards, which also unlock the deck-gated Steel Joker, Glass
   Joker and Lucky Cat that C never sees, `notes/design_ideas.md`), Talisman (Gold Seal, $3 per score) and Immolate
   ($20 and five fewer cards) help a deck plan more than a $4-6 joker at the same moment. A first version
   would skip Hex, Ankh, Wraith and Ectoplasm (a policy choice, not a card fact: they destroy jokers, zero the money
   or cost hand size; Ectoplasm's joker slot may be worth its price once M1 is fixed). What it needs:
   `deck_value.apply_tarot` extended to these effects (Familiar and friends are random, so valued by their
   expectation, not by the game's roll); `deck_value` must also count held-in-hand and repeat effects (Red Seal,
   Steel), which the owner's 1 Nov note already flags as unchecked. Cost: medium (a day of code and tests, then a
   pre-registered C3-style panel, about 19 core-minutes per 300-seed panel per training seed: the probe ran shop01b_s1 + C at 3.8 s per game on
   one core; the recorded panel's 7.5 s per game, `runs/shop01b_s1_panel/ckpt/`, was measured with six workers). Expected effect:
   small and probably below detection, given C3's result and the lower pack frequency.

What a network would need to use Spectrals itself (not proposed now): the `shop_actions` observation already
names a Spectral inside a pack and its card-target count; outside the shop a held Spectral is one scaled float,
which `notes/decisions/shop01_facts.md` already lists as a limit for jokers. Targeted picks already exist as
actions (one per hand card).

## 5. Searched and not found

- No existing note in this repository covers Spectral cards (`02_research_survey.md`, `03_github_projects.md`,
  `04_game_interface_and_platforms.md`, `notes/design_ideas.md`; only passing mentions).
- No jackdaw test or scenario covers Ectoplasm's second use, Ankh at full slots, Ankh on a Negative joker, or
  Hologram with Familiar/Cryptid (`jackdaw/cli/scenarios/spectrals.py` uses each card once on a default board).
- Probe 14 tests only an empty hand; targeting Spectrals inside an open pack (which deals a hand,
  `game.py:1601-1612`) were not probed.
- Own-shop event logs of how a network *uses* a held Spectral during a blind do not exist: `play_seed` logs only
  shop-phase actions (`scripted_shop.py:759-760`).

## 6. Review

A fresh Claude Fable sub-agent reviewed the draft read-only (`notes/research/spectral_cards_review.md`, 7 Nov 2026).
Each finding was checked against the source before it was applied:

1. The Soul / Black Hole "every pack opened" figures were really "one pack per kind per ante" (unopened packs replay
   one RNG draw; confirmed, 1,512 of 1,619 later same-kind packs share their first two cards). Section 2 now gives
   both the measured per-ante figure and the arithmetic for opening every pack (about 6.5% each).
2. The Soul and Black Hole are excluded only while a copy exists, not for the rest of the run (confirmed,
   `card.lua:349-354, 4741-4748`). Fixed.
3. "Six games in Ante 1" was five. Fixed.
4. Rare-card pack counts include repeat sightings. Noted in section 2.
5. Five drifted line citations. Fixed (`scripts/scripted_shop.py` changed under this note while it was written).
6. The 7.5 s per game cost was a six-worker figure; the single-core figure (3.8 s) is now used.
7. M2: the real game's Ankh is still a gamble. Added.
8. "Skip Ectoplasm" was a policy choice worded as a card fact. Reworded.
9. Immolate's RNG order (added as M6) and targeting inside an open pack (added to section 5) were not probed.

The reviewer found no missed gameplay mismatch and confirmed all 18 card effects, M1-M5, the pack arithmetic and the
other measured numbers.
