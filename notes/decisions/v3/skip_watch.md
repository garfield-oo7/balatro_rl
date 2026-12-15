# Skip watch: how often A2 skips blinds, for which tags, and what it gets (15 Dec 2026)

The owner asked for this on 15 Dec. Dr. Spectred (Balatro University) says skip tags are almost never worth it. The
owner does not want the reward or training changed now. The ask is to watch how many blinds the agent skips, and to
check whether late skips for a Polychrome tag are a bad trade when the agent already holds good jokers.

This is a read-only analysis of Ablation A2's evaluation: gamma 0.99, the v3 reward, 3 copies x 1,000 V3_DEV deals,
greedy, arm V3AO1. It used no game replay and no evaluation compute.

- Tool: `scripts/skip_watch.py` (this branch).
- Input: `jobs/v3a2/run/eval/v3_0_short_30M_dev/results.json`.
- Full output: [skip_watch/a2_v3_dev.txt](skip_watch/a2_v3_dev.txt).
- v3.0 comparison: the census replays on branch `origin/v3-skip-census` (`notes/decisions/v3/skip_census/`).
  The per-offered-tag table passes their `choices_s{1,2,3}.json` with `--census DIR`, after extracting them with
  `git show origin/v3-skip-census:notes/decisions/v3/skip_census/choices_sN.json`.

## Short answer

- **A2 skips a lot, and still skips late.** In Antes 5-8 it skips 37% of the Small blinds it reaches and 11% of the
  Big blinds. v3.0's census showed 21% and 9%.
- **An edition tag gives a free new joker, not an edition on a joker the agent already owns.** The Polychrome,
  Holographic and Foil tags each make the next editionless joker that appears in a shop free, with that edition
  (jackdaw `tags.rs`, `apply_tags_store_joker_modify` and `tag_edition`). With a full board, the agent must sell a
  joker to take it.
- **The board is full at 93% of late edition-tag skips.** The agent holds 5.3 jokers on average, 2.1 of them
  already editioned.
- **Polychrome skips are mostly used.** After 79% of late Polychrome skips the agent takes the free joker, most
  often by selling one first.
- **Foil skips are mostly wasted.** After 43% of late Foil skips the agent leaves the free joker in the shop.
- **The cost.** Each late skip gives up a cash-out (median $9 at a Small blind, $10 at a Big blind, in Antes 5-8)
  and one shop.
- **What the data cannot show.** Whether late skipping costs wins. Skips and game length are confounded, so only a
  paired evaluation can answer that (Decision 1 below).

## What an edition tag does in this engine

Skipping a Small or Big blind gives the tag shown on it, and the blind pays nothing: no blind reward, no cash for
unused hands, no interest, and no shop after it. The tags in question work like this in jackdaw:

- `apply_tags_store_joker_modify` (`tags.rs:273-290`): when a shop creates an editionless joker, a held Foil,
  Holographic or Polychrome tag gives that joker its edition and sets `couponed`, so its price is $0.
- The tag is used up whether or not the agent buys the joker.

So "skip for Polychrome" means "skip a blind to get one random shop joker for free, in Polychrome (x1.5 Mult)". With
a full board, that joker is only worth taking if it beats the joker the agent sells for it. The data confirm this
reading. Of the 753 free jokers taken after a late edition-tag skip:

- 684 are on the next blind's board marked `couponed: true`.
- 654 (87%) carry the skipped tag's edition.
- 30 carry another edition, from a second tag held at the same time.
- 69 had already left the board by the next blind.

## A2's skips

### Skip rate by ante and blind (skipped / reached, 3 copies pooled)

| Ante | Small | Big | v3.0 census Small | v3.0 census Big |
|---|---|---|---|---|
| 1 | 25% | 35% | 27% | 16% |
| 2 | 60% | 49% | 40% | 27% |
| 3 | 66% | 49% | 37% | 25% |
| 4 | 57% | 36% | 35% | 16% |
| 5 | 48% | 20% | 26% | 16% |
| 6 | 39% | 10% | 19% | 7% |
| 7 | 27% | 5% | 19% | 3% |
| 8 | 21% | 2% | 9% | 0% |

The two sources differ in size:

- A2 is 1,000 deals per copy.
- The v3.0 census replayed 150 deals per copy. On those same 150 deals, A2's rates are within 5 points of the
  1,000-deal figures.

Like v3.0, A2 skips less as the antes rise and rarely skips a Big blind after Ante 6. Its Small-blind rate in
Antes 5-8, however, is about twice v3.0's. The copies differ: s1 skips 27% of late Small blinds, s2 33%, s3 52%.

### Tags taken by ante band (share of the band's skips)

