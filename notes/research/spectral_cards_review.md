# Review of `notes/research/spectral_cards.md` (draft of 7 Nov 2026)

Independent, adversarial review by a fresh Claude Fable sub-agent, 7 Nov 2026. Read-only: every claim was checked
against the 1.0.1o Lua at `/tmp/balatro_src/`, jackdaw 42404f6 at `.balatro/lib/python3.13/site-packages/jackdaw/`,
the probe scripts and their outputs under `logs/spectral/`, and the project scripts. Small read-only Python was run
on the probe CSVs and on the recorded shop01b_s1 + C panel jsonl; no game was played, nothing was edited except
this file. Line numbers for `card.lua` are for `/tmp/balatro_src/card.lua`; `scripts/scripted_shop.py` is modified in
the working tree, so its line numbers may differ from the committed file.

Findings, most serious first.

## 1. WRONG. The Soul / Black Hole "if every pack on offer were opened" numbers do not measure that

**Claim** (section 2, "The Soul and Black Hole across all pack kinds", and section 4 idea 2): "if every pack on
offer were opened: The Soul in 8 Arcana packs and 1 Spectral pack, 8 of 300 games (2.7%) ... Black Hole in 23
Celestial and 4 Spectral packs, 17 of 300 games (5.7%)"; "Measured reach if every pack were opened: The Soul 2.7% of
games, Black Hole 5.7%".

**Evidence.** `measure_sources.py:45-52` generates each pack's contents on `copy.deepcopy(raw)` at the first look of
every visit. The real game (shop C) never opens an Arcana, Celestial or Spectral pack, so the RNG streams those
packs draw from (`soul_Tarot<ante>`, `Tarotar1<ante>`, `soul_Planet<ante>`, ...; `pools.py:216-227`,
`common_events.lua:2088-2100`) never advance within an ante. Every counterfactual pack of one kind in one (seed,
ante) therefore replays the same rolls. Checked on `logs/spectral/pack_contents.csv`:

- all 437 same-visit, same-kind, different-size pack pairs have identical leading cards (437 of 437);
- 1,779 Arcana packs collapse to 1,032 distinct 2-card prefixes across 1,005 (seed, ante) groups; 1,786 Celestial
  packs to 1,025 across 964 groups;
- the two ante-1 Soul sightings on seed 6076 (`p_arcana_jumbo_2` and `p_arcana_normal_2`) both read
  `c_star c_strength c_soul ...`: one roll, seen twice.

Opening a pack advances these streams in both games (vanilla `create_card` per card, `card.lua:1730-1757`;
jackdaw `generate_pack_cards` on the live `g["rng"]`). So what the probe measured is close to "one pack per kind per
ante is opened", not "every pack". With independent draws, as opening every offered pack would give, the chance that
a game sees at least one Soul among its offered Arcana cards is about 1 - 0.997^n summed over games = **0.064**
(mean 22.4 Arcana cards offered per game), and Black Hole among Celestial cards about **0.065**; both are analytic
estimates from the offer counts, not measurements. The 0.3%-per-card deficit (8 Souls in 6,725 Arcana cards, 20
expected if independent) is the same artefact.

The offer-frequency numbers are unaffected: booster slots are re-rolled at every shop visit (`pack_generic` stream,
`common_events.lua:1953`), so 0.83 packs per game, 51%, 0.077 per visit and the per-ante shares stand.

**Fix.** Rename the measurement: "contents of one pack of each kind per (seed, ante), generated without advancing
the game's RNG". Replace "if every pack were opened" with the analytic estimate (about 6% of games each for The
Soul via Arcana and Black Hole via Celestial, 0.3% per card offered), labelled as an estimate. Correct section 4
idea 2 ("Measured reach if every pack were opened: The Soul 2.7%, Black Hole 5.7%") accordingly. Mention in
"What this does and does not show" that counterfactual contents of unopened packs are correlated within an ante.

## 2. WRONG. The Soul and Black Hole are not "excluded for the rest of the run" once used, in either game

**Claim** (section 2): "once used, each is excluded for the rest of the run".

