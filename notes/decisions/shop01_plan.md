# shop01 plan: teacher first, then the clone (1 Nov 2026, for the owner's approval)

Written by the shop01 thread from the gathered facts (`shop01_facts.md`, sections 1-13) and two Fable advisor notes:
`advisor/shop01_plan.md` (the clone's design) and `advisor/shop_direction_after_c_horizon.md` (the order). The owner
chose the order on 1 Nov ("ok that works, point taken for everything"): a deck-modification pre-check, then a C3 v1
teacher panel, then shop01 clones whichever teacher wins. Nothing below is built until the owner approves this plan.
Simulator: Python jackdaw 42404f6; comparisons only with `data/jackdaw_42404f6/` rows; total workers 6; strategy ideas
enter as teachers, features or baselines, never as reward terms.

## The aim, in one paragraph
No agent has won a game with its own shop. With shop C every hand player wins about 1% of games, and those wins fall
on the same 5 of the 300 panel seeds (facts section 13). shop01 puts the shop into the network, so the agent plays
whole runs with no script. A clone can only reach its teacher, so the teacher is chosen first: C as it is, or C3 v1,
which also builds the deck (the owner's idea). A teacher that wins new seeds is the only route on the table that moves
the win rate before PPO on the shop (shop02).

## Stage 0: deck-option pre-check (minutes of CPU; gate for stage 1)
- **Question.** Under C's own before/after test (32 sampled hands from the card pool), are deck changes ever worth
  their price?
- **How.** `scripts/deck_precheck.py`: 30 pilot seeds (offset 200000, never panel), ft01_s1@1M hand play + C acting as
  usual. At every shop and pack decision, without acting on it, value every deck option on offer: each Tarot in the shop,
  and each card of every Arcana and Standard pack on offer (contents generated on a copied state, never by opening the
  real pack). Value = mean gain in best-hand score over the 32 hands / next boss target, the same units as C's joker
  value; per dollar against `buy_bar` 0.01 and beside the best joker offer on the same board. Tarot effects run through
  jackdaw's own handler on copies (`ConsumableResult.enhance`, `.destroy`), applied to a copied pool. Pool size changes
  (The Hanged Man removes, a Standard card adds) use paired draws: removal keeps each permutation and takes the first
  surviving indices; addition inserts the new index at a random position in each permutation. For targeting Tarots the
  targets are chosen by a cheap pre-sort (enhance the highest-nominal cards, remove the lowest), at most 4 candidates.
- **Not counted by this test** (stated in the write-up): Blue Seal's Planet, Gold card dollars, Lucky's $20, anything
  at round end or in money (stage 1 values score only).
- **Peeking.** Generating a pack's contents on a copied state reveals the real pack. That is acceptable here because
  stage 0 only logs and never acts; C3 (stage 1) must value unopened packs from the pool, as C does for Buffoon packs,
  so the gate number and C3's real decisions are not the same quantity, and the write-up says so.
- **Gate.** If the 90th percentile of deck-option value per dollar is below `buy_bar`, stop: shop01 clones C (stage 2
  with teacher C). Otherwise go to stage 1. A stop means "C's one-hand test, with ft01's hand play, finds no value in
  deck changes", not "deck building does not help": the test cannot see the X-mult jokers a deck change unlocks (Steel
  Joker, Glass Joker, Lucky Cat, Stone Joker enter the shop only once the deck holds the enhancement), and ft01's hand
  play never trained on an enhanced deck. The note on the result says this.
- **Cost.** About half a day of tooling (with a test that the copied-state valuation leaves the live game untouched,
  game objects and random-number state both, `score_guard`), under 10 minutes of box time.

## Stage 1: the C3 v1 teacher against C (own short pre-registration, frozen by a fresh advisor)
- **C3 v1 = C plus three additions, everything else identical:** (1) open an Arcana or Standard pack when its expected
  best pick, valued from the pool as C values Buffoon packs, clears the bar; inside it, pick the Tarot with its target
  or the Standard card with the best before/after value; (2) buy a Tarot that needs no target from the shop if it clears
  the bar (targeting Tarots stay unbought in the shop: no hand there, masked); (3) the before/after deck valuation of
  stage 0. Left out on purpose: fading/growing joker corrections (C2s measured no difference), money reserves and
  economy terms (each about a blind worse, entries 24-25).
- **Checks before any panel:** with the three additions switched off, C3 reproduces arm C game for game on the
  recorded `ft01_s1@1M+shopC` row (300 of 300); `score_guard` on in the tests; any new threshold set by firing rate on
  the 30 pilot seeds (offset 200000), never on panel seeds.
- **Panel.** `ft01_s1@1M + C3`, 300 seeds, greedy, paired per seed against the recorded `ft01_s1@1M+shopC` row
  (11.06 blinds, wins on seeds 100079, 100230, 100276, 100279).
- **Primary (blinds).** C3 minus C at least +0.5 blinds with the paired 95% CI above zero.
- **Wins readout, its own bar.** Seeds won by C3 that C lost, and seeds C won that C3 lost, listed by seed. About 5 new
  seeds with none lost is what the panel can detect (sign test, 0.5^5 = 0.03). Every seed any C arm ever won is listed
  beside it.
- **Mechanism readouts, each with its prediction:** Tarot or Standard buys/picks per game above 0.5; gated jokers
  (Steel Joker, Glass Joker, Lucky Cat, Stone Joker) offered in more than 10% of games and bought at least once;
  enhanced cards in the deck at death, mean 2 or more; money entering Ante 1-4 shops within $2 of C's ($8-13); jokers
  held at death within 0.5 of C's; deck size and X-mult jokers at death; how often the hand player holds a Steel card
  rather than playing it (Steel pays only while held; ft01 never trained on Steel cards).
- **Confirmation.** If seed 1 meets the primary, the same panel with ft01_s2@1M and ft01_s3@1M (about 40 min) before
  shop01 commits to C3 (recipes are judged across copies). If seed 1 does not, no further panels.
- **Decision rule.** Primary met on seed 1 and the confirmation's copies-mean CI above zero: shop01's teacher is C3 and
  the ceiling rows are `ft01_sK@1M + C3`. Otherwise the teacher is C. A wins bar met without the blinds bar goes to a
  fresh advisor. A tie has the same limited meaning as a stage-0 stop: this teacher with this hand player, not deck
  building in general. Either way the panel is written up as a notebook entry with the seed table.
- **Cost.** 1-2 days of tooling (a new arm in `scripted_shop.py`, tests first); C3's valuation is guessed at C2s's cost
  (0.79 s per decision, 22 s per game; estimate, not measured), so the pilot is minutes and each 300-game panel about
  20 minutes at 6 workers.

## Stage 2: shop01, the network clones the winning teacher
Design from `advisor/shop01_plan.md` sections B-C, with the corrections logged since (campaign log, 1 Nov).
- **Starting weights:** ft01_sK@1M, K = 1, 2, 3, everything frozen except a new per-action shop head that replaces the
  logits in the shop and pack phases only. Hand play is then unchanged exactly, checked for free: `shop01_sK + teacher`
  must replay `ft01_sK@1M + teacher` game for game.
- **Observation added by our wrapper:** a per-action description of every shop and pack action (type, cost, the target
  item's features, a learned embedding of the item's identity), with pack jokers visible (encoded as jokers, not as
  face-down cards). If the teacher is C3, also: card-target scoring for Tarot picks in Arcana packs (slot-head style,
  up to about 200 actions per pack, not 32) and a deck-wide count of enhanced and sealed cards.
- **Labels:** three fixed DAgger rounds (the teacher labels the states the student reaches; primer section 4.4): round 0
  with the teacher acting in the shop (3,000 games), round 1 with the student acting half the time (1,500), round 2
  with the student acting alone (1,500). Label games on their own seed prefix, never panel seeds. One shared data set,
  recorded with ft01_s1's hand play. Collection about 2.5 h with C (measured speed); with C3 about 6 h (estimate: 6,000 games at C2s's 22 s per game on 6
  workers).
