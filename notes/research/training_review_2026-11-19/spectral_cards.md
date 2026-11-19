# How the model considers Spectral cards today (with Tarot, Planet and booster packs in brief)

Read-only research, 19 Nov 2026, main checkout at 221e5ee0e. Nothing was trained, evaluated or edited.

**"Today" means** the reference agent: the shop13c finals (3 copies) on observation v2, evaluated with arm
`LH2RAOa4` (`notes/decisions/handoff.md:72`). Lineage: shop03 -> shop04c (the control, no Spectral layer) -> shop10v ->
shop12c -> shop13c (`README.md:66,72,74,75`).

**Short answer.** The network can see and name a Spectral card only inside the shop phases (in an open pack, through
the per-action shop rows). It has the actions to open Spectral packs, pick, skip and use, but it almost never opens a
Spectral pack: 6 opens in 900 panel games. The one experiment that tried to teach it (shop04) gave exposure but no
uptake and no measured gain, and the Spectral layer was then dropped. No rule in the reference arm touches Spectral
cards.

Paths are relative to `/home/lostcase/personal_projects/balatro_rl` unless absolute. `observation.rs` is cited from
`/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/native/third_party/jackdaw/crates/jackdaw-env/src/observation.rs`
(jackdaw cb107f4, the revision `native/fetch_jackdaw.sh:10` pins; `native/third_party/` is absent in the main checkout).

---

## 1. What the observation shows

There are two views. The base observation is what the hand-play network reads everywhere. The `shop_actions` rows are
an extra key that exists only in the shop and pack phases; the shop head reads it.

### 1a. Base observation (every phase)

| Where the card is | What the network gets | Evidence |
|---|---|---|
| Held consumable (2 slots) | 7 numbers per card, `obs["consumable"]` (2 x 7): identity as **one scaled number** (key id / 299), set (Tarot 3, Planet 4, Spectral 5, divided by 9), sell value, "usable now" flag, needs-targets flag, max and min targets | `native/crates/balatro_native/src/env.rs:24`; `observation.rs:1095-1110`, set index `:638`; 299 keys: `shop.rs` test `centers_table` |
| Card inside an open pack | `obs["pack_card"]` (5 x 15) uses the **playing-card encoder**. A Spectral, Tarot, Planet or Joker has no rank or suit, so it reads as "face down": only the face-down flag and its position are set. The base view cannot tell Immolate from Ankh. | `env.rs:26`; `observation.rs:863-875` ("Face down (or no base): only that, and the position") |
| Booster pack on sale | A row of `obs["shop_item"]` (10 x 9): key id as one scaled number, set (Booster 7), cost, affordable flag | `env.rs:25`; `shop.rs:515-541` (`encode_shop_item`, the port of the same encoder) |
| Counts | `entity_counts` (5 numbers: hand, jokers, consumables, shop items, pack cards); consumable slots in `global[17]` | `env.rs:27`; `observation.rs:688` |

Observation v2 (the public view the reference runs on) changes nothing here for consumables: it only zeroes
times-played and Stone-card columns in `hand_card` and `pack_card` (`native/crates/balatro_native/src/public.rs:492-523`).

### 1b. `shop_actions` rows (shop and pack_opening phases only)

One row of 62 numbers per legal action index, up to 32 rows (`shop.rs:28-29`, phases `shop.rs:40`). For a row whose
target is a Tarot, Planet or Spectral card (a `PickPackCard` in a pack, a `BuyCard`, `UseConsumable` or
`SellConsumable`):

- the same 7 consumable numbers as above (`shop.rs:770-771`, `encode_consumable` at `shop.rs:496`);
- **the card's integer key, fed to a learned 8-number embedding** (`shop.rs:782`; `scripts/shop_head.py:89,131-132`).
  The embedding table is shared with jokers. This is where a Spectral card gets a real identity;
