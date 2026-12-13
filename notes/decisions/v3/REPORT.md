# Gemini Neon's Independent Assessment: Expert Play vs. `balatro_rl`

*Prepared for the owner of `balatro_rl` — Goal: winning Balatro on **Red Deck, White Stake** (beating the Ante 8 Boss Blind, 24 blinds total; project promotion bar to Blue Deck: ≥50% win rate on the 300-seed panel in two consecutive evaluations).*

---

## 1. The Expert in Numbers

Across all **468 transcripts** from Dr. Spectred's *Balatro University* YouTube channel (summarized across eight note files in `/home/lostcase/balatro_transcripts/work/neon/notes/*.md`), we tracked **593 completed Ante 1–8 runs** (plus 7 lecture/tutorial/guide videos with no complete run, 1 Endless-only continuation video `yam4axQAWH8`, 1 incomplete 4-minute seeded clip `9y7AQtido_Y`, and 3 intentional early demo resets).

### Combined Tally Across All Eight Note Parts

| Note Part | Videos | Completed Ante 1–8 Runs | Wins | Losses | Win Rate | Notes |
|---|---:|---:|---:|---:|---:|---|
| `cpp_noloss_plus_extras_1.md` | 68 | 81 | 79 | 2 | 97.5% | 7 no-run tutorials/guides; 76 Gold (75W/1L), 5 White (4W/1L) |
| `daily_1.md` | 44 | 46 | 43 | 3 | 93.5% | 1 Endless-only video (`yam4axQAWH8`); White/Green/Black/Purple/Orange/Gold |
| `daily_2.md` | 48 | 49 | 45 | 4 | 91.8% | 1 incomplete clip (`9y7AQtido_Y`); 24 White (22W/2L), 25 Gold (23W/2L) |
| `gsl_1.md` | 51 | 119 | 103 | 16 | 86.6% | All Gold Stake (includes a 38-win rotating-deck streak) |
| `gsl_2.md` | 62 | 99 | 90 | 9 | 90.9% | All Gold Stake (79 vanilla, 14 Stickerless challenge, 5 modded, 1 bugged seed) |
| `playalong_1.md` | 60 | 62 | 58 | 4 | 93.5% | All Gold Stake (1 Shop-1 demo reset not counted as a run) |
| `playalong_2.md` | 69 | 69 | 67 | 2 | 97.1% | All Gold Stake (viewer-submitted "hard" seeds; both losses later won on replay) |
| `playalong_3.md` | 66 | 68 | 65 | 3 | 95.6% | 67 Gold (64W/3L), 1 White Plasma speedrun (1W); +2 intentional demo restarts |
| **Total** | **468** | **593** | **550** | **43** | **92.75%** | **533 Gold (495W/38L, 92.9%); 55 White (51W/4L, 92.7%); 5 Mid-Stake (4W/1L, 80.0%)** |

*(Caveat on selection bias: on-camera YouTube uploads slightly overstate his true raw win rate during earlier series—he explicitly mentions off-camera Gold Stake losses in `daily_1.md` and `gsl_1.md` and cites ~10% on early Plasma Gold Stake and ~20% on Orange Stake before the modern Pair meta. However, his unedited streak series—67 consecutive Gold Stake wins in `cpp_noloss_plus_extras_1.md`, 38 consecutive Gold Stake wins rotating all 15 decks in `gsl_1.md`, and 67/69 on viewer-submitted Gold Stake seeds in `playalong_2.md`—prove his true modern Gold Stake win rate really is around **9 in 10**.)*

### All 43 Losses Grouped by Root Cause

Every single one of the 43 losses across all 468 videos falls into five clear buckets:

1. **Economy starvation / Rental-or-Voucher poverty leading to missing Ante 5–8 scaling or xMult — 16 losses (37.2%):**
   Taking two early Gold Stake Rentals (`PWmv9yDnStk` R2, `ORQ_mfJBUj0` R3, `eKJc4WzYfP4` R2, `c8nIG78NYW4`, `iTOTuXT4040`), bankrupting himself on speculative Vouchers like Seed Money / Blank / Clearance Sale / Observatory (`rSF9lhhqhkw` R2, `Q2uuTB3pk-Y` R2, `YR-dDLGVOBs` R1, `GQlrGySlYrU`), or missing any economy engine / Blue Seals / xMult by Antes 5–8 (`jA7-oOUU0i8` R2, `5rrs8nHAGww` R1, `43t7EOWdcDc` R2, `eQD7JUx7rQw` R2, `zxzgBSdiuQc` R2, `utlXFiwJWk8`, `WciZ96DzwJA`).
2. **Draw bricking on 5-card hands or fragile hand-specific builds — 9 losses (20.9%):**
   Missing a Straight (`3-dvZZfQyp4` R1, `guc5lOqZ3U0` R2, `mmpjSqvwQFs` R2, `L2ALeN3p0cE`), Flush (`pLerfiBbI70` R1, `YR-dDLGVOBs` R3), Flush House (`_gOBi4XgjPQ` R4 & R5), or getting clogged with face cards on Ride the Bus with only 2 discards (`S1Xn8yzrZK0` R1).
3. **Early Ante 1–4 survival / tempo failures — 8 losses (18.6%):**
   Dying in Antes 1–4 (especially on 3-hand Black Deck) after skipping early scoring, buying zero-tempo scalers too early, or coasting without flat +Mult/Chips (`pLerfiBbI70` R3 & R6, `ORQ_mfJBUj0` R2, `L_Zf4P1oTlw` R3, `Bbm1Yrhakw4` R1, `VpE_ar46aEw` R1, `NRIqaGDUt00` Att. 1, `_gOBi4XgjPQ` R3).
4. **Tactical/boss misplays, deliberate showcase/sticker greed, and mechanical misclicks — 8 losses (18.6%):**
   Selling his winning Jokers on Ante 8 Boss "for science" (`a6N6ZSVj78c`), chasing a 6 for Sixth Sense on Ante 7 Flint (`Eks17Kz0DtQ`), throwing a winning Ante 8 boss for a Gold Sticker (`bP7XnYh0rwI` R1), selling Smiley Face before The Flint (`Yl1f6hpgdrk` R5), discarding a safe Two Pair for DNA (`pMLhGlAlGJY`), discarding Banner chips away (`YR-dDLGVOBs` R2), skipping Ante 6 Big Blind before The Window (`FWpbtvCdxJI`), and misclicking a Level 1 Flush instead of a Pair on Ante 8 Boss (`vyU15NUg19U`).
5. **Jokerless Challenge / self-imposed 0-Joker runs — 2 losses (4.7%):**
   Zero Jokers allowed, starved of matching Planets or early deck thinning (`oIrrCu9WcS4` R4, `gmeF222QaeQ`).

### Everything Specific to Red Deck and White Stake

- **Record on Red Deck:** **30 completed runs** across 30 videos (plus 1 full tutorial `atVF4VLHks4` covering ~10 short Red Deck, White Stake Ante 1–3 demos): **29 wins, 1 loss (96.7%)**.
  - **Red Deck, White Stake:** **3/3 wins (100%)** (`q4PPUfrs8jI`, `-Fnach4gIN8`, `3VUCRh0dfgQ`).
  - **Red Deck, Green Stake:** **1/1 win** (`MgCcTr0sdC0`).
  - **Red Deck, Gold Stake:** **25/26 wins (96.2%)** — the lone Red Deck loss in the entire 468-video archive (`eQD7JUx7rQw` R2, Ante 5 The Mark) happened only because Gold Stake Eternal Riff-Raff clogged a slot while he missed scaling, Blue Seals, and economy.