**Evidence.** Vanilla's gate is `not G.GAME.used_jokers['c_soul']` (`common_events.lua:2090, 2096`). `used_jokers[k]`
is set in `Card:set_ability` for every card created, including a pack card on display (`card.lua:349-354`), and is
cleared in `Card:remove` unless another card of the same centre is still in play (`card.lua:4741-4748`). A pack
Spectral is used on pick (`G.FUNCS.use_card`), then removed, so the exclusion lasts only while a Soul or Black Hole
exists: on display in an open pack or held in a consumable slot. jackdaw mirrors this exactly: `_release_used_key`
(`game.py:1200-1217`, docstring cites card.lua:4739-4749) is called after a tray use (`game.py:1498`) and after a
pack pick (`game.py:1717`); `packs.py:131-139` adds and removes the keys around pack generation. Several Souls per
run are possible in both games. The note's wording comes from the `check_soul_chance` docstring ("each with its own
once-per-run gate", `pools.py:199`), which is itself loose.

**Fix.** "Each is excluded only while a copy exists (on display in an open pack or held); after use it can appear
again." Section 4 idea 2 is unaffected, but a teacher rule may meet The Soul more than once.

## 3. IMPRECISE. "six of them in Ante 1" is five games

**Claim** (section 2): The Soul in "8 of 300 games (2.7%), six of them in Ante 1".

**Evidence.** `analyse_sources.txt` sightings: ante-1 Soul games are 6064, 6067, 6076, 6138, 6233 = **5 games**;
the sixth ante-1 line is seed 6076's second pack holding the same roll (finding 1). The other three games are
6044 (ante 6), 6126 (ante 5), 6192 (ante 5).

**Fix.** "five of them in Ante 1".

## 4. OK-but-worth-noting. Pack counts for the rare cards include repeat sightings of one pack

**Claim** (section 2): "The Soul in 8 Arcana packs and 1 Spectral pack ... Black Hole in 23 Celestial and 4
Spectral packs".

**Evidence.** The same unopened pack re-offered at the next visit of the ante is listed again with the same cards
(`analyse_sources.txt` lines for 6119, 6194, 6217, 6241, 6285, 6288; the summary itself says "1,648 distinct" of
1,779 Arcana packs). The pack counts are sightings; the game counts (8 and 17) are right.

**Fix.** Say "sightings" or report distinct packs.

## 5. IMPRECISE. Line citations that have drifted or are off

- `scripts/scripted_shop.py:915-916` for `shop_actions=True` (section 3): in the working tree the shop01 and
  shop01b rows are at **918-919** (shop01c rows were added below them). The file is modified and uncommitted, so
  the committed numbers may differ again; cite the recipe names rather than lines, or cite a commit.
- `scripts/scripted_shop.py:756-757` for "play_seed logs only shop-phase actions" (section 5): the condition
  `if events is not None and phase in SHOP_PHASES` is at **759-760**.
- `observation.py:1033-1036` for the face-down encoding of a pack Spectral (section 3): the branch
  `if face_down or card.base is None: row[7] = 1.0; row[12] = i / 20.0` is at **1029-1032**.
- `jackdaw/engine/shop.py:89` for Red Deck's `spectral_rate` 0 (section 2): line 89 is a docstring table row; the
  code default is `spectral_rate: float = 0.0` at **shop.py:66**. The claim is right.
- `card_factory.py:637-639` (M3): `copy.deepcopy(copy_source)` is at **636-638**. Trivial.

## 6. OK-but-worth-noting. The "7.5 s per game" cost figure is right but unsourced

**Claim** (section 4 idea 3): "about 40 core-minutes per 300-seed panel per training seed, from shop01b_s1 + C's
recorded 7.5 s per game".

**Evidence.** Mean of the `seconds` field over the 300 games in `runs/shop01b_s1_panel/ckpt/shop01b_s1_C_part*.jsonl`
is 7.51 s (median 7.09), measured with six concurrent workers. The probe itself, same hand play and same shop C on
one core, ran 1,141 s for 300 games = 3.8 s per game (`logs/spectral/measure_sources.log`). So 7.5 s is a
contended-worker figure and 40 core-minutes is an upper bound; a single-core panel would take about 19 minutes.

**Fix.** Cite the jsonl and say "six workers"; or use the probe's 3.8 s per game for a core-minute estimate.

## 7. OK-but-worth-noting. M2 is a jackdaw bug, but the real game also hides a weaker trap

**Claim** (M2): "a trap the real game does not have".