- the action type one-hot, cost, affordable flag, entity index, and the number of card targets / 5 (`shop.rs:784-788`).

An `OpenBooster` row carries the pack's shop-item numbers and the pack's key embedding (`shop.rs:765-767,782`), so
"Spectral pack" versus "Buffoon pack" is visible. The pack's contents are not visible before it is opened (no peeking).

The shop head scores each row from [row, key embedding] plus a context: the trunk's latent, `global`, the held-joker
rows, the two consumable rows, the summed joker embeddings (`scripts/shop_head.py:14-19,136`). Held consumables enter
the context as the 7 raw numbers, without an embedding.

### 1c. Outside the shop (during a blind)

A held Spectral is the 7 numbers of 1a only. Using it is one of the flat action indices after the play and discard
slots; the per-slot head adds nothing there (`scripts/slot_head.py:17`: "zero ... on every slot that is not a play or
discard"). So in a blind the network knows a held Spectral only as one scaled float. The same limit was noted for
jokers (`notes/research/spectral_cards.md` section 3 and 4, written for the old Python engine; the encoders are ported
one-to-one).

---

## 2. Actions and masks

| Action (type id) | What it does | Notes |
|---|---|---|
| `OpenBooster` (13) | Buy and open a pack on sale | Legal only when affordable (`scripts/spectral_layer.py:104-118`) |
| `PickPackCard` (14) | Take a card from the open pack | For a card that needs targets (the seal cards, Cryptid, most Tarots) the table has **one entry per legal target set**, so the pick and the target are one action (`native/crates/balatro_native/src/table.rs:185-193`) |
| `SkipPack` (7) | Leave the pack | `scripts/rust_scripted_shop.py:264` |
| `BuyCard` (8) | Buy a loose Tarot or Planet in the shop | On Red Deck loose Spectrals are never on sale (`notes/research/spectral_cards.md` section 2: `spectral_rate` 0) |
| `UseConsumable` (11) | Use a held card, with targets where needed | In the shop and in blinds |
| `SellConsumable` (10) | Sell a held card | |

Type ids: `shop.rs:43-50`, `scripts/rust_scripted_shop.py:264`.

- **Masks.** The table is built from the engine's own legality mask (`table.rs:165-200`), so an offered action is
  legal. The Soul and Wraith need a free joker slot (`shop.rs:546`). Cards that act on hand cards need a dealt hand:
  Spectral and Arcana packs deal one, the plain shop does not (`notes/decisions/shop01_facts.md:202-210`).
- **Aura** now has one entry per editionless hand card (`table.rs:194-200`; evaluation route
  `scripts/compat_env.py:321,341`). The old note's "Aura's target cannot be chosen" is fixed.
- **Crash guard.** A mask guard drops `UseConsumable` entries the engine would refuse under The Cerulean Bell
  (`table.rs:214-224`, added after the shop04c_s2 crash, `README.md:66`).
- **Row cap.** Only the first 32 action indices are choosable in the shop phases; later ones get logit -1e8
  (`scripts/shop_head.py:5,60`).

---

## 3. The Spectral layer (shop04) and the scripted rules

### 3a. `scripts/spectral_layer.py`

Two parts (`scripts/spectral_layer.py:1-11`):

1. **Nudge, training only.** At the start of each training game a draw with probability **p = 0.25** decides whether
   the game is nudged (`:121-128`). In a nudged game, whenever a Spectral pack is on sale and affordable, the layer
   opens the leftmost one for the agent (`:104-118`). Inside the pack the agent chooses.
2. **Pack rules, training and evaluation.** An open pack that shows **The Soul**: taken, from any pack. A
   **Celestial** pack that shows **Black Hole**: taken. With both shown, The Soul. Everything else is the agent's
   choice, including Black Hole in a Spectral pack (`:83-101`, constants `:54`). A rule fires only if the pick is
   legal; otherwise the agent chooses and the case is logged.

**Rollout contract** (`:17-27`), in plain words: the scripted steps happen after the agent's action and before the
agent sees the next state. PPO never sees a state the script acted in and stores no scripted action. The scripted
steps' rewards (including the -0.02 per-step cost) are added to the agent's own transition (`:270-279`), and they
count toward the 600-step cap. More than 64 scripted steps in a row is treated as a loop and stops the run (`:56`).
The nudge draws come from their own random stream and are saved beside each checkpoint (`:29-34`).

Trainer flags: `--spectral-nudge`, `--pack-rules` (`scripts/train_ppo_baseline.py:441-444`). They cannot be combined
with `--am-rule`, `--shop-swaps` or `--late-starts` (`:531,552-556`).

### 3b. Is it in the reference? No.

- Training: the shop13c manifests have `"spectral_nudge": 0.0, "pack_rules": false`
  (`notes/decisions/rust_port/shop13/results/training/shop13c_s{1,2,3}_manifest.json:40-41`); same for shop12c and
  shop10v (`.../shop12/results/training/manifest_shop12c_s1.json:40-41`, `.../shop10/results/training/manifest_shop10v_s*.json:40-41`).
  The line descends from shop04c, the control arm, not shop04s.
- Evaluation: `ARMS["LH2RAOa4"]` has no `pack_rules` key (`scripts/rust_scripted_shop.py:112`). Only arm `AS` sets it
  (`:60`), and the rule is applied only under `ctrl.pack_rules` (`:1334-1336`).
- Decision: the owner dropped the Spectral arm and its pack rules on 11 Nov 2026; "passive Spectral recorder stays in
  every panel" (`notes/decisions/owner_questions.md:184`; `notes/decisions/shop05_plan.md:163`).

### 3c. Scripted shop C and the other rules

| Rule | Spectral | Tarot | Planet | Packs |
|---|---|---|---|---|
| Shop C (`scripts/rust_scripted_shop.py`) | never | never (C3 only: Arcana packs by a before/after deck test, `:56-57,993-999,1037-1038`) | buys a loose Planet only for the most-played hand type, then uses it (`:919,941-954`) | opens Buffoon packs only (`:981-992`); any pack without a Joker is skipped (`:1039-1040`) |
| Owner habits OH / PAO (`scripts/owner_habits_rule.py:26-28,39`) | none | none | buys and uses every shop Planet of the most-played hand | "never opens a pack" (`:6`) |
| Voucher rule AOV (`scripts/voucher_rule.py:32-38`) | Omen Globe excluded | Tarot Merchant, Tarot Tycoon whitelisted; Crystal Ball excluded | Planet Merchant, Planet Tycoon, Telescope, Observatory whitelisted | n/a. Result: no measured reading, -0.010 +/- 0.088 (`notes/decisions/handoff.md:192`); not in the reference |
| Fading ban AF (`scripts/fading_ban_rule.py:7-8`) | none | none | none | masks Popcorn and Ice Cream picks only |
| Reference arm parts: AO joker order, R replacement, LH v2 hand play | none | none | none | "Pack openings ... untouched" (`scripts/joker_order_rule.py:7`); "every shop and pack decision are the network's" (`scripts/lookahead_hand_rule.py:6-7`) |

So in the reference agent every Spectral, Tarot, Planet and pack decision is the network's own.

---

## 4. What the agent actually does

### 4a. shop04, the only Spectral experiment (lab notebook entry 44, `site/lab_notebook.html` id `shop04-spectral-nudge`, line 1516)

Two recipes, 3 copies each, both continuing shop03 for 1M steps: shop04c (control) and shop04s (nudge p 0.25 + pack rules).

| Readout | Number | Source |
|---|---|---|
| Primary: shop04s minus shop04c, blinds per game, 3 copies x 300 panel deals | **+0.104 +/- 0.276, 95% CI -0.172 to +0.381: NO MEASURED READING**. Per copy +0.737 / -0.120 / -0.303 | `notes/decisions/rust_port/shop04/results/verdicts.txt:1-9` |
| Secondary: shop04c minus shop03 (1M more plain training) | +0.366 +/- 0.316, CI +0.049 to +0.682: HELPS | same file, `:11-19` |
| Spectral packs the agent opened itself, 300 test games per copy | shop04s **1 / 6 / 0**; shop04c 1 / 2 / 0; shop03 1 / 1 / 0 | `.../results/spectral_use.txt:3-14` |
| Pack rules fired in test games | **0** in 1,800 games (rules on = rules off) | `spectral_use.txt`; `README.md:66` |
| Training exposure (shop04s) | about 1 nudged pack per nudged game (1.064 / 1.000 / 1.006); 2,448 / 2,554 / 2,405 nudged games of 9,685 / 9,990 / 9,880 | `spectral_use.txt:20-22` |
| Packs the agent opened itself in training | 63 / 177 / 7 (0.65% / 1.77% / 0.07% of games) | `spectral_use.txt:20-23` |
| Rules in training | The Soul taken 22 / 26 / 11; Black Hole (Celestial) 7 / 28 / 0; Soul shown but illegal (no free joker slot) 9 / 19 / 12 | `spectral_use.txt:20-22` |
| Agent's picks inside Spectral packs, whole training run | s1: Aura 280, Incantation 279, Ectoplasm 263, Grim 231, Sigil 217, Familiar 165, Ouija 145, Wraith 47, Ankh 20, Hex 15, Black Hole 6, Immolate 1. s2: Incantation 400, Ectoplasm 351, Sigil 335, Grim 225, Wraith 166, Ankh 86, Immolate 69, Hex 64, Aura 38, Familiar 17, Ouija 14, Talisman 7, Cryptid 6, Deja Vu 6, Trance 5, Medium 4, Black Hole 3. s3 (top): Incantation 322, Familiar 314, Ectoplasm 311, Grim 204, Immolate 192, Ankh 178, Sigil 173 | `.../results/training_spectral.txt:3,6,9` |
| Win panel, 3,000 deals per copy | shop04c 0.97 / 1.20 / 0.87%; shop04s 1.20 / 0.67 / 1.53%; shop03 0.53 / 0.60 / 1.10% | `README.md:66` |

Reading (`notes/decisions/handoff.md:842-843`, `owner_questions.md:161`): exposure worked, uptake did not. The agent
picked Spectral cards thousands of times when a pack was opened for it, but did not learn to buy the packs. The review
adds that this "does not prove Spectral cards are bad"
(`notes/decisions/advisor/rust_port/shop04_results_sol_r2.md:44`). The nudge and the training pack rules were one
bundle and cannot be separated (`notes/decisions/shop04_plan.md:78-79`).

Observed, cause not established: the four seal cards and Cryptid are almost absent from the picks (0 of 1,669 in
s1, 28 of 1,796 in s2, 7 of 1,734 in s3; totals summed here from `training_spectral.txt`), while the cards the owner
named as good, Trance and Medium, were taken 5 and 4 times in s2. Gap 1 in section 5 (targets look identical) does
not explain this alone: Aura also has one entry per hand card and was copy 1's most-picked card (280). The seal and
Cryptid entries are built by a different code path from Aura's (`table.rs:189-193` against `:194-200`); whether those
entries are missing, past the 32-row cap, or simply scored low was not checked (UNVERIFIED).

### 4b. The current reference agent (recounted here from committed events files; not a published number)

Counted with a throwaway script, `/tmp/claude-1000/-home-lostcase-personal-projects-balatro-rl/b04db4e4-330c-4f09-b155-00b689149ef1/scratchpad/count.py`,
over `events.csv` (shop-phase actions) and `hand_events.csv` (blind-phase sells and consumable uses). The offers count
below came from an inline script that was not saved.

**shop13c, own shop, obs v2, 300 panel deals per copy** (`data/jackdaw_0.2.3/shop_baseline/shop13c_s{1,2,3}+ov2+ownshop/`):

| Per 300 games | s1 | s2 | s3 |
|---|---|---|---|
| Spectral packs opened | 4 | 1 | 1 |
| Spectral cards picked | Sigil, Incantation, Ectoplasm x2, Grim | Hex | Incantation |
| Buffoon packs opened | 479 | 474 | 480 |
| Celestial packs opened (Planets picked) | 110 (110) | 27 (28) | 2 (2) |
| Arcana packs opened (Tarots picked) | 23 (0, all 23 skipped) | 10 (3) | 1 (0) |
| Standard packs opened | 19 | 16 | 2 |
| Loose Planets bought / all Planet uses in the shop (uses include Planets from other sources) | 530 / 563 | 125 / 135 | 274 / 278 |
| Loose Tarots bought / all Tarot uses in the shop | 80 / 72 | 28 / 15 | 0 / 1 |
| Consumables used during a blind (`hand_events.csv` has 1 / 33 / 32 rows, all `SellJoker`: a true zero) | 0 | 0 | 0 |

**Reference arm LH2RAOa4, 450 fresh deals per copy** (952000-952449, `data/shop21_rao_952000/shop_baseline/shop13c_s{1,2,3}+ov2+shopLH2RAOa4/`):
Spectral packs opened 9 / 1 / 0. Picks: s1 Ectoplasm x3, Wraith x2, Incantation, Hex, Ankh, Familiar; s2 Familiar.
Celestial packs 191 / 46 / 2; Arcana 33 / 9 / 1 (Tarots picked 3 / 4 / 0); Planets bought 932 / 202 / 416. In this arm
the lookahead rule plays hands from Ante 4, so blind-phase use is not the network's alone.

No Immolate, The Soul or Black Hole pick appears in any of these 2,250 games (17 Spectral picks in total).

**A Spectral picked from a pack is used on the spot.** No `UseConsumable` or `SellConsumable` row with a Spectral key
exists in `events.csv` or `hand_events.csv` of these 2,250 games. So on Red Deck the agent decides about a Spectral at
two moments only: "open the pack?" and "which card in the pack?". Holding a Spectral needs Seance or Sixth Sense
(`notes/research/spectral_cards.md` section 2), which did not occur here. The three copies differ a lot: copy 1
uses Planets and Celestial packs heavily, copy 3 almost never opens anything but Buffoon packs.

**How many Spectral packs were on offer** (recounted, shop04c own shop, 300 panel deals,
`data/jackdaw_0.2.3/shop_baseline/shop04c_s{1,2,3}+ownshop/offers.csv`, distinct pack per game): 332 / 351 / 371
Spectral packs offered, in 192 / 201 / 201 of 300 games; opened 1 / 2 / 0. Affordability was not checked here, and
offers files do not exist for shop13c (UNVERIFIED for the reference; the offer rate is a property of the game, about
0.04 per booster slot, `notes/research/spectral_cards.md` section 2). shop04c opened 3 of the 1,054 Spectral packs it was offered.

The Spectral guard (Ectoplasm twice, Ankh copies) was "not exercised" on shop03 (`site/lab_notebook.html:1492`); the
one open Ankh case (shop04s_s2, deal 100153) was replayed in `notes/decisions/shop05_facts.md:229-239`.

---

## 5. Known gaps and improvement ideas

Gaps (code-derived unless a note is cited):

1. **The shop head cannot tell targets apart.** Two `PickPackCard` rows for the same seal card on different hand cards
   have identical features: the row holds the pack card, its entity index and the *number* of targets, not which hand
   card (`shop.rs:770-788`). Identical rows get identical scores, so the network cannot choose where a seal goes.
   `notes/decisions/shop01_facts.md:209-210` says a clone "needs card-target scoring in `pack_opening`".
2. **The 32-row cap.** A jumbo Arcana pack had 198 legal actions (`shop01_facts.md:204-205`); indices past 32 can
   never be chosen (`scripts/shop_head.py:60`). How often a Spectral pack's table exceeds 32 is UNVERIFIED (the
   per-episode counter `shop/table_over_cap/pack_opening` exists, `native.rs:212-213`, but is not in the committed
   CSVs). Whether gaps 1 and 2 explain the rare seal-card picks in 4a is not established.