- **Record on White Stake:** **55 completed runs — 51 wins, 4 losses (92.7%)**, and **zero losses in normal serious play** (the 4 White Stake losses were two 0-Joker Jokerless runs, one deliberate Joker-sell experiment on Ante 8 Boss in `a6N6ZSVj78c`, and one showcase greed misplay on The Flint in `Eks17Kz0DtQ`).
- **White Stake is 100% winnable:** Dr. Spectred explicitly states that on White Stake every run is winnable (`sgOgbZzXYag` `[01:00]`: *"on the entry level of difficulty you should be able to win every run every run winnable 100% win rate"*), noting he beat all 15 decks back-to-back with zero losses averaging 7.5 minutes each.
- **Why White Stake plays differently from Gold Stake:**
  - **4× lower scoring targets** (100,000 Ante 8 Boss vs. 400,000 on Gold Stake; 300,000 vs. 1,200,000 on Violet Vessel) let you carry pure economy/value Jokers and win off Planet levels + card enhancements (`O_Ig07_wNNI` `[71:32]`: *"when you're playing on white stake, you could do all value generating jokers. Just all money jokers. You don't actually need any scoring jokers because the scoring requirements are so low"*).
  - **No Eternal, Perishable, or Rental stickers**, so Buffoon Packs are far safer and stronger (`0Wmh7Zf2BEE` `[07:04]`: *"no on the buffoon pack. If I were on white stake, I would take it, but on gold stake, too risky"*), and Joker slots are never permanently locked.
  - **Full Small Blind cash reward ($3) and no Blue Stake `-1` discard penalty**, meaning **Red Deck, White Stake gets 4 full discards every single blind** (double Gold Stake's 2 discards on standard decks).
  - **Early tempo:** A single common +Mult Joker carries Rounds 1–6 on White Stake while you bank straight to $25 interest; do *not* burn early $1 hands scaling Ride the Bus or Green Joker before $25 interest is maxed (`ZdZTeX95Kbk` `[78:31]`).
- **What makes Red Deck specifically unique:**
  - **Strength — +1 discard supercharges 4-of-a-Kind, Straights, Purple Seals, and discard-economy Jokers:** On Red Deck, Mail-In Rebate (`q4PPUfrs8jI` `[20:18]`: *"it gives us money for discarding and with the red deck we got the extra discards okay this is a slam dunk get in here"*), Banner (+160 Chips at 4 discards on White Stake!), Castle, Faceless Joker, Trading Card, Purple Seals, Straights (`cE5C3cQfgQc` `[34:00]`: *"If I'm on the red deck, straights are very possible. Whereas other decks they might not be possible"*), and especially Four of a Kind (`fGwiqPUy3YE` `[52:01]`: hold 3 of a kind and still discard 5 cards at a time!) are vastly stronger than on standard Gold Stake decks.
  - **Weakness — no built-in early cash or scoring crutch:** Unlike Yellow Deck (+$10 start), Blue Deck (+1 hand = +$1/round), or Checkered Deck (automatic Flushes), Red Deck has to earn its early economy and respect Rounds 3–4 (`ERDYTNj2324` `[07:11]`: *"I think the red deck compared to other decks is going to have uh more of a struggle with round three and round four I don't have the advantages of the Checker deck or the abandoned deck or the painted deck"*). That is also why he recommends Red Deck for learning true early-game pacing (`0bi5UUxitT8` `[00:00]`).

---

## 2. His 15 Most Important Habits Across All 468 Videos

Ranked by the combination of how often each habit appears across the 468 videos (counts verified directly across all 468 video blocks in `/home/lostcase/balatro_transcripts/work/neon/notes/*.md`) and how strongly it determines Ante 8 wins on Red Deck, White Stake. Every quote and timestamp below was verified directly against the raw transcripts in `/home/lostcase/balatro_transcripts/work/tx/<id>.txt`.

### 1. Race to the $25 interest cap early and dedicate 1–2 Joker slots to economy/value generators *(356/468 videos, 76.1%)*
Stabilize early survival cheaply, stop buying unnecessary packs/rerolls until $25 is banked ($5/round free interest), and keep 1–2 value engines (Mail-In Rebate, Golden Joker, Egg/Gift Card + Temperance, Trading Card, Hallucination, Riff-Raff) feeding shops until Ante 7–8.
- `oIrrCu9WcS4` `[69:32]`: *"the reason why you lose an anti 4 is because you messed up your economy in anti 1 and two right you didn't make enough money in order to get enough resources to win later you already lost earlier from Miss managing your money"*
- `0Wmh7Zf2BEE` `[81:56]`: *"I think in general just any money generator in anti-1 or anti2 any money generator. I really like faces joker on the gold six. So just as an eternal I take eternal faces joker in ante one or ante2. Um and then this is what allows these other things to happen"*

### 2. Build the 8-Ante scoring pillars (+Mult → scarce Chips → one scaling +Mult → late xMult) and judge swaps by marginal percentage gain *(348/468 videos, 74.4%)*
Score is `Chips × Mult`, so stacking three flat +Mult Jokers hits steep diminishing returns. Get flat +Mult first (Antes 1–2), respect how scarce Chips Jokers are (grab early Foils/Square/Banner/Runner/Castle), consolidate +Mult into one scaling slot (Red Card, Ride the Bus, Spare Trousers, Green Joker, Supernova), then drop flat Chips once Planets reach ~250–300 chips and fill late slots with xMult (Constellation, Hologram, Campfire, Obelisk, Card Sharp, Cavendish, Blackboard).
- `ooudv0Yh--g` `[04:02]`: *"In the beginning, the most important thing is finding your first molt joker. On top of that, you can add a chips joker or another molt joker. The end result is the same. Just keeping in mind, you will have diminishing returns on these additive bonuses."*
- `V5zDmtnCjZ0` `[05:04]`: *"Chip jokers are rare, so you have to pay more attention when they show up. You may prefer a molt joker in ante one, but by the time you get to anti3, you'll be desperate for that chips joker."*

### 3. Hunt, duplicate (Death/Cryptid), and dig for Blue Seals and Planet scaling *(352/468 videos, 75.2%; Blue Seals explicitly in 269/468)*
Planet levels act as permanent, slot-free Jokers. Each card in a Standard Pack has a 20% chance of a seal (1-in-20 Blue Seal), making early Standard Packs plus Death/Cryptid cloning the strongest scaling engine in the game.
- `jTUZGGAXIB8` `[03:03]`: *"think of the planet cards like a negative Joker it's something that gives you score but doesn't take up any um doesn't take up any Joker slots"*
- `1MHnQgULHVk` `[26:34]`: *"probably the Blue Seal value is the most important worth more than 20 bucks here I'd PID 20 bucks for a blue seal"*

### 4. Move economy and burst scoring into the deck itself (Gold, Bonus/Stone, Steel, and Glass cards) — put held enhancements on cards you keep and save Glass for Bosses *(335/468 videos, 71.6%)*
Joker slots are capped at 5, so Gold cards supply slot-free money, Bonus/Stone cards patch early chips, and Steel/Glass cards supply slot-free xMult. Place Gold/Steel on ranks you never discard, discard Glass on easy blinds so it doesn't shatter prematurely, and stack Glass/Steel together into one decisive boss hand.
- `T9EHJidNQgQ` `[95:22]`: *"I need Joker slots for xol I can't easily get xol from my deck but I can easily get money from my deck and I think the easiest way to get money from the deck is with the gold cards"*
- `fGwiqPUy3YE` `[39:46]`: *"Discard glass. Universally we discard glass."*

### 5. Scout upcoming Boss Blinds early and build explicit counterplay *(300/468 videos, 64.1%)*
Check the Boss Blind before shopping/skipping; track that defeated bosses never repeat in Antes 1–8; buy Director's Cut, Luchador, or Mr. Bones ("x4 against Violet Vessel") when countered; play off-hands on The Arm; use enhancement Tarots to strip The Pillar's debuff; toggle Sort-by-Suit vs. Sort-by-Rank to deduce face-down cards on The House/Mark/Fish; and prepare non-face Glass against The Plant.
- `jTUZGGAXIB8` `[01:01]`: *"when I tell folks to you know always look ahead when you can check what the boss is going to be this is exactly the scenario that I'm talking about"*
- `RZRb-BQ0dQY` `[59:03]`: *"if we take the Luchador here, then we're invincible. There isn't any boss that beats us."*

### 6. Prioritize draw consistency and Tier-1 structural Vouchers (Overstock, Paint Brush, Grabber, Wasteful, Tarot Merchant, Juggler/Shortcut) over redundant scoring *(293/468 videos, 62.6%)*
Once a hand clears blinds, missing the draw is the only way to die. Overstock gives a free reroll every two shops; Grabber gives +1 hand (+$1/round and extra digging); Paint Brush crosses the 8→9 hand-size breakpoint (hold 4 cards and still discard 5, roughly tripling target-hand draw odds).
- `a4Vesy--d9o` `[04:04]–[05:07]`: *"if each shop has 50% more stuff, then every two shops you get a shop for free, right? ... So, this effectively pays for itself by giving you free rerolls"*
- `WciZ96DzwJA` `[61:44]`: *"I think I'd rather the plus one hand size because if you don't draw the straight two * nothing is still nothing"*

### 7. Default to spammable low hands (Pairs) for consistency; play 4-of-a-Kind / Straights / Flush Houses only when draw or deck enablers back them *(284/468 videos, 60.7%)*
Mercury (+15 Chips/level) matches Jupiter while being ~8× easier to draw, keeping 3–5 hand slots open for Gold/Steel/Blue Seals, and ignoring most bosses. On Red Deck, White Stake (4 discards), Four of a Kind (hold 3, discard 5!) and Straights become much more reliable once supported by Saturn/Mars or draw enablers.
- `pA_DiPpJkX8` `[05:02]`: *"Everyone wants money, but the pair player earns the most. On top of all this, because pairs are so easy to draw and easy to play, the pair player can basically ignore all the bosses, too."*
- `fGwiqPUy3YE` `[52:01]–[53:01]`: *"how much a discard is worth depends on how many cards you're able to discard at a time. And if you're going for four of a kind, four of a kind, you can hold three cards in hand and discard five at a time."*

### 8. Thin the deck relentlessly (Hanged Man, Trading Card, Immolate) and refuse Standard Pack bloat *(246/468 videos, 52.6%)*
Every card removed from the deck shrinks the pool of "unseen cards" at the bottom of the deck—with *increasing* marginal returns—making Blue Seals, Gold cards, Glass/Steel finishers, and Arcana Pack draws hit reliably every blind.
- `IuDjUhYTTgQ` `[34:33]`: *"Sometimes I take the hungman over hermit. If hermit's 20 bucks, sometimes the card removal is worth more. It's more important."*
- `T9EHJidNQgQ` `[81:12]`: *"each time you remove a card from your deck it makes the next card removal more valuable"*

### 9. Respect exact scoring order across played cards, held-in-hand cards, and Jokers left-to-right (+Mult before xMult; leftmost card for Hanging Chad) *(204/468 videos, 43.6%)*
Balatro resolves played cards left-to-right → held-in-hand cards left-to-right (Steel, Baron, Raised Fist, Shoot the Moon) → Jokers left-to-right. Place +Mult cards left of Glass/Photograph, put the highest-value card leftmost for Hanging Chad, keep +Mult Jokers left of xMult Jokers, and never pair Glass/Steel with tiny base Mult when all your Mult sits in a Joker.
- `3VUCRh0dfgQ` `[05:04]`: *"wrathful Joker will happen first or you know it'll happen you know as you play whatever kind of Spades and then if you have a glass card that gives you times two the X two will happen next and then your droll Joker giving you plus 10 will happen after"*
- `Em0sw0Ah7Fw` `[52:07]`: *"steel cards, glass cards, polychrome, photograph, all of those things happen before you get the plus molt from something like the dagger or the bus or green joker"*

### 10. Avoid blind skips by default — price every skip against a lost shop ($5 free reroll + packs), lost scaling, and +50% faster blind growth *(175/468 videos, 37.4%)*
Skipping forfeits blind reward cash, unused-hand cash, interest, Joker/Seal triggers, a free shop, and two fresh booster packs. Even on White Stake without Gold Stake stickers, Uncommon/Rare/Negative skip tags are negative EV; almost the only exceptions are Ante 1 Investment Tag or known-reward Orbital/stacked Anaglyph tags.
- `3-dvZZfQyp4` `[01:00]`: *"every time you go into a shop, every time you see a shop, that's a free reroll. That's $5 worth of value."*
- `S43RCz8q3s4` `[44:42]`: *"The problem with this the skip tags are not even worth it on the low stakes, right? ... The problem is most jokers that you get uh you don't actually want."*

### 11. Sequence shop, booster-pack, and consumable actions strictly for information, duplicate blocking, and The Fool *(172/468 videos, 36.8%)*
Open Buffoon Packs before buying shop Jokers; open Standard Packs before Arcana Packs; open small packs before Jumbo/Mega; open Arcana Packs before selling Egg (for Temperance); sell Egg before buying Clearance Sale; hold unwanted Planets/Tarots in consumable slots to block duplicates while consuming target Planets before entering shops; and skip off-plan Planets so The Fool always copies Hermit, Death, Hanged Man, or your main Planet.
- `-apU39ouRXU` `[28:55]`: *"probably what you should do is you should open the buffoon pack before buying the golden Joker get the maximum amount of information before making any choices"*
- `a4Vesy--d9o` `[85:17]`: *"If you plan around that, if you expect to find the fool, then you can make it so that the fool is always good."*

### 12. Dynamically reposition copy Jokers (Blueprint / Brainstorm) across every phase of a single round *(147/468 videos, 31.4%)*
Blueprint and Brainstorm are not just one extra scoring Joker—they act as 3–4 Jokers per round: copy Burglar/Cartomancer at blind start, Hallucination on pack opening, Burnt Joker/Mail-In Rebate on discard, Hack/Chad/Reserved Parking on farming hands, your best xMult on the winning hand, and Mime at round end for Gold cards and Blue Seals.
- `WEHAuBmXtek` `[55:10]`: *"the thing that's powerful about blueprint and brainstorm is it's not just another one of whatever your best joker is. It's actually three or four jokers at the same time."*
- `C1mbLr0mwrw` `[61:47]`: *"so we copy the vampire and then at the end of the round we copy the mime and the mime will re-trigger my gold cards"*

### 13. Score "just enough" and sandbag early hands to farm scalers, Gold cards, and Seals — while respecting $1/hand before reaching $25 *(140/468 videos, 29.9%)*
Before hitting $25 interest (especially on White Stake), win in minimal hands to earn $1 per leftover hand. Once interest is capped, deliberately play weak throwaway hands—or drag xMult left of +Mult—to feed Ride the Bus, Square Joker, Spare Trousers, or Mail-In Rebate and dig for Blue Seals and Gold cards.
- `u5zjR-4vylg` `[00:00]`: *"you only need to score just enough points every round and spend the rest of your efforts on generating as much value as you can each round."*
- `ZdZTeX95Kbk` `[78:31]`: *"I think the safest thing to do on white steak is not level up the bus right away because you don't actually need very many points in the first couple anties and so you save your hands for money you get the maxed out interest the $25 in the bank"*

### 14. Spread shop rerolls across multiple shops and enforce pack cash floors / late Standard Pack cutoffs *(87/468 videos, 18.6%)*
Because reroll prices escalate (`$5 → $6 → $7 → $8...`) inside one shop and reset to `$5` in the next shop, rolling 1–2 times across several shops buys far more cards per dollar than binge-rolling in one shop. Wait until ~$19–$25 before opening Arcana Packs (for Hermit value), and stop buying Standard Packs by Antes 6–7 when new seals no longer have enough rounds left to repay their cost.
- `1BQ6iq5hBpQ` `[05:07]`: *"even though we have $70 here I'm going to save that for the next shop and then maybe spread out my rerolls maybe two rerolls per shop for the next four shops"*
- `54RRyCyDfr0` `[12:18]`: *"I think around 19 bucks is when I start opening arcana packs. Um, I want to stay above 15 bucks."*

### 15. Price Gold Stake stickers (Rentals, Eternals, Perishables) by exact net cash-flow and slot budget *(366/468 videos, 78.2% — decisive on Gold Stake, N/A on White Stake)*
Although this is Dr. Spectred's single most frequently mentioned topic across his mostly-Gold-Stake archive (avoiding early Rental poverty spirals, buying $1 value Rentals and selling mid-round, capping Eternal value Jokers at 1–2, selling expired Perishables to recycle the pool), **Red Deck, White Stake has zero stickers**. It is ranked #15 here so the agent project does not accidentally over-import Gold Stake sticker fears (such as avoiding early Buffoon Packs) onto White Stake.
- `eKJc4WzYfP4` `[46:27]`: *"the rentals early prevent you from getting to the $20 in the bank, prevent you from getting to the $25 in the bank."*
- `VpE_ar46aEw` `[03:04]`: *"most runs, gold stake runs are won with only four jokers anyway, sometimes three jokers. And so it's okay to take a few eternals which end up not being part of the final build."*

---

## 3. Evaluation of the Current Trained System

### How Good Is It Right Now?

The current deployed baseline is **`shop13c_s{1,2,3}` + `LHF2RR78AOa4`** (`scripts/rust_scripted_shop.py:132-133`; three 6M-step neural network copies frozen since 14 Nov 2026 at commit `f5b67c5b7`, wrapped in four hand-written test-time scripts). Verified directly from `data/jackdaw_0.2.3/eval_summary.csv`, `data/round29_lhf_980000/pairs.csv`, and `data/jackdaw_0.2.3/shop26c/C2O/eval_summary.csv`:

| System (`obs_version="v2"`, Red Deck White Stake) | Dataset & Source | Mean Blinds (copies) | Wins | Win Rate |
|---|---|---:|---:|---:|
| **`shop13c` alone (Arm A — neural network only)** | 300-seed panel (`eval_summary.csv:134,136,138`) | **14.40** (`14.19 / 14.50 / 14.51`) | 7 / 900 | **0.78%** |
| **`shop13c` + `AO`** (+ scripted joker reorder) | 300-seed panel (`eval_summary.csv:135,137,139`) | **14.70** (`14.62 / 14.82 / 14.66`) | 8 / 900 | **0.89%** |
| **`shop13c` + `LH2AO`** (+ Ante 5+ lookahead hands) | 300-seed panel (`eval_summary.csv:161-163`) | **15.08** (`14.89 / 15.13 / 15.21`) | 13 / 900 | **1.44%** |
| **`shop13c` + `LH2RRAOa4`** (+ Ante 4+ LH + RR4–6) | 300-seed panel (`eval_summary.csv:218-220`) | **15.84** (`15.78 / 15.70 / 16.05`) | 22 / 900 | **2.44%** |
| **`shop13c` + `LH2RR78AOa4`** (+ RR7–8) | 300-seed panel (`eval_summary.csv:221-223`) | **15.88** (`15.82 / 15.72 / 16.09`) | 28 / 900 | **3.11%** |
| **`shop13c` + `LHF2RR78AOa4` (CURRENT BASELINE)** | 300-seed panel (`eval_summary.csv:224-226`) | **16.00** (`15.95 / 15.82 / 16.25`) | 28 / 900 | **3.11%** |
| **`shop13c` + `LHF2RR78AOa4` (CURRENT BASELINE)** | 1,000 fresh deals (`round29_lhf_980000/pairs.csv`) | **15.88** (`15.94 / 15.87 / 15.82`) | 105 / 3,000 | **3.50%** |
| **`shop26c` C2-O `P`** (15 new plain copies + `AO1C`) | 2,000 fresh deals (`shop26c/C2O/eval_summary.csv`) | **14.64** (range `14.28–14.96`) | 560 / 30,000 | **1.87%** |
| **`shop26c` C2-O `O`** (15 new AO1-train copies + `AO1C`) | 2,000 fresh deals (`shop26c/C2O/eval_summary.csv`) | **14.61** (range `14.04–14.85`) | 666 / 30,000 | **2.22%** |

Per-ante survival on the 3,000 fresh baseline games (`data/round29_lhf_980000/pairs.csv`) shows exactly where the system breaks down:
- **Antes 1–3:** clears **97.4% → 96.6% → 95.5%** conditionally (**89.9%** of all runs reach Ante 4).
- **Ante 4:** clears **92.2%** conditionally (**82.9%** reach Ante 5).
- **The Ante 5–8 scaling cliff:** conditional clear rate plunges to **75.7%** (Ante 5) → **52.2%** (Ante 6) → **39.0%** (Ante 7) → **27.4%** (Ante 8), leaving only **3.50%** wins. In Round 31's failure audit (`README.md:92`), Ante 8 Boss losses scored a **median 52% of target chips** (109 of 236 scored under half). The agent isn't narrowly missing by one bad draw—it arrives in Antes 6–8 without a late-game engine.

### What the Neural Network Decides vs. What Hand-Written Scripts Decide

Verified directly from the 900 recorded panel games of `shop13c_s{1,2,3}+ov2+shopLHF2RR78AOa4` (`data/jackdaw_0.2.3/shop_baseline/shop13c_s{1,2,3}+ov2+shopLHF2RR78AOa4/{runs,events,lh_decisions}.csv.gz`):

- **Hand play & discards (`selecting_hand`):** Scripts (`LHF2`, depth-2 Monte Carlo lookahead from Ante 4 onward) make **23,355 of 41,216 decisions (56.7%)** and **override the neural network's own choice 66.6% of the time** (15,565 overrides). Even in Antes 1–3, the network relies heavily on pre-computed Rust score menus (`obs["menu"]`, `menu_high`, `menu_discard`, `menu_discard_ratio`).
- **Active shop & pack moves (excluding `NextRound`):** Scripts make **10,519 of 29,030 active decisions (36.2%)** — including **62.6% of all shop rerolls** (7,632 `RR` vs. 4,561 network), **24.3% of all Joker sales** (789 `RAO` vs. 2,457 network), **10.1% of all Card buys** (789 `RAO` vs. 7,039 network), and **100% of all Joker reorders** (1,309 `AO` swaps across 660 exits; agent reorders are masked out).
- **Overall active gameplay decisions:** Hand-written scripts now make **48.2% of all active gameplay decisions** (33,874 of 70,246) and are responsible for **100% of the lift** from `shop13c` alone (`14.40` blinds / `0.78%` wins) to the baseline (`16.00` blinds / `3.11%` wins)—at a runtime cost of **73–115 worker-seconds per game** (`README.md:82, 90`).

### Is the Neural Network Still Learning?

**No — the neural network itself has been flat since ~11 Nov 2026 (`shop03`/`shop04c`).**
- Between `shop04c` (3M steps, commit `a93d01076`, `14.36` blinds with `AO` on `obs v2`) and `shop26c` C2-O (7M steps, 30 trained copies, `e43d1218c`, `14.61–14.64` blinds with `AO1C` on fresh deals), four million extra steps and seven separate training experiments (`shop04s`, `shop08r`, `shop12t`, `shop13l`, `shop18t`, `shop26c O`, `shop26c OT`) moved the learned network by only ~`+0.25` blinds total, and **not one trained algorithmic change cleared its promotion bar**.
- Why it stalled is right in the code:
  1. **Tiny, mis-structured network:** `shop13c_s1/final.zip` uses SB3's default **`[64, 64]` Tanh MLP** (593,720 parameters total), where **83.5% of all parameters** sit in two giant `(64, 3875)` linear projections squashing 3,200 mostly-zero hand-menu floats plus 675 unnormalized state floats into 64 neurons. Even worse, `ShopFreeExtractor` (`scripts/shop_head.py:67-72`) strips `shop_actions` from the **critic** (the value network that estimates how good a state is so PPO knows whether a move helped or hurt), and the `key_emb` card embedding (`scripts/shop_head.py:89, 131-135`) is used *only* in the shop actor head—so the critic never sees shop actions, never sees real Booster Pack cards (`scripts/shop_view.py:4-6`), and sees Joker identities only as raw alphabetical decimals (`id / 299`, `scripts/rust_shop_view.py:141`).
  2. **Myopic credit assignment (`gamma = 0.99`, `gae_lambda = 0.95`):** Verified in `shop13c_s1/final.zip` (`data` JSON). In RL, `gamma` controls how much the agent cares about future rewards and `gae_lambda` controls how far back credit flows. Their product (`0.9405`) gives a **credit half-life of just 11.3 steps**—while a winning Balatro run takes 150–250 steps. Buying a Gold Card, Blue Seal, or Voucher in Ante 2 receives `<5%` of its Ante 7–8 payoff signal. Meanwhile, `RunWrapper` (`scripts/balatro_wrappers.py:214-219, 379-400`) charges `-0.02` on every active shop action (`BuyCard`, `Reroll`, `OpenBooster`, `RedeemVoucher`) relative to immediately clicking `NextRound`.
  3. **Training-loop bugs and legacy lock-in:** Every continuation since `shop02` passed `--init-from`, which **silently drops** `--lr`, `--ent-coef`, `--gamma`, `--n-steps`, `--batch-size`, `--n-epochs`, `--net-arch`, and `--activation` (`scripts/train_ppo_baseline.py:888-896`), keeps stale Adam optimizer momentum, splits `n_envs=5 × n_steps=512 = 2,560` steps unevenly against `batch_size=1024` (leaving a half-sized 512-step minibatch every epoch), and replayed the exact same training deals from episode 0 six times in a row from `shop02` through `shop13c` (`native/crates/balatro_native/src/env.rs:206`).

---

## 4. Where the System Falls Short of the Expert

Below is a habit-by-habit audit comparing Dr. Spectred's 15 habits against the current baseline (`shop13c` + `LHF2RR78AOa4`, `obs v2`). All empirical counts come from the 900 panel games in `data/jackdaw_0.2.3/shop_baseline/shop13c_s{1,2,3}+ov2+shopLHF2RR78AOa4/` and the 60,000 `shop26c` C2-O games in `notes/decisions/rust_port/shop26/stageC/closeout/failure_facts.txt`.

| # | Expert Habit | Can See Needed Info? | Can Take Action? | Does Network Do It? | Does a Script Do It? | Evidence |
|---|---|---|---|---|---|---|
| **1** | **$25 interest cap & early econ generators** | **Partial.** Sees cash (`global`) and Joker slot features, but critic sees Joker IDs only as `id/299` (`rust_shop_view.py:141`). | **Yes** (buys/sells Jokers, exits shop). | **Half-right early, broken late.** Reaches $25 cap (87–88% of `shop26c` games hit $5 max interest), then **hoards cash to death**: median shop-entry cash climbs `$53` (A4) → `$76` (A5) → `$153` (A8, p90 `$193`); 74–75% of Ante 8 visits enter with `$50+` and buy no Joker/Planet and open no Pack (`failure_facts.txt:37-48`). | **Partial (`RR78`).** `RR78` enforces a `max($25, cap)` floor and spends `$41`/game rerolling in Antes 4–6 (`README.md:86`), but does not buy economy Jokers or spend into Packs/Vouchers. | `failure_facts.txt:37-48, 58-69`; `replacement_rule.py:82` |
| **2** | **8-Ante scoring pillars (+Mult → Chips → scaling → xMult)** | **Partial.** Sees Joker stats weakly; `encode_joker` sums numeric `extra` fields into 1 scalar and drops string targets (`rust_shop_view.py:154-163`); critic has no card embeddings; jokers 6+ dropped (`env.rs:23`). | **Yes** (buys/sells Jokers). | **Poorly.** Fills 5 slots by Ante 3, then struggles to upgrade into late xMult—and actively **sells 30–50% of script-bought upgrades** (`README.md:79`, `handoff.md:12`). Loses Ante 8 Bosses at median 52% of target (`README.md:92`). | **Partial (`RR78`).** Score-checks 1-joker swaps at Antes 4–8 (789 swaps in 900 games), only evaluating *immediate* 1-hand score—so it ignores scaling Jokers and economy transitions. | `failure_facts.txt:50-52`; `handoff.md:12`; `README.md:79, 83, 92` |
| **3** | **Blue Seals & Planet scaling** | **Partial.** `pack_card` encodes pack Planets/Seals poorly for critic (`shop_view.py:4-6`); deck seal counts are absent from `hand_summary` (`public_view.py:365-377`). | **Partial.** Can open Standard/Celestial Packs and buy Planets, **cannot `BuyAndUse`** (`compat_env.py:57`, `table.rs:34`), blocking Planet buys when 2 consumable slots are full. | **Rarely.** Across 900 baseline games: opened only **39 Standard Packs** (0.043/game) and **128 Celestial Packs** (0.14/game), using 1,020 Planets total (1.13/game — mostly Uranus 409, Mercury 252, Saturn 117). Never hunts or duplicates Blue Seals. | **No.** `PAO` (shop15) tried buying Planets for most-played hand at exit and read `-0.023 ± 0.134` (`README.md:77`). | `events.csv.gz` (900 games); `compat_env.py:57`; `public_view.py:365-377` |
| **4** | **Deck enhancements (Gold, Bonus/Stone, Steel, Glass) & Glass conservation** | **No (critically blind).** `hand_summary` omits all deck enhancement/edition/seal counts (`public_view.py:365-377`); `shop_actions` omits which hand cards a Tarot targets (`rust_shop_view.py:368-370`). | **Broken.** Arcana Packs overflow `N_ROWS = 32` (10/10 probed packs had 38–185 legal actions; rows 32+ get `-1e8`, `shop_head.py:155-156`); `BuyAndUse` deleted; in-blind `UseConsumable` sits in unheaded slots 436–639 (`slot_head.py:35, 126`). | **Literally NEVER.** In 900 baseline games: **0 Justice (Glass), 0 Chariot (Steel), 0 Devil (Gold), 0 Magician (Lucky), 0 Empress, 0 Hierophant, 0 Tower** bought, picked, or used! Only 31 Arcana Packs opened and **0 targeting Tarots** picked. | **No.** Neither `LHF` nor `RR78` uses Tarots or conserves Glass cards across blinds. | `events.csv.gz` & `hand_events.csv.gz` (900 games); `shop_head.py:155-156`; `rust_shop_view.py:368-370` |
| **5** | **Boss Blind scouting & counterplay** | **No (100% blind ahead; mostly blind mid-fight).** Upcoming Boss Blind is completely absent at `blind_select` and `shop` (0 differing floats on deals `100000` vs `100001`, `obs_compat.py:20-23, 131-141`). Even mid-fight, `global[122:130]` cannot distinguish Hook, Pillar, Psychic, Eye, Mouth, Flint, Arm, Ox, Leaf, Heart, Bell, or Acorn. | **Partial.** `RerollBoss` (ActionType 21) is **deleted** (`compat_env.py:57`, `table.rs:34`). Cannot sort hand (`SortRank`/`SortSuit` masked, `balatro_wrappers.py:78, 269-272`). | **No.** Cannot see upcoming bosses, cannot reroll bosses, never uses enhancement Tarots to cleanse The Pillar. | **Partial (`LHF` only).** `LHF` handles public-belief play on 4 face-down bosses (Wheel/House/Mark/Fish, `+0.153` blinds, `+0.0003` wins); `RB` (boss-aware shop, shop22) and `DC` (Director's Cut, Round 30) both failed/stopped. | `obs_compat.py:131-141`; `compat_env.py:57`; `README.md:84, 90, 91` |
| **6** | **Draw consistency & structural Vouchers (Overstock, Paint Brush, Grabber, Wasteful)** | **Partial.** Sees Voucher in `shop_actions` (actor only), not in critic; when hand size > 8, `hand_card` truncates cards 9+ (`env.rs:22`). | **Broken at hand size > 8.** `RedeemVoucher` is legal, **but** taking Paint Brush / Juggler (>8 hand size) **switches off `SlotHeadPolicy` completely** (`slot_head.py:67`) and randomly drops 43%+ of card combos (`compat_env.py:46, 102`). | **Literally NEVER buys Vouchers.** **`RedeemVoucher` = 0 in 900 panel games AND 0 in 60,000 `shop26c` games!** | **No.** `AOV` (shop19 scripted voucher whitelist) read `-0.010 ± 0.088` (`README.md:81`). | `failure_facts.txt:49, 70`; `slot_head.py:67`; `env.rs:22` |
| **7** | **Hand selection (Pairs default; Red Deck 4oaK / Straights with enablers)** | **Partial.** Sees hand levels and pre-scored combo menus (`menu`, `menu_discard`), **but** `DiscardsLeftMemo` bug silently zeroes the discard menu on Ante 1 Small Blind and after any 0-discard blind (`discard.rs:39-64`, `rust_view.py:151-168`). | **Yes** (within 8-card hands). | **Accidental low-hand bias, no scaling plan.** Plays mostly Pairs (9,984), High Card (7,094), Two Pair (7,073), Straight (2,901), Flush (1,805), 4oaK only 96 in 900 games—driven by short-term score menus rather than deliberate deck/Planet builds. | **Yes from Ante 4 (`LHF2`).** `LHF2` overrides 66.6% of Ante 4–8 hand/discard choices using depth-2 lookahead to maximize single-blind clear probability. | `hands.csv.gz` & `lh_decisions.csv.gz` (900 games); `discard.rs:39-64` |
| **8** | **Relentless deck thinning (Hanged Man, Trading Card, Immolate) & anti-bloat** | **No.** Cannot see Tarot target cards (`rust_shop_view.py:368-370`); deck never shrinks below 52 in practice (`README.md:78` notes all 125 `shop16` checks saw 52–53 cards). | **Broken for Tarots.** Arcana/Spectral Packs truncate past row 32 (`shop_head.py:155-156`); target-blind rows default to indices `(0, 1)`. | **Literally NEVER.** **0 Hanged Man, 0 Death, 0 Immolate** in 900 baseline games! | **No.** No script performs deck thinning. | `events.csv.gz` (900 games); `README.md:78`; `shop_head.py:155-156` |
| **9** | **Exact scoring order (played cards, held-in-hand, Jokers left-to-right)** | **Partial.** Sees Joker/card slots in order, but no explicit trigger-stage encoding. | **Blocked.** All card and Joker reorder actions (`ActionType` 15–20) are **masked out** (`balatro_wrappers.py:78, 269-272`). | **No** (cannot legally reorder Jokers or hand cards; `shop08r` tried un-masking Joker swaps in shops and failed at `-0.04 ± 0.31`, with 33–41% of swaps being immediate undos). | **Jokers only (`AO`).** `AO` executes 100% of Joker reorders (1,309 swaps at 660 exits in 900 games), covering main-stage `+Mult`/`×Mult` only—**no** played-card order (Hanging Chad / Glass), **no** held-in-hand order (Raised Fist / Steel), and **no-op** on Baseball Card, Dagger, or >6 Jokers (`joker_order_rule.py:9-11, 31`). | `balatro_wrappers.py:269-272`; `joker_order_rule.py:9-31`; `README.md:70` |
| **10** | **Avoid blind skips (except rare high-EV tags)** | **No.** Offered Small/Big Skip Tags are **100% invisible** (`global[135:159]` holds *owned* tags only; deals `100000` vs `100001` have 0 differing floats at `blind_select`). | **Yes** (`SkipBlind` is legal, though reward `-1.0` opportunity cost vs beating the blind punishes skipping). | **Accidentally matches default ("never skip").** **0 skips** in 900 baseline games—not from evaluating tags, but because tags are invisible and skipping forfeits `+1.0` blind reward (`balatro_wrappers.py:214, 383`). | **No.** | `blinds.csv.gz` (900 games); `balatro_wrappers.py:214, 383` |
| **11** | **Shop, pack, and consumable sequencing (info, duplicate blocking, Fool)** | **Poor.** Critic cannot see `shop_actions` or pack contents (`shop_head.py:67-72`, `shop_view.py:4-6`); last-used Tarot/Planet for The Fool is not clearly exposed for planning. | **Partial.** Can sequence buys/packs/uses in shop, but `BuyAndUse` is deleted and `SellConsumable` = 0 in 900 games. | **No.** Uses non-targeting shop Tarots sparsely (36 Wheel of Fortune, 19 High Priestess, 12 Fool, 11 Temperance, 10 Hermit, 5 Judgement in 900 games) with no pack-before-buy, Egg-before-Clearance, or duplicate-blocking behavior. | **No.** `RR78` only runs *after* the network already clicked `NextRound`. | `events.csv.gz` (900 games); `shop_head.py:67-72` |
| **12** | **Dynamic copy-Joker repositioning (Blueprint / Brainstorm across phases)** | **Partial.** Sees Blueprint/Brainstorm in `shop_actions` (actor only), not embedded in critic or hand play (`shop_head.py:131-135`). | **Blocked.** Joker swaps are masked during blinds and shops (`balatro_wrappers.py:269-272`); `AO` only runs once at shop exit, never mid-blind. | **No.** Passes on **98.0% of Blueprint offers** (`1,579 / 1,611` in `shop26c` C2-O arm P, `failure_facts.txt:51`) and sells Blueprints bought by scripts (`Kk` vs `Kf` in `shop26` Stage B, `README.md:87`). | **Static shop-exit only (`AO`).** `AO` positions Blueprint/Brainstorm for main-stage Mult once at shop exit—never dynamically across blind select, pack opening, discard, farming hands, and round end. | `failure_facts.txt:51-52, 72-73`; `README.md:87`; `joker_order_rule.py:4-6` |
| **13** | **Score "just enough" & sandbag hands to farm scalers/seals (respecting $1/hand early)** | **Partial.** Sees hands/discards left and chips needed, but `gamma=0.99` hides multi-ante payoff of farming scalers/seals. | **Yes** for play/discard; **No** for moving xMult left of +Mult (reordering masked). | **No.** Neither sandbags scalers nor digs for Blue Seals (rarely owns Blue Seals anyway). | **Opposite (`LHF2`).** `LHF2` optimizes single-blind clear probability/score—it never sandbags to farm scaling Jokers or Blue Seals. | `lookahead_hand_rule.py:4-32`; `shop13c_s1/final.zip` (`gamma=0.99`) |
| **14** | **Spread rerolls across shops & pack cash floors / late Standard cutoffs** | **Yes** (sees cash, reroll price, ante). | **Yes.** | **Inverted.** Network barely rerolls (~0.45–0.56/visit in Antes 5–8 even with `$100–$155` cash, `failure_facts.txt:44-47`), leaving cash unspent rather than spreading rerolls. | **Partial (`RR78`).** `RR78` caps at 5 rerolls per visit above `$25` (7,632 rerolls in 900 games), actually *concentrating* up to 5 rolls in one shop exit rather than pacing across shops or buying packs. | `failure_facts.txt:37-47`; `events.csv.gz` (900 games); `replacement_rule.py:5-53` |
| **15** | **Gold Stake sticker discipline (Rentals / Eternals / Perishables)** | **N/A** (White Stake has no stickers). | **N/A.** | **N/A.** | **N/A.** | Target is Red Deck, White Stake (`AGENTS.md:8`). |

**The bottom line of Section 4:** The trained network plays only a tiny slice of Balatro—buys some Jokers and Buffoon Packs early, plays hand menus in Antes 1–3, then hoards `$100–$155` while doing **literally zero** Voucher buying, **zero** deck thinning, **zero** card enhancements (Gold/Glass/Steel), **zero** Blue Seal hunting, **zero** boss preparation, and **zero** Blueprint play. Every single late-game lever Dr. Spectred uses to turn 93% of Gold Stake runs (and ~100% of White Stake runs) into wins is either **invisible to the network, broken/truncated in the action space, invisible to the critic, or past PPO's 11-step credit horizon.**

---

## 5. How to Improve It

### What the Repository's Past Hand-Coded Shop Attempts Teach Us

Before listing changes, look closely at what `balatro_rl` already tried—and measured—with hand-coded expert shops (`README.md:61-95, 108-110`; `handoff.md:9-15`):

1. **Early hand-coded heuristics hit a ceiling quickly and often backfired:**
   - Shop `C` (immediate-score Joker valuation, entry 24) jumped `run07` from `7.76` to `11.21–11.74` blinds, **but** adding an expert `$25` interest reserve (`D`) **hurt by ~1 blind** (`10.24–10.58`), and adding forward-simulated economy valuation (`C2`, entry 25) **hurt by `-0.97` to `-1.29` blinds** because forward sim never discarded and mis-valued Delayed Gratification like an xMult Joker. Adding Arcana packs to `C` (`C3`, entry 38) gave **no gain** (`+0.18 ± 0.27`).
   - Meanwhile, the very first PPO shop run (`shop02`, entry 42) **beat Shop `C` by `+2.05 ± 0.44` blinds** (`13.06–13.60` vs `11.06–11.29`), discovering `$2.4/round` interest on its own.
2. **Bolting human shop habits onto a frozen network consistently failed or hurt:**
   - Forcing spending above `$25` (`AM`, shop05): `+0.03 ± 0.17`, wins *dropped* `8 → 4` (20% of forced moves were destructive Joker sales).
   - Banning decaying food Jokers late (`AF`, shop06): **HURT `-0.29 ± 0.10`** by breaking sell-then-buy pairs.
   - Encoding the owner's own shop habits—Planets + xMult buys + weak-Joker sells (`OH`/`OHAO`, shop14; `PAO`/`XAO`/`FAO`/`FSAO`, shop15; `OSAO`, shop16): **every single variant had a negative point estimate** (`-0.169` to `-0.023`; `-0.177 ± 0.125` on fresh deals in shop17).
   - Scripted Voucher buying (`AOV`, shop19): `-0.010 ± 0.088` (spent `$12.43`/game with zero gain).
   - Scripted Director's Cut boss rerolls (`DC`, Round 30): **STOPPED FOR HARM** (`-0.0357` pre-boss blinds, CI `[-0.0664, -0.0049]`).
3. **Even exact engine-scored shop rules (`R`/`RR`/`K`) fight a policy that doesn't understand them:**
   - The *only* shop scripts that helped frozen `shop13c` were `R`/`RR`/`RR78` (brute-force 32-hand simulation checking a `+15%` immediate score jump: `+0.340` in shop21, `+0.366` in shop25, `+0.049` in Round 27). Yet even those left win rate at **3.5%**, took 14+ hours to evaluate, and **the neural network actively undid them**: in shop17 the agent sold **30%** of rule-bought Jokers within 1 blind (`README.md:79`); in shop26 Stage B, forcing Blueprint buys *with* a sale ban (`KkAO2`) gained **`+0.832` blinds**, whereas letting the agent stay free to resell (`KfAO2`) collapsed to **`+0.131`** (`README.md:87`); and in Round 33 (`handoff.md:12`), `shop26c` copies sold **49.9%** of `R`'s score-checked buys!

**What this implies:** **Stop trying to hand-code Dr. Spectred's shop as test-time Python rules bolted onto frozen `shop13c`.** Balatro shop decisions are deeply coupled to the rest of the run (economy, deck state, hand plan, boss ahead, and what the policy will keep next shop). A test-time script that inserts a card into a blind, myopic 64×64 policy gets sabotaged a round later—and hand-coding full expert play in Python is both brittle and misses the project's actual goal (an RL agent that learns to win). Instead, **keep `AO` as the sole permanent scripted layer** (project rule), and put Dr. Spectred's insights into **fixing the observation space, fixing the action space, upgrading the network architecture, fixing RL credit assignment, and training fresh networks long enough to learn.**

---

### Ranked List of 9 Concrete Changes (Ranked by Expected Effect on Win Rate)

Every change below strictly obeys the project rules: **zero strategy terms in the reward**, and **`AO` remains active in every arm**.

#### 1. Fix the Broken Action Space (Variable-Length / Factored Shop & Pack Head, Restore `BuyAndUse` and `RerollBoss`, Support Hand Size > 8)
- **What to change:**
  1. Replace the fixed 32-row `shop_actions` cutoff (`scripts/shop_head.py:155-156`) with a **two-step factored or dynamic-length shop/pack head**: first pick the shop/pack item (`PickPackCard`, `BuyCard`, `BuyAndUse`, `UseConsumable`, `RedeemVoucher`, etc.), and if it targets playing cards in hand, score each hand card using its actual card embedding (so Death, Hanged Man, Justice, Chariot, Devil, Strength, and suit changers see *which* cards they target and never overflow row 32).
  2. Restore `ActionType.RerollBoss` (21) and `ActionType.BuyAndUse` (22) in `scripts/compat_env.py:57, 279-280` and `native/crates/balatro_native/src/table.rs:34, 144-145`.
  3. Extend `SlotHeadPolicy` (`scripts/slot_head.py:34, 67`) and `CARD_COMBO_BUDGET` (`compat_env.py:46`)—or use a per-card subset head—so hand size 9–12 (Paint Brush, Juggler, Troubadour, Turtle Bean) stays fully supported instead of disabling the hand head and randomly dropping combos.
  4. Support ordered card selection for Death/Hanging Chad (or bounded hand swaps) while keeping `AO` for Joker ordering.
- **Why:** Today the agent executes **0** Hanged Men, **0** Deaths, **0** Glass/Steel/Gold Tarots, **0** Boss Rerolls, and breaks whenever hand size exceeds 8. Unlocking these actions opens the single largest missing half of Balatro (deck building, Seals, Glass/Steel, Vouchers).
- **How to measure:** Unit tests confirming 0 truncated Arcana/Spectral actions on 1,000 deals and full support up to hand size 12; then measure **win rate** and **per-ante survival (Antes 5–8)** across **5+ fresh trained copies** on **1,000 fresh deals** (with `AO` on), alongside behavioral probes (Tarot/Deck-thinning/Voucher/Boss-reroll usage rates).
- **Rough cost:** ~3–5 days engineering in Python + Rust (`balatro_native` + policy heads); fast to verify with minimum tests.
- **Main risk:** Expanding the action space increases early exploration branching (especially targeting combinations), which can slow initial PPO convergence unless paired with factored targeting (item first, then card(s)) and Change #2/#5.

#### 2. Upgrade the Network to an Entity-Centric Actor-Critic (Shared Embeddings + Attention/Pooling for Both Actor and Critic; Remove Menu Dump from Trunk)
- **What to change:** Replace the legacy `[64, 64]` Tanh MLP (`ShopFreeExtractor` + `ScoredMenuPolicy`) with a modern entity-centric actor-critic (~256–384 hidden width, LayerNorm + SiLU/GELU):
  - Embed every Joker, Consumable, Shop Item, Pack Card, and Hand Card with a **shared** `key_emb` (16–32 dim) plus attribute MLP, then run a 1–2 layer Transformer or DeepSets attention pooler so **both actor and critic** see Joker synergies, Booster Pack contents, and shop offers.
  - Remove the 3,200 mostly-zero hand-menu floats from the main trunk (feed per-combo menu scores *only* into the hand-play head, not into the shared trunk/critic).
  - Give the critic pooled `shop_actions` and real pack-card features so it can accurately value economy, packs, and late-game scaling.
- **Why:** Right now 83.5% of parameters waste capacity reading 3,200 sparse menu floats into 64 neurons, and the critic is literally blind to shop offers, pack contents, and Joker identities (seeing only `id/299`). In actor-critic RL (PPO), a blind critic cannot assign accurate credit to shop decisions.
- **How to measure:** Compare fresh from-scratch runs (5 copies per arm, 20M steps, `AO` on) against a matched baseline on **win rate** and **Ante 5–8 survival** on 1,000 fresh deals, plus critic explained variance (`explained_variance` in TensorBoard) during shop and pack phases.
- **Rough cost:** ~2–4 days engineering; ~2–3× slower per forward pass than a 64×64 MLP, still easily fast enough on CPU (or Linux RTX 3050 GPU once batch size grows—benchmark CPU vs GPU cleanly first).
- **Main risk:** Larger networks can overfit or destabilize PPO if learning rate / batch size / normalization aren't tuned (mitigated by LayerNorm, orthogonal init, and Change #4).

#### 3. Ship `obs v3` (Strictly Public-Only): Fix All Major Information Blind Spots and Silent Observation Bugs
- **What to change:** Build a clean `obs v3` encoder (strictly public game state, zero hidden-deck leakage) that adds:
  1. **Upcoming Ante Boss Blind one-hot (all 28 bosses)** visible at `blind_select` and `shop`, plus **active Boss Blind one-hot** during `selecting_hand` (fixing `obs_compat.py:131-141`).
  2. **Offered Small and Big Blind Skip Tag one-hots** (24 tags each) at `blind_select`.
  3. **Public deck summary** (remaining draw pile + full deck): counts by Enhancement (Bonus, Mult, Wild, Glass, Steel, Stone, Gold, Lucky), Edition (Foil, Holo, Poly), and Seal (Gold, Red, Blue, Purple), plus total deck size.
  4. **Joker target state** (target suit/rank/hand-type for Mail-In Rebate, Castle, Ancient Joker, Idol, To Do List, Obelisk most-played gap, and current Fool last-used key).
  5. **Expanded entity caps:** `joker` 5 → 8+ (fixing 3,290/60,000 truncated Negative-joker games), `hand_card` 8 → 12+, `consumable` 2 → 4+.
  6. **Bug fixes:** Replace stale `DiscardsLeftMemo` (`discard.rs:39-64`, `rust_view.py:151-168`) with live `game.discards_left > 0`, and narrow Gate F zeroing (`public_view.py:312-377`) so face-up cards and known remaining-deck tallies stay visible under Wheel/House/Mark/Fish.
- **Why:** Dr. Spectred's Habits #3, #4, #5, #6, #8, #10, and #11 are physically impossible to learn when the agent cannot see upcoming bosses, active boss mechanics, skip tags, deck enhancements/seals, Joker #6+, or live discards.
- **How to measure:** Automated public-info & leakage checks (extending `shop09`'s honesty tests so zero hidden draw-order or face-down card info leaks), followed by 5-copy training runs evaluated on **win rate** and **Ante 5–8 survival** on 1,000 fresh deals (plus boss-specific survival rates on Leaf, Heart, Plant, Arm, Eye, Flint, Needle).
- **Rough cost:** ~3–4 days engineering in Rust (`balatro_native`) and Python wrappers.
- **Main risk:** Accidentally introducing a hidden-information leak (like `obs v1`'s L1–L7); mitigate by running `shop09`'s determinized public-view equivalence check before any training run.

#### 4. Fix PPO Credit Horizon (`gamma`, `gae_lambda`), Return Normalization, and Neutral Reward Pacing (Zero Strategy Terms)
- **What to change:**
  1. Increase `gamma` from `0.99` → **`0.998`** (or `0.997–0.999`) and `gae_lambda` from `0.95` → **`0.98`** (raising credit half-life from 11.3 steps to ~35–45+ steps so Ante 1–4 economy, Blue Seals, and Vouchers receive real Ante 6–8 credit).
  2. Add **PopArt** or **`VecNormalize` return/value normalization** (and observation clipping/scaling) so the critic smoothly handles both `+1` blind rewards and `+10/+25` terminal win rewards.
  3. **Without adding any strategy terms to the reward** (`AGENTS.md:122`), clean up two structural distortions in `RunWrapper` (`balatro_wrappers.py:214-219, 379-400`): remove the `-0.02` step tax on valid shop/pack actions (use a hard cap on actions per shop visit to prevent loops instead), and test shifting blind progress slightly toward **ante completion + higher terminal win reward** (so skipping a Small/Big Blind isn't penalized `-1.0` directly, and winning Ante 8 dominates farming Ante 4–5 blinds).
- **Why:** Right now PPO is mathematically myopic (11-step half-life) and actively pays `-0.02` every time it buys a card, opens a pack, uses a Tarot, or redeems a Voucher. Even a perfect network cannot learn multi-ante compounding when the math discounts Ante 8 wins to near-zero from Ante 2.
- **How to measure:** Ablate `gamma=0.998 / gae_lambda=0.98` + zero shop step tax + return normalization against default PPO settings across **5 copies per arm** on **1,000 fresh deals** (`AO` on), checking **win rate**, **Ante 5–8 clear rates**, and shop activity (Vouchers, Packs, Tarots, cash-at-Ante-8).
- **Rough cost:** ~1 day engineering; negligible runtime overhead.
- **Main risk:** Very high `gamma` (`>0.999`) increases gradient variance and can slow early learning; return normalization + larger rollout batches (`n_envs × n_steps = 8,192–16,384`, cleanly divisible by `batch_size`) keep variance under control.

#### 5. Train Fresh `obs v3` Networks From Scratch for 20M–50M+ Steps on Non-Repeating Deals (with `AO` in Training and Trainer Bugs Fixed)
- **What to change:**
  1. Fix `scripts/train_ppo_baseline.py` first: fail loudly if any training hyperparameter flag is ignored on `--init-from`/`--resume` (`train_ppo_baseline.py:888-896`); add `--reset-optimizer`; assert `(n_envs * n_steps) % batch_size == 0`; ensure every episode draws a **strictly disjoint, non-repeating deal seed** (`--deal-seed` + persistent counter).
  2. Retire the 6M-step Python-engine `obs v1` lineage (`shop13c`). Train fresh `obs v3` + entity-architecture networks **from scratch** for **20M–50M steps per copy** with **`AO` active inside training from step 0**, cosine/linear learning-rate decay (`3e-4 → 1e-5`), and **annealed entropy** (e.g., `ent_coef` `0.03 → 0.005`) so the agent explores Vouchers, Packs, Tarots, and Blueprint early instead of collapsing immediately into `shop01b`'s cash-hoarding local minimum.
- **Why:** Native Rust runs 1M steps in **~21 minutes** on the Mac (`README.md:75`). Training 30M steps takes only ~10–12 hours per copy (comparable to a *single* slow `LHF` evaluation!). Spending 20–50M steps from scratch with clean gradients and non-repeating deals is standard baseline scale for a complex card game—1M-step warm starts on a frozen 2026-10 lineage were never going to break out of a local optimum.
- **How to measure:** Learning curves every 5M steps on a held-out validation block (500 deals), then final **win rate** and **per-ante survival** across **5–10 fresh copies** on **1,000 fresh deals** (`AO` on, no `LHF`/`RR`).
- **Rough cost:** ~1 day trainer cleanup; ~10–15 Mac hours per 30M-step copy (so 5 copies = ~2–3 days wall time).
- **Main risk:** Cold-start PPO from scratch might take several million steps to learn basic Ante 1–3 hand play before exploring shops; mitigated by keeping the Rust scored-menu features inside the hand head and/or Change #6.

#### 6. Add a Mixed Late-Ante Start-State Curriculum (Generalized `shop13l`)
- **What to change:** Once a fresh `obs v3` model clears Ante 3 reliably (~5–10M steps), mix **30–50% late-start training episodes** drawn from the agent's own growing bank of recorded Ante 4–7 blind-select states (restored by exact replay, zero strategy reward terms, disjoint training deals—just like `shop13l`, `README.md:75`), refreshing the state bank every 5–10M steps as the policy improves.
- **Why:** Even on the cramped 64×64 `shop13c` network, `shop13l` **nearly tripled panel wins (8 → 21 in 900 games)** by giving PPO 4× denser gradient updates in Antes 5–8 instead of spending >60% of steps replaying already-solved Antes 1–3! Combined with `obs v3`, the entity critic, and `gamma=0.998`, this directly attacks the Ante 5–8 survival cliff.
- **How to measure:** Paired fresh-vs-curriculum comparison (5 copies each, 1,000 fresh deals from Ante 1, `AO` on) measuring **win rate** and **conditional clear rates in Antes 5, 6, 7, and 8** (plus verifying no regression in Antes 1–3).
- **Rough cost:** ~1–2 days to hook `shop13l`'s existing replay-bank machinery into the fresh `obs v3` trainer; <10% wall-time overhead.
- **Main risk:** Over-weighting late starts could cause forgetting of Ante 1–3 fundamentals or overfit to a stale state bank; keep ≥50% full Ante-1 starts and refresh the bank periodically from the latest checkpoint.

#### 7. Retire Test-Time Heuristic Stacking (`LHF`, `RR78`) on Frozen `shop13c`; Keep `AO` Alone and Use Broad Self-Play / Clean BC Warm-Start Only if Needed
- **What to change:**
  1. Freeze `shop13c + LHF2RR78AOa4` strictly as a historical benchmark (3.50% fresh win rate) and stop investing engineering or Mac weeks into adding new Python rules (`B1`, `DC`, `LD`, `RRL`, Round 32/33 rules) onto `shop13c`.
  2. Keep **`AO`** as the sole permanent scripted layer in both training and evaluation (and consider an upgraded `AO2` only after a clean AO2-vs-AO test per `AGENTS.md:111`).
  3. If cold-start PPO on the new action space (Change #1) struggles to discover Arcana Packs / Tarots / Vouchers in the first 5M steps, use a short **pre-PPO behavior-cloning warm-start** (never a mid-PPO brief switch-off teacher like `shop26c OT`, which suffered 20–40× forgetting after update 195, `failure_facts.txt:24-29`) or mild persistent KL regularization during early exploration, trained on broad trajectories covering packs, Tarots, and Vouchers.
- **Why:** The repository's own record (`OH`, `OSAO`, `AOV`, `DC`, `shop12t`, `shop18t`, `shop26c OT`, `Round 33`) proves that stacking local rules onto a frozen network hits a ~3.5% ceiling and causes 30–50% rule-undoing.
- **How to measure:** Direct comparison of the pure fresh `obs v3` network + `AO` (fast: ~1–2 s/game) against frozen `shop13c + LHF2RR78AOa4` (slow: ~73–115 s/game) on **win rate** and **Ante 5–8 survival** over 1,000 fresh deals.
- **Rough cost:** Negative cost—immediately frees ~100% of Mac and engineering time currently spent on slow script evaluations.
- **Main risk:** Short-term headline numbers may dip below 3.5% during early `obs v3` prototyping before surpassing it; accept temporary dips on the exploratory track (Change #8).

#### 8. Split the Experimental Protocol Into a Fast Exploratory RL Track and a Confirmatory Promotion Track Gated on `win_rate`
- **What to change:** Keep the project's admirable honesty rules (public-only obs, fixed fresh deal blocks, no cherry-picking, `AO` always on, clean close-outs), **but** separate two workflows:
  1. **Exploratory RL Track:** Short 1-page hypothesis, one shared reusable eval harness (no 500-line per-round checker scripts), 3–5 copies targeting large leaps (`+2–5` blinds or `+5–15%` win rate), zero multi-round councils for iterative architecture/hyperparameter tuning.
  2. **Confirmatory Promotion Track:** Reserved for promoting a new champion recipe or recording headline numbers—full pre-registration, 10–15 copies on an untouched fresh deal block, **gated primarily on `win_rate` (Ante 8 clear) and Ante 6–8 survival**, not `mean_blinds` alone.
- **Why:** In 18 days, the Rust campaign wrote 1,444 TSV rows, >10,385 lines of preregs, 259 advisor notes, and 94 single-round scripts (56,789 lines = 63% of `scripts/`) while making **zero** neural architecture improvements (`system_audit.md:158`). Worse, optimizing `mean_blinds` promoted `Round 29` (`+0.153` blinds, **`+0.0003` win rate**) while throwing away `shop13l` (**8 → 21 panel wins**). You cannot reach a 50% win rate one `+0.15`-blind micro-prereg at a time.
- **How to measure:** Track engineering velocity (architectural/RL hypotheses tested per week) and verify every promoted champion clears fresh held-out deals with tight Wilson 95% CIs on `win_rate`.
- **Rough cost:** Zero code cost—pure process simplification (requires owner approval to adjust `notes/campaign_protocol.md`).
- **Main risk:** Moving faster can let a subtle bug slip in if minimum tests are skipped; keep `notes/minimum_tests.md` and automated public-obs honesty checks mandatory on every run.

#### 9. Add Neural-Guided Decision-Time Search (Determinized Gumbel AlphaZero / MCTS) *After* the Fresh Network Clears ~15–25% Win Rate Alone
- **What to change:** Once Changes #1–#6 produce a genuinely strong entity-centric `obs v3` actor-critic (with an accurate value head across both blinds and shops), layer **lightweight determinized search** (e.g., Gumbel MuZero / AlphaZero with 16–32 simulations over public-information card draws) on top of the learned policy prior and value head—and optionally train the network via self-play search targets.
- **Why:** Dr. Spectred frequently calculates exact multi-step draw odds, sandbagging plans, and boss-counter lines. Hand-coded lookahead (`LHF`) only looks 2 hands ahead using a crude score heuristic and never improves the network; neural-guided search leverages the learned value network across both blinds and shops, and turns search compute into a *stronger* network rather than a brittle external crutch.
- **How to measure:** Compare neural-only (`obs v3 + AO`) vs. neural + Gumbel search on **win rate** and **Ante 5–8 survival** across 5 copies × 1,000 fresh deals, tracking worker-seconds per game.
- **Rough cost:** ~1–2 weeks engineering (only worth building *after* Changes #1–#6 succeed).
- **Main risk:** High complexity and slower training throughput if built too early on top of a weak value network—strictly sequence this last.

---

## 6. What Would Change My Mind, and What I Am Unsure About

### What Would Change My Mind
1. **If a fresh `obs v3` + entity-centric + fixed-action-space + `gamma=0.998` PPO run trained for 30M–50M steps from scratch still stalls below ~10% win rate (with zero Tarot/Voucher/Blue Seal adoption):** That would show pure on-policy PPO—even with full sight, full actions, and a long horizon—cannot discover sparse multi-ante deck-building combos (Blue Seals + Death + Hanged Man + economy scaling) by random exploration alone. In that case, I would upgrade **broad offline imitation / expert-trajectory pretraining** (or a scripted Red Deck White Stake expert teacher built specifically for *pre-PPO warm-start*, not test-time bolting) from an optional fallback to a top-3 requirement.
2. **If `obs v3` + `gamma=0.998` alone on the existing 64×64 MLP jumps win rate past 15–20%:** That would prove the bottleneck was primarily missing observations, broken actions, and short discount horizon rather than network capacity—meaning we could iterate much faster on a smaller network before scaling up to a Transformer.
3. **If `shop13l`-style late starts hurt Ante 1–3 economy setup on fresh `obs v3` runs:** Because Dr. Spectred emphasizes that Ante 4–6 losses stem from Ante 1–2 economy mistakes (`oIrrCu9WcS4` `[69:32]`), training heavily on late starts could theoretically teach the agent to rely on already-built boards rather than building Ante 1–2 economy. If paired ablation shows worse Ante 1–4 bankrolls or lower full-run win rate, drop late starts and rely purely on full-run training with high `gamma`.

### What I Am Genuinely Unsure About
- **How far pure model-free PPO can push Red Deck, White Stake win rate without search or imitation:** On White Stake (4× lower targets than Gold Stake, 4 discards on Red Deck, zero stickers), a well-structured `obs v3` entity-centric PPO agent with fixed actions and 30M–50M steps could plausibly reach **25–50%+ win rate** on its own—or it might plateau around **15–25%** because Balatro's shop has 150 Jokers, 22 Tarots, 12 Planets, and 32 Vouchers where rare multi-step synergies (like Egg + Temperance, or holding a Blue Seal + Death) are hard for model-free exploration to stumble onto consistently. We won't know until the broken action space, blind critic, and 11-step credit horizon are fixed.
- **Whether the Linux RTX 3050 GPU becomes faster once the network scales up:** `README.md:180` notes CPU beat GPU for the tiny 64×64 MLP; for a 256–384-wide entity Transformer with batched updates (`batch_size=2048–4096`), GPU training on the Linux box might suddenly unlock 2–4× faster updates—worth a 10-minute benchmark once Change #2 is built.
- **Exact hand-ordering representation for Death / Hanging Chad:** Allowing full `SwapHandLeft`/`SwapHandRight` adds action loops unless carefully capped; encoding **ordered selection** directly into the factored card-targeting head (e.g., for Death, pick target card 1 then target card 2; for `PlayHand`, optionally pick the leftmost card first when Hanging Chad or Glass is present) may be far cleaner than unmasking swap loops.
- **Whether the 50% Red Deck promotion bar requires mastering dynamic Blueprint/Brainstorm phase-swapping:** On Gold Stake, dynamic copy-Joker movement is huge; on White Stake (where targets are 4× smaller), solid economy + Blue Seals + deck thinning + balanced Chips/+Mult/xMult + `AO` static shop-exit ordering should already be more than enough to blow past 50% wins without mid-blind Joker dragging.

---

## 7. Verdict

Dr. Spectred's 468 videos prove that Balatro—and especially **Red Deck, White Stake** (4 discards, no stickers, 1/4 of Gold Stake's score targets)—is overwhelmingly a **long-horizon economy, scaling, and deck-building game** that is ~100% winnable with solid fundamentals, yet `balatro_rl`'s current 3.5% win-rate baseline is still stuck on a frozen, 64×64 neural network from November 14 that plays barely 0.8% wins on its own while hand-written scripts make 48% of its active decisions. The neural network is not failing because RL cannot learn Balatro; it is failing because the environment and architecture make Dr. Spectred's core winning habits literally unlearnable—Arcana packs truncate past row 32 (leaving **0** Hanged Men, **0** Deaths, **0** Glass/Steel/Gold cards in 900 games), `BuyAndUse` and `RerollBoss` are deleted, Vouchers are never redeemed (**0** in 60,000 games), upcoming bosses and skip tags are 100% invisible, the critic cannot see shop offers or pack cards, and PPO's 11-step credit half-life (`gamma=0.99`) cannot connect Ante 2 economy to Ante 8 wins—all compounded by a heavyweight process that spent weeks stacking brittle test-time scripts onto frozen weights instead of training a clean next-generation agent. Stop bolting scripts onto `shop13c` (keep only `AO`), fix the broken action space, entity-centric critic, public `obs v3`, and credit horizon in one clean `v3` reset, and train fresh networks from scratch for 20M–50M+ steps on non-repeating deals gated on **win rate**—that is the direct, honest path from 3.5% toward the 50% Red Deck bar.