**Evidence.** Correct for full slots: `Card:check_use` (`card.lua:1581-1588`) refuses. But in vanilla the chosen
joker is random over *all* jokers including Eternal ones (`card.lua:1434`), and the copy keeps every edition except
Negative (`card.lua:1445-1449`), so Ankh is always a gamble on which joker survives; the only thing the real game
prevents is the no-copy outcome. The note's comparison holds; this is a nuance for idea 1's write-up.

## 8. OK-but-worth-noting. Idea 3's "skip Ectoplasm" is a judgement, not a card fact

**Claim** (section 4 idea 3): "Hex, Ankh, Wraith and Ectoplasm would be skipped (they destroy jokers, zero the
money or cost hand size)".

**Evidence.** Ectoplasm trades hand size for a joker slot (Negative), the one thing the owner's deck plan is short
of; with jackdaw's M1 the trade is under-priced, which is why idea 1 asks to guard it. The sentence reads as a card
property; it is a policy choice that depends on M1 being fixed. Worded as a hypothesis it is fine.

## 9. OK-but-worth-noting. Two things the probe did not test

- **Immolate's pick order (verify).** Vanilla re-sorts the hand by `playing_card` id (deck creation order) before
  `pseudoshuffle` (`card.lua:1342-1344`); jackdaw shuffles `ctx.hand_cards` as held in `gs["hand"]`, which it keeps
  rank-sorted (`_sort_hand_desc`, `game.py:811, 1089`). Card counts and money match (probe 8), but *which* five cards
  burn may differ from the real game on the same seed. RNG-order parity only, not a gameplay mismatch, and not
  checked here beyond reading the code. (Familiar/Grim/Incantation's `random_destroy` draws from `G.hand.cards` in
  both games, which is rank-sorted by default in both; whether ties within a rank order the same way was not
  checked.)
- **Spectral packs deal a hand in jackdaw** (`game.py:400-414, 1601-1612`, Arcana and Spectral only, as vanilla
  `card.lua:1692-1700`). The note asserts that targeting cards are usable inside a pack (section 1) but probe 14
  tests only the shop-like empty hand. Worth one probe line if a Spectral teacher is built.

## Claims checked and found correct

- **All 18 cards** (section 1 table): effects, targets, use conditions and $4 cost match `game.lua:571-588` and
  `card.lua`: Familiar/Grim/Incantation (`:1319-1338`, random non-Stone enhancement from the Enhanced pool,
  cards go to the hand), Immolate (`:1340-1366`, 5 cards, +$20), seals (`:1178-1192`), Aura (`:1193-1199`,
  `poll_edition` guaranteed with no Negative, editionless target), Cryptid (`:1201-1218`, two `copy_card`s into the
  hand), Sigil/Ouija (`:1232-1260`, Ouija `change_size(-1)`), Wraith (`:1455-1465`, `create_card(..., 0.99)` =
  Rare, money to 0, needs a free slot), The Soul (`:1414-1424`, legendary, needs a free slot), Black Hole
  (`:1153-1176`, all `G.GAME.hands`), Ectoplasm/Hex (`:1467-1500`), Ankh (`:1426-1453`, refused at full slots by
  `check_use`, `:1581-1588`), `hidden = true` on The Soul and Black Hole (`game.lua:587-588`) and `_filter_spectral`
  (`pools.py:452-457`). Legendary jokers registered at `jokers.py:886, 1776, 1907, 2266, 2644`.
- **M1**: `card.lua:1495-1497`; `run_init.py:94` is the only `ecto_minus` reference in jackdaw; `consumables.py:1136`
  returns `hand_size_mod=-1`; `game.py:2728-2729` applies it. Probe 1 shows 8, 7, 6, 5.
- **M2**: `card.lua:1581-1586` plus `button_callbacks.lua:2163`; jackdaw gate `consumables.py:460-461`; create is
  step g (`game.py:2639-2640`) before destroy_jokers step m (`game.py:2717-2723`); joker create skipped at full
  slots `game.py:2770-2772`. Probe 2 shows 5 jokers to 1.
- **M3**: `card.lua:1445-1449`; jackdaw `copy.deepcopy` keeps the edition and the slot cap goes 6 to 7 (probe 3).
- **M4**: `card.lua:4217-4223` checks only `not v.edition`; jackdaw adds `not j.debuff` at `consumables.py:457, 1130,
  1148`. Probe 5.
