# Two-step Tarot targeting: the opportunity in A2's records (16 Dec 2026)

Question: how often does A2 meet a Tarot that targets hand cards, and what does it do with it? Both council reviews
asked for this count before any build (`advisor/v3_31_deepdive_council_opus.md`, `..._neon.md`).

Source: A2's V3_DEV evaluation, 3 copies x 1,000 deals (`jobs/v3a2/run/eval/v3_0_short_30M_dev/results.json`,
`ckpt/*.jsonl`, `summary.json`). Script: `count_opportunity.py` beside this note; full output: `count_output.txt`.
Read-only, no engine or model run. Labels: **measured** (counted from the record), **estimate** (computed from
engine weights), **inferred** (a reading of the numbers).

## Definitions

- **Targeting consumable.** One the player uses on chosen hand cards: the 15 Tarots with `max_highlighted` in
  jackdaw's center table (Magician, Empress, Hierophant, Lovers, Chariot, Justice, Strength, Hanged Man, Death, Devil,
  Tower, Star, Moon, Sun, World), and the Spectrals Talisman, Deja Vu, Trance, Medium, Cryptid and Aura.
- **Targeting opportunity.** A decision where the agent could apply one to hand cards. There are three sites:
  1. **Pack pick.** Picking a targeting Tarot from an Arcana pack (or Spectral from a Spectral pack) uses it at once
     on the chosen cards. Today this is one flat action per (card, target combo): 8 to 92 actions per Tarot on an
     8-card hand. This is where two-step targeting applies.
  2. **Held Tarot in hand play.** A Tarot kept in a consumable slot, used during a blind (or inside an Arcana pack).
     A2 scores these actions by table index, with no description of the target cards (`build_plan.md` section 6).
     Two-step targeting as first designed did not touch this site; the owner added it to arm T on 16 Dec
     (`build_plan.md`).
  3. **Shop Buy and Use.** Never a targeting use. jackdaw allows a targeting use only in the states SelectingHand,
     TarotPack, SpectralPack and PlanetPack (`jackdaw-core/src/consumables.rs` `can_use_consumeable_with`), and
     Buy and Use is legal only in the shop (`legal.rs` `shop_actions`). The 120 shop `UseConsumable` Tarot events
     are all non-targeting kinds (Hermit 29, Temperance 23, Wheel 20, Emperor 15, Fool 12, High Priestess 12,
     Judgement 9). The Buy and Use events carry no card key, so there is no per-kind split for them.

## Counts (measured unless labelled)

| | Total (3,000 games) | Per game |
|---|---:|---:|
| Arcana packs bought | 528 | 0.176 |
| Arcana packs from Charm tags (98, plus 4 copied by Double tags) | 102 | 0.034 |
| Spectral packs bought / from Ethereal tags | 89 / 33 | 0.030 / 0.011 |
| Targeting Tarot picks in Arcana packs | 475 | 0.158 |
| Non-targeting Tarot picks in Arcana packs | 259 | 0.086 |
| Arcana pack skipped with no pick | 37 | 0.012 |
| Targeting Spectral picks | 44 | 0.015 |
| Held targeting Tarot used in hand play / inside a pack | 78 / 7 | 0.026 / 0.002 |
| Held targeting Tarot **sold** | 228 | 0.076 |
| Targeting Tarot bought from the shop to hold | 18 | 0.006 |
| Shop Buy and Use, Tarot (never targeting) | 3,006 | 1.002 |

All targeting uses together: 475 + 44 + 85 = 604, about **one every five games**.

**Pack opening by kind.** Arcana, Celestial and Standard packs have the same booster weight in jackdaw (6.5 each;
`jackdaw-data/src/generated.rs`), and the shop draws 2 boosters per visit (`shop.rs` line 94). So they are offered
about equally often. A2 bought 13,291 Celestial, 528 Arcana and 371 Standard packs. Estimate: about 7 Arcana offers
per game (2 slots x 13.1 visits x 6.5/22.4 weight), so A2 opens about 1 in 40.

**Per copy.**

| Copy | Wins | Arcana bought | Arcana with a targeting pick | Targeting used in hand | Held targeting sold |
|---|---:|---:|---:|---:|---:|
| s1 | 133 | 108 | 93 | 19 | 104 |
| s2 | 149 | 32 | 78 | 18 | 78 |
| s3 | 126 | 388 | 245 | 41 | 46 |