| Antes | Skips | Top tags |
|---|---|---|
| 1-2 | 4,962 | Polychrome 12%, Holographic 11%, Foil 10%, Investment 10%, Speed 7% |
| 3-4 | 5,868 | Buffoon 9%, Polychrome 8%, Holographic 7%, Meteor 7%, Foil 6% |
| 5-6 | 2,906 | Polychrome 11%, Foil 9%, Orbital 9%, Holographic 8%, Buffoon 8% |
| 7-8 | 778 | Polychrome 18%, Holographic 13%, Orbital 10%, Foil 9%, Negative 7% |

### Skip rate per offered tag

A2's evaluation records only the tags it took, not the ones it declined. A blind's tag depends only on the deal,
ante and slot. This file's 2,217 skips on the census deals all match the census tag at the same deal, ante and slot.
So the census replays supply the offered tag for A2's choices on those 150 deals. 212 choices had no known tag,
because the v3.0 replays never reached them.

| Tag | A2, all antes | A2, Antes 5-8 | v3.0, all antes | v3.0, Antes 5-8 |
|---|---|---|---|---|
| Polychrome | 82% | 65% (60/92) | 81% | 66% (57/86) |
| Holographic | 83% | 62% (51/82) | 72% | 40% (36/90) |
| Foil | 78% | 53% (53/100) | 72% | 42% (42/101) |
| Orbital | 86% | 80% (60/75) | 54% | 40% (31/78) |
| Negative | 54% | 37% (50/136) | 16% | 9% (12/133) |
| Investment | 53% | 25% (25/99) | 38% | 12% (11/95) |
| Rare | 21% | 9% | 3% | |
| Uncommon | 8% | 2% | 2% | |

Over Antes 5-8, A2 skips for Polychrome about as often as v3.0 did, but for Holographic, Foil, Orbital and Negative
far more often. The late-ante figures rest on 75-136 offers per tag, so each has a margin of roughly ±10 points.

### Late edition-tag skips (Antes 5-8)

There were 1,129 such skips (Polychrome 453, Holographic 346, Foil 330), 0.42 per game that reached Ante 5. Each
skip's board comes from the next played blind's `entry_board`. No shop opens between a skip and the next played
blind, so that board is the board at the skip. Six cases had a Buffoon or Ethereal skip in between, which can change
the board.

The shop column describes the shop where the tag fires: the one after the next blind the agent beats.

| | Polychrome | Holographic | Foil | All |
|---|---|---|---|---|
| Board full at the skip | 94% | 92% | 91% | 93% |
| Free joker taken, after selling a joker | 68% | 57% | 40% | 57% |
| Free joker taken, a slot was open | 11% | 9% | 9% | 10% |
| Free joker not taken (tag wasted) | 13% | 24% | 43% | 25% |
| Game ended before that shop | 8% | 10% | 8% | 8% |

- The pattern holds in all three copies. The board was full in 92-94% of these skips, and the free joker was not
  taken after 22-29%.
- 74% of the free jokers taken were still on the board at game end. The agent kept them, so it seems to value them.
  Whether each was better than the joker it replaced is not measured.

### Skips that cannot pay off

The agent made 233 skips at Ante 8. In 27 of them (9 per 1,000 games) the tag cannot do anything before the game
ends:

- 15 were Big-blind skips for a tag that needs a later shop or pays only money, and no shop follows the Ante 8 Big.
  These were Polychrome 6, Holographic 4, Speed 2, Garbage 1, Coupon 1 and Foil 1.
- 12 were Investment tags, which pay $25 after the last Boss.

These are clear mistakes, but rare.

### What a late skip gives up

At a beaten Small or Big blind in Antes 5-8, the median cash-out is $9 (Small, 4,732 blinds) and $10 (Big, 6,312
blinds). That is the blind reward, plus cash for unused hands, plus interest; a skip forfeits all of it. A skip also
loses one shop: two shop cards, two packs, the voucher, and the option to reroll. Spectred: "every time you see a
shop, that's a free reroll. That's $5 worth of value" (`3-dvZZfQyp4` [01:00], REPORT section 10). The skip also costs one round of growth for jokers that scale with each
hand played or each blind beaten.

## Comparison with REPORT.md section 10

Section 10 of `notes/decisions/v3/REPORT.md` (175 of 468 videos) says: avoid skips by default, and price each one
against the lost shop, cash and scaling. It names Uncommon, Rare and Negative tags as negative-EV even on White
Stake. Its only stated exceptions are an Ante 1 Investment tag and Orbital or stacked Anaglyph tags with a known
reward. It says nothing specific about edition tags.