- **Primary verdict:** per panel seed, `shop01_sK` (own shop) minus `ft01_sK@1M + teacher`. REACHES THE TEACHER if
  every seed's mean is above -1.0 and the copies-mean CI is entirely above -1.0; FAILS if the copies-mean CI is entirely
  below -1.0; otherwise no measured reading.
- **Wins headline:** panel seeds won with the agent's own shop, per copy, listed by seed and paired against the
  teacher's row (not pooled per-game intervals: copies re-win the same seeds, facts section 13).
- **Gates, enforced by the pipeline script itself:** G0 after round 0, held-out agreement on the hard decisions (buys,
  sells, packs, picks) below 0.40 stops the pipeline; G1 seed 1's own-shop panel below 8.0 blinds stops seeds 2 and 3
  (every from-scratch PPO shop scored at most 7.87); G2 any game where `shop01_s1 + teacher` differs from
  `ft01_s1@1M + teacher` stops it. A fired gate writes a file and nothing later runs until an amendment row.
- **Fallback (built only if G0 or G1 fires):** the teacher's own item values added to each action row (shop01v).
- **Readouts:** agreement per decision type; own-shop decision mix per game against the teacher's; deaths by ante;
  the fading-joker share of buys (Popcorn and Ice Cream) against the teacher's; dead ends and table-cap overflows 0.
- **Cost:** 2-3 days of tooling (part built during stages 0-1), then about 7-10 h of box time with C, about 11-14 h with C3 (estimate).

## What gets built while the teacher is chosen
Teacher-independent shop01 parts, test-first: `train_bc.py` flags (start from existing weights, train only the shop
head, loss on shop and pack rows only), registration in `scripted_shop.py` / `reevaluate.py`, the pipeline script with
self-enforcing gates, and the shop head with its action count as a parameter. Held until the teacher is chosen: the
per-action observation (its size follows the teacher) and the label recorder.

## Schedule (tooling times guessed; box times measured for C, estimated for C3 from C2s's cost)
| Step | Agent time | Box time |
|---|---|---|
| Stage 0 pre-check | half a day | under 10 min |
| Stage 1 C3 v1 arm, tests, pilot, pre-registration frozen by a fresh advisor | 1-2 days | about 20 min (seed 1), 40 min more to confirm (estimates) |
| shop01 teacher-independent tooling (in parallel with stages 0-1) | 1-2 days | none |
| shop01 teacher-dependent tooling, pre-registration frozen by a fresh advisor | 1 day (C) to 2 days (C3) | none |
| shop01 run: labels, cloning, panels, readouts | - | about 7-10 h (C), 11-14 h (C3, estimate) |

The heartbeat (a scheduled check-in that wakes this thread) is armed before the first long unit. An advisor round
follows every finished panel and run (protocol step 6).

## What is deferred, and why
Tarots bought in the shop that need card targets (they would need the teacher to act during hand play), the run-long
horizon for growing jokers, money rules, Blue Seal and Gold valuation: each is a separate change with its own risk,
added one at a time after this teacher question is answered (entry 26's lesson). The Rust port and upstream filing stay
deferred (owner, 1 Nov).