("Arcana with a targeting pick" includes Charm-tag packs.) s3 opens 12 times as many Arcana packs as s2 and has the
fewest wins. Three copies cannot say whether that is cause, effect or chance.

**By ante.** Of 627 Arcana packs identified, 88 were in Antes 1-3 and 402 in Antes 6-8. Targeting uses in hand
play: 7 in Antes 1-3, 58 in Antes 6-8. Deck-building Tarots pay off over many later hands, so late use is worth less
(inferred).

**Per kind** (targeting kinds, picked from Arcana packs incl. tags / used in hand / sold): World 96/10/12,
Magician 79/0/27, Empress 69/2/27, Star 40/7/16, Hierophant 36/4/29, Chariot 32/3/7, Strength 23/1/11, Tower 20/5/14,
Sun 19/13/9, Death 16/7/13, Moon 14/7/13, Hanged Man 12/3/9, Devil 12/3/11, Justice 5/5/17, Lovers 2/8/13.
Full table in `count_output.txt`.

## Reading

- **Realized use is small.** About 0.2 targeting uses per game, mostly in Antes 6-8. Better targets on those alone
  cannot move the win rate much (inferred).
- **The latent opportunity is large.** A2 declines about 39 of 40 Arcana offers (estimate). Two-step targeting predicts
  exactly this pattern (the agent cannot learn what a Tarot is worth, so it avoids the packs), so low use does not by
  itself argue against a run.
- **But the avoidance may not be about targeting.** A2 ignores Standard packs just as much, and those hold no
  targeting choice. Inside the Arcana packs it does open, 65% of its picks are targeting Tarots, close to their 68%
  share of the Tarot pool (15 of 22), so it neither seeks nor avoids them there (inferred). Deck building in general
  may be what A2 has not learned.
- **Held Tarots are mostly sold.** Of 313 held targeting Tarots that A2 got rid of, 228 (73%) were sold and 85 used.
  This is the one measured "had it and declined it". Only 18 were bought; where the rest came from (Emperor, Purple
  Seal, Cartomancer and the like) is not in the record. This is site 2, which two-step targeting as first designed did not
  change.

## Gaps in the record

- Shop offers are not logged (`offer_log` False), so "offered and declined" in the shop is an estimate.
- Buy and Use events have no card key; the chosen Tarot targets are not logged.
- `summary.json` counts 254 Tarot `UseConsumable` actions; the event streams hold 228. The other 26 (18 games) were
  used at blind select or round end: jackdaw allows that (`legal.rs` lines 57, 83), and neither stream records those
  phases (`rust_scripted_shop.py` keeps shop and pack_opening, `rust_shop_panel.py` `HandEventWrapper` keeps
  selecting_hand). No targeting use is legal there, so none of the 26 is one. 4 sales are missing the same way.
- Skip-tag packs that follow each other have no event between them; the script splits them at a skip, a second
  pick or a change of pack kind, which reproduces the 2,232 pack tags (2,170 plus Double copies). 3 Charm packs
  skipped without a pick stay unidentified (99 of 102 found).
- A re-run with offer logging would give measured offer counts: an evaluation run (about 20-45 minutes on the Mac),
  so it needs the owner's approval and the night window.

## Review

Gemini 4 Neon reviewed the script (`advisor/two_step_tarot_count_review_neon.md`). Its two corrections, checked
against the data and applied: merged skip-tag packs (non-targeting Arcana picks 279 became 259; Charm packs 98 became
102), and the per-kind table now tallies non-targeting uses and sales. Its cause for the 26 missing uses checks out.

## Earlier counts reconciled

Astra's 528 Arcana openings, 254 Tarot uses, 3,006 Tarot Buy and Use, 734 Tarot pack picks and 78 in-hand uses
reproduce (`advisor/v3_31_plan_astra.md`). Neon's 228 sold reproduces; its "405 Arcana packs, 0.135 per game"
(`advisor/v3_31_deepdive_council_neon.md`) does not: 405 is copy s3's Arcana count with tags. Pooled, A2 bought
0.176 per game and got 0.034 more from tags.