| REPORT section 10 says | A2 does | Reading |
|---|---|---|
| Skip rarely | 4.84 skips per game; 37% of late Small blinds | Far more than the expert. This is the main gap. |
| Uncommon and Rare are bad | 8% and 21% of offers | Mostly agrees. |
| Negative is bad | 54% of offers, 37% late | Disagrees. The tag gives a free joker in Negative, which adds a joker slot. |
| Investment only in Ante 1 | 53% of offers, 25% late; 12 at Ante 8, where it cannot pay | Disagrees late. |
| Orbital with a known reward | 86% of offers | Orbital is an expert exception. Whether A2 sees which hand the tag levels was not checked. |
| Edition tags: no claim | 78-83% of offers; mostly late with a full board | No expert rule to compare. Judged on the data above. |

## Where the skipping looks costly, and where it looks fine

**Looks costly (inferred from the data, not tested):**

- **Late Foil and Holographic skips with a full board.** The agent gives up a cash-out and a shop, then leaves the
  free joker in the shop 43% (Foil) and 24% (Holographic) of the time. A wasted tag means the skip bought nothing.
  Foil (+50 Chips) is usually the weakest edition, and it is the tag the agent most often wastes.
- **The 27 Ante 8 skips whose tag cannot pay off.** Pure loss, but only 9 per 1,000 games.
- **Late Negative and Investment skips.** Both are more frequent than the expert would accept. This note does not
  measure their payoff.

**Looks fine, or at least deliberate:**

- **Late Polychrome skips, the owner's example.** The agent took the free Polychrome joker in 79% of the shops that
  followed, usually by selling a joker first. It kept most of those jokers to the end of the game. Whether each trade
  beat the sold joker plus the $9-10 and the lost shop is not measured.
- **Early skips (Antes 1-4).** These match the usual advice that tags help most early, but the rate (up to 66% of
  Small blinds at Ante 3) is still far above the expert's.

## What can and cannot be concluded

- **Can.** These are measured counts: how often A2 skips, for which tags, the board it holds, and whether it uses
  the edition tags. They are consistent across the three copies.
- **Cannot: whether skipping helps or hurts the win rate.** Games that reached Ante 5 and made at least one late
  edition-tag skip won 22% (199/906), against 12% (209/1,751) for those that made none. This is descriptive only, for
  two reasons:
  - Longer games have more blinds to skip.
  - The agent may skip when its board is already strong.

  The same holds for the readout's "3+ skips win 15.4%".
- **Cannot: whether a skip was the right call in that state.** The value of the lost shop and of each joker trade is
  not measured.
- **The paired test.** The one direct test plays the same copies on the same deals with late skips switched off, and
  compares win rates game by game (Decision 1).

## Watching skips in later runs

This is light and needs no new evaluation fields:

1. `summary.json` from every `v3_eval` run already gives skips per game, per-tag counts and the win rate by skip
   count, per copy.
2. After each V3_DEV evaluation, run `python scripts/skip_watch.py <eval>/results.json`. It reads only, takes a few
   seconds on A2's 268 MB file, and needs no replay. Copy its key lines into a row of the table below. If `results.json` was finalized,
   pass the `.gz`.
3. Flag a run to the owner if any of these holds:
   - the late Small-blind skip rate rises above A2's 37%;
   - the share of late edition tags not taken rises above A2's 25%;
   - Ante 8 skips that cannot pay off rise above about 10 per 1,000 games.

| Run | Games | Skips per game | Late Small / Big skip rate (Antes 5-8) | Late edition-tag skips per game reaching Ante 5 | Board full at those | Free joker not taken | Ante 8 skips that cannot pay off |
|---|---|---|---|---|---|---|---|
| v3.0 (census replays, 150 deals per copy) | 450 | 2.72 (evaluation) | 21% / 9% | not recorded | not recorded | not recorded | not recorded |
| A2 (V3_DEV, 1,000 deals per copy) | 3,000 | 4.84 | 37% / 11% | 0.42 | 93% | 25% | 27 (9 per 1,000) |

## Proposals for the owner

Nothing here changes the reward or training.

1. **A paired "no late skips" evaluation (needs approval: evaluation compute).**
   - What: play the same copies on the same 1,000 V3_DEV deals each, with SkipBlind masked in Antes 5-8, and pair
     the win rate game by game against the normal evaluation.
   - Cost: a small evaluator flag (a few lines and one test), and about 15 minutes of the night window for 3,000
     games.
   - What it answers: whether this policy's late skipping costs wins.
   - What it is not: a change to what the agent does in play.
   - Recommendation: run it once on v3.1's final copies, the night of v3.1's own evaluation, not on A2 now. v3.1 uses
     A2's gamma and lambda, so it should skip in a similar way, and it is the recipe that matters next.
2. **Add the watch row to v3.1's readout.** Ask the v3.1 thread to run `scripts/skip_watch.py` after its evaluation
   and add a row to the table above. This costs nothing.