- **M5**: `card.lua:1217` and `:1338` call `playing_card_joker_effects` (`misc_functions.lua:1580-1584`); jackdaw
  fires `playing_card_added` only at `game.py:1279` (shop buy) and `game.py:1731` (Standard pack); Hologram at
  `jokers.py:1706-1712`. Probes 6 and 7. The `spectrals.py:49-58` scenario note about Steamodded RNG order is a
  different issue, as the note says.
- **Pack table** (section 2): `game.lua:681-684`; weights Arcana, Celestial, Standard 6.5 each, Buffoon 1.95,
  Spectral 0.97, total 22.42; 0.97/22.42 = 0.0433; 6,172 non-forced slots x 0.0433 = 267 expected against 249 seen,
  1.1 standard deviations low. First-shop Buffoon in vanilla (`common_events.lua:1945-1947`) and in jackdaw
  (`shop.py:183`). Rerolls do not touch booster slots.
- **Soul / Black Hole generation**: 0.3% per card, Tarot/Spectral for The Soul, Planet/Spectral for Black Hole,
  Black Hole overriding on a double hit (`common_events.lua:2088-2100`, `pools.py:216-227`); only pack opening passes
  `soulable` (vanilla `card.lua:1732-1757`; jackdaw `packs.py:154-160`, `card_factory.py:683`), so Seance and Sixth
  Sense never produce them in either game.
- **Other sources**: Red Deck `spectral_rate` 0 and Ghost Deck the only override (`back.py:122-124`); Omen Globe 20%
  per Arcana card and `requires = {'v_crystal_ball'}` (`card.lua:1731`, `game.lua:613`, `packs.py:150-160`); Ethereal
  Tag `min_ante = 2` (`game.lua:240`) and `p_spectral_normal_1` (`tag.lua:239-251`, `tags.py:266-267`); Seance and
  Sixth Sense both rarity 2, cost 6 (`game.lua:424, 437`), handlers at `jokers.py:2149, 2167`, vanilla `card.lua:3787`
  and `:2604-2614`; `awarded_tags` exists in jackdaw state so the "no tag awarded" line is a real reading.
- **Measurement numbers** (section 2) against `logs/spectral/analyse_sources.txt`: 249/6,472 = 0.0385; 245/3,236 with
  CI 0.067-0.085; 0.83 per game; 154 of 300 (146 with none); 89/42/18/3/2; sizes 166/67/16; 239 affordable; all eight
  per-ante shares; 664 cards with the 16 ordinary Spectrals 36-49 each; Black Hole 4 and The Soul 1 in Spectral
  packs; 8 and 17 games; Seance, Sixth Sense, held Spectrals and tags all zero.
- **Recorded panel counts** (section 3) against `logs/spectral/count_recorded.txt`: no C, C2, C2s, C3, D2 or E2 job
  opened a Spectral pack; shop01/shop01b own shop 355-369 Buffoon packs and nothing else; run10_s1 17, run09m_s4 22,
  run07_s1 42 in 600 rows; Black Hole picked 10 times in total; The Soul never; ft01_s1@1M_C3 238 Arcana packs =
  0.79 per game.
- **Environment claims** (section 3): action types `SellConsumable = 10`, `UseConsumable = 11`, `PickPackCard = 14`
  (`action_space.py:136-140`); one action per legal target card via `_card_actions` for 1-card consumables
  (`gymnasium_wrapper.py:361-378`; the `CARD_COMBO_BUDGET = 200` subsample never bites at hand sizes);
  `consumable_block_reason` / `can_use_consumable` shared by mask and executor (`consumables.py:232-285, 397-478`);
  `encode_consumable` 7 features (`observation.py:489-527`); pack cards through the playing-card encoder
  (`observation.py:1195-1196`); `shop_view.py` rows carry CONS, KEY and NCARDS (docstring lines 15-27).
- **Section 4 card facts**: Triboulet X2 per scored King or Queen, Chicot disables the boss, Red Seal retrigger,
  Gold Seal $3 on scoring, Steel/Glass/Lucky Cat gated on the enhancement being in the deck (`pools.py:445-447`,
  `notes/design_ideas.md:54-57`), C3 "+0.18 ± 0.27, 0.79 Arcana packs per game, entry 38" (`README.md:47`).