3. **Identity outside the shop is one number.** A held Tarot or Planet (and a Spectral, in the rare case one is held)
   is `key id / 299` in the base observation, with no embedding (`observation.rs:1095-1110`). This matters mostly for
   loose Tarots and Planets, since pack Spectrals are used on the spot (4b). The owner asked for "a proper
   held-Spectral description in v1" (`notes/research/spectral_questions.md`, answer 10). It was not built: shop04
   added no observation change (`notes/decisions/shop04_plan.md:42-43`, "no Rust rebuild").
4. **No learned reason to open the pack.** Opening costs $4-8 for an unknown, often costly card (Ectoplasm, Hex, Ankh,
   Wraith, Ouija), and Spectral packs are about 4% of booster slots. The nudge taught picking but not buying
   (`shop04_plan.md:25-28` predicted this failure mode).
5. **Seals cannot be valued by a one-hand score test.** Owner: Blue and Purple seals pay off over the run, "scoring
   alone cannot value seals" (`spectral_questions.md`, answer 6). No deck-wide enhancement or seal tally is in the
   observation (`shop01_facts.md:191-192,210`).
6. **Blind-phase consumable use is logged by key and almost never happens**: 0 uses in 900 own-shop games (4b).
7. **Old note is stale in places.** `notes/research/spectral_cards.md` describes the retired Python engine; its
   mismatches M1-M5 are fixed in the Rust engine (`notes/decisions/owner_questions.md:97,105`;
   `notes/decisions/rust_port/port_backlog.md:44`) and Aura is now targetable.

Ideas already in the notes (none approved or built):

- **Ghost Deck as a training-only exposure source** (loose Spectrals in the shop, starts with a Hex). Held back because
  the nudge already gave enough exposure (`notes/design_ideas.md:100-101`; `handoff.md:867-868`).
- **A Spectral-pack teacher (C3 extended)** valuing deck-building cards with the before/after deck test; expected
  effect "small and probably below detection", since C3's Arcana version measured +0.18 +/- 0.27
  (`notes/research/spectral_cards.md` section 4, item 3). Owner's later choice: the teacher only opens packs, the
  network learns the pick and target (`spectral_questions.md`, follow-up C).
- **Owner's own rules as features or teachers, never rewards**: The Soul always; Black Hole always from a Celestial
  pack, case by case in a Spectral pack; Immolate to thin the deck; Trance and Medium named as good
  (`notes/design_ideas.md:91-99`).
- **Sol's reading after shop04**: the late-game bottleneck is finding upgrades while holding cash, not rare-card
  exposure (`handoff.md:862-864`).
- Not in the notes, following from gaps 1-3 above (my suggestion, a hypothesis only): show which hand card a targeted pick
  acts on (a target column or slot-head style scoring in `pack_opening`), and give held consumables the key embedding.
  This would need a native observation change and a pre-registered pass.

## Not verified

- Per-game over-cap counts in Spectral packs (gap 2).
- Affordability of the offered Spectral packs in 4b, and offer counts for shop13c.
- The shop13c final manifests were read from the committed copies under `notes/decisions/rust_port/shop13/results/training/`;
  the model zips themselves were not opened (`archive/` and `.venvs/` are not present in this main checkout).
- Line numbers inside `notes/research/spectral_cards.md` refer to the old Python jackdaw and were not re-checked.
