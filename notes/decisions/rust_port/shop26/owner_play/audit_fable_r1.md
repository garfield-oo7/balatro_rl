# Owner-play audit for shop26: what BalatroLLM (Luna) recorded about how the owner plays, and what RL training can take from it

Auditor: Fable 5.2 (one of two independent auditors; the other is GPT-6.2-Sol). 19 Nov 2026. Read-only in both Luna
repositories; no games, training or builds. I did not read the other auditor's file.

**Sources.** `LN` = `/home/lostcase/personal_projects/luna-notes`, `BL` = `/home/lostcase/personal_projects/balatrollm-pass8`
(the newest harness, commit 2f09ce9; the plain `balatrollm` folder has no Luna pass code, its last commit is 21 Oct
2026, and I only listed it), `RL` = this worktree.
The owner's own games are five recorded wins (Red Deck, White Stake), logged frame by frame in `LN/video*/log_{a,b,c}.md`.
I call them **v1-v5**; the notes name them by game seed, which I do not repeat. The file the brief calls the "owner dump"
is a Luna trace on one of the owner's seeds, not his play.

**Three kinds of evidence, kept apart below.** *Observed* = seen in a video log (the logs mark some joker names
"inferred" from the card art; I keep that mark). *Stated* = the owner's dictated answers; `LN/answers.md` is the
project's reading of noisy dictation, so quotes are the reading unless marked verbatim there. *Measured* = a paired
comparison in Luna's passes or an RL result.

---

## A. How the owner plays

### A1. Copy jokers (Blueprint, Brainstorm): buying, keeping, ordering
- **Observed: he bought Brainstorm in 2 of his 5 wins, and no Blueprint in any.** v4: Ante 2 Big Blind shop, $55, one
  free slot, $10 (`LN/video4/log_a.md:53-54`). v2: Ante 6, after one reroll (`LN/video2/log_c.md:36-40`, name inferred
  from art and confirmed by the score arithmetic at `:16`). v1, v3 and v5 won without a copy joker (`LN/synthesis.md:7-13`).
- **Observed: a full board does not stop the buy. He sells a weak joker in the same shop visit.** v2: "Sold the jester
  for about $3 ... and bought Brainstorm for $10", and he chose it over the cheaper Space Joker (`LN/video2/log_c.md:38`,
  `:155`). The same sell-then-buy move for other strong jokers: Egg sold to fit Baseball Card, "a planned sell->buy
  sequence" (`LN/video5/log_b.md:30`, `:111`); Rocket sold for Space Joker, Abstract sold for Mime (`LN/video4/log_b.md:62-67`).
- **Stated (Blueprint): buy it, and sell the economy joker to fit it.** Scenario S4: Ante 4, board Baron + Mime + Shoot
  the Moon + Golden Joker + Joker (full), $42, shop Blueprint $10 and Hanging Chad $4. "Buy Blueprint, not Hanging Chad
  ... Blueprint copies Baron" (`LN/answers.md:92`). Which joker goes: "Sell Golden Joker, not the plain Joker"
  (`LN/answers.md:99`). Rule taken there: with full slots and money above the interest cap, the economy joker is sold
  first, "because at that point score matters more than $4 a round". In the RL notes: Blueprint is "one of the most
  powerful cards in the game, if not the most powerful" (`RL/notes/design_ideas.md:111`).
- **Observed: he prepares the copy target before buying.** v2 at 10:12 moved Mail-In Rebate to the leftmost slot, then
  at 10:18 bought Brainstorm (`LN/video2/log_c.md:37-38`).
- **Observed: once he holds a copier he reorders many times per blind.** Before a discard, the money joker (Mail-In
  Rebate) goes leftmost so Brainstorm doubles the payout ($10 per discarded card of the rank); before the scoring hand,
  the scoring joker goes leftmost: Baron (v4), Spare Trousers (v2), Space Joker (v4)
  (`LN/video4/log_a.md:61-64`, `:136`; `LN/video4/log_b.md:123`; `LN/video4/log_c.md:108`; `LN/video2/log_c.md:88-93`, `:142-144`).
  When he forgot, the hand lost one x1.5 (`LN/video4/log_a.md:95`). Also on record in `RL/notes/design_ideas.md:121-126`.
- **Observed copy targets: Mail-In Rebate (money), Baron (xMult per King held), Space Joker (levels the hand), Spare
  Trousers (growing +Mult).** Never "the biggest xMult by default": the target is the joker that defines the run.
- **Never observed: selling a copy joker.** v2 and v4 both end with Brainstorm on the board (`LN/video2/log_c.md:129`,
  `LN/video4/log_c.md:105`).

### A2. Joker order in general
- **Observed, Ante 1:** in v3 he reordered "Card Sharp, Misprint -> Misprint, Card Sharp (the +Mult joker now comes
  before the xMult joker)" seconds after buying them (`LN/video3/log_a.md:13`). Order is live from the first shop.
- **Stated:** chips and +Mult first, then xMult; a Polychrome xMult first among xMults; copier placement takes priority
  (`RL/notes/decisions/design_ideas.md`, round 8).
- **Observed:** he drags a joker to the far right just before selling it (`LN/video/log_b.md:73`), and orders the
  *played cards* too: an even 10 first so Hanging Chad's retriggers hit Even Steven (`LN/video5/log_a.md:109`).

### A3. How he values jokers (stated unless marked)
- **The jokers choose the hand, not the other way round.** "The jokers decide" (`LN/answers.md:7`); commit when a joker
  requires a hand type (Trousers -> Two Pair at round 2, Card Sharp -> repeated Pair at round 3, Baron -> small Pair
  with Kings held) (`LN/owner_audit_hands_money.md:266-276`, observed).
- **Flat +Mult is an Ante 1 patch.** A plain Joker or Jolly "has very little value past Ante 1"; buy one only "in a
  real bind" (`LN/answers.md:37`). Suit +Mult jokers only in Antes 1-2, "horrendous jokers" (`:64`).
- **Growing jokers are valued by where they will be.** Trousers "starts +0 but expect ~2 Two Pairs a round";
  Constellation "starts X1 but reaches X1.7-1.8 and keeps going" (`LN/answers.md:61`). Supernova: "very good ...
  especially if you pick it up early" (`:132-133`). Square: buy early, never sell a grown one (`:23`).
- **Fading jokers are short patches.** Popcorn only when +Mult is missing now (`LN/answers.md:67`); "Ice Cream keeps
  melting" (`:136`). He passed Popcorn at $42 with three free slots because Trousers and Castle already covered Mult
  and Chips (`:33`).
- **Do not double up.** "Pass a joker that only adds what the build already has enough of" (`LN/answers.md:34`); "we
  don't need multiple Chips sources, one is generally good enough" (`:136`).
- **xMult: start looking by Ante 3-4, not urgent while blinds are comfortable** (`LN/answers.md:59`, `:86`). "An
  excellent joker (Constellation, Steel Joker, ...) found -> buy it and replace another" (`:86`). When short of score,
  the growing xMult replaces the weakest joker, "never the main source of Mult or Chips" (`:81`). A cheap xMult as
  insurance (Cavendish, `:91`). Gros Michel is worth taking because it unlocks Cavendish (`:115`).
- **Not every xMult.** Loyalty Card: "never take it: F tier" (`LN/answers.md:27`). The Idol: "don't treat it as an
  xMult source" (`:121`). Blackboard: "a difficult joker to play with" (`:146`). Against a fixed 20% swap margin,
  because "a joker may not be 20% better yet synergise with others" (`:64`).
- **Economy jokers fill a spare slot** unless they fight the build (Faceless against face-card jokers) (`LN/answers.md:60`),
  and are the first to go for a strong scoring joker once money is healthy (`:99`). Observed: Golden for Rocket, Rocket
  for Space Joker at $63 (`LN/video4/log_b.md:62`, `:127`).
- **Empty slots are fine early.** Observed: median 2 jokers at the end of Ante 1, 4 at Ante 2, full by Ante 4; about 41
  affordable jokers passed with a free slot (`LN/owner_audit_hands_money.md:389-399`, `:433`). Stated: the "fill all 5
  slots" rule "is causing more harm than good" (`LN/answers.md:59`).
- **Pairs he keeps or avoids:** Hanging Chad + Photograph, Baron + Mime (keep); Hack + Faceless "don't mix" (`LN/answers.md:139`).

### A4. How he reads a shop and a board (what he checks, in what order)
1. **The boss on entering an ante**, and whether the build has a counter (`LN/answers.md:17`, `:119`). A working combo
   is not sold before the boss without a replacement.
2. **Is the build enough for the next blind?** One blind ahead only: "take it one round at a time" (`LN/answers.md:117`).
   He judges by what the jokers will do, not only by hands left: "comfortable is judged by the jokers' potential"
   (`:91`); observed signal: 2+ hands spare -> save, 0-1 spare -> spend on score (`LN/owner_audit_hands_money.md:841-842`).
3. **Money against the interest steps.** He counts the interest a buy costs: Fortune Teller at $6 "would also affect my
   interest cap" (`LN/owner_audit_hands_money.md:242`); Hanging Chad at $4 passed because it "would have cost $1 of
   interest" (`LN/answers.md:44`).
4. **First shop: the Buffoon pack first, "every time"** (`LN/answers.md:56`, `:85`; observed 5 of 5,
   `LN/owner_audit_hands_money.md:460`).
5. **What each joker would do on this board:** the numbers he computes are expected growth (A3), averages (Misprint
   about +8 to +10, Bloodstone half the hearts, `LN/answers.md:25`), and score comparisons that include joker
   interactions such as Card Sharp's X3 on a repeated hand (`:8`).
6. **Small checks every round:** hovers Mail-In Rebate to read the new rank (9 times in 5 minutes,
   `LN/video4/log_a.md:126`); opens Run Info for hand levels (`LN/video3/log_c.md:60`).
- He asked for concrete scenarios rather than thresholds (`LN/answers.md:66`): his rules are conditional on the board.

### A5. Economy, rerolls, vouchers
- $25 is "a soft guide, not a hard rule"; go below it "when the money comes back" or "for good jokers"
  (`LN/answers.md:11`). Observed exits: median $26.5 at Ante 3, $27 at Ante 4, $34 at Ante 5, $41.5 at Ante 6; never
  below $12 after Ante 1 (`LN/owner_audit_hands_money.md:278-291`).
- Rerolls: none in Ante 1; with spare money above the cap from Ante 3-4; totals 6, 13, 10, 48 and 45 per run
  (`LN/owner_audit_hands_money.md:308-321`). Late rerolls hunt Tarots, Planets and Spectral packs, not only jokers (`:244`).
- Vouchers: Overstock is the favourite, bought even at an interest cost (`LN/answers.md:35`, `:87`); Reroll Surplus
  with spare money; Director's Cut as boss insurance; never Hieroglyph; Magic Trick only with Hologram (`:18`, `:32`).

### A6. Hands, discards, bosses, packs, planets
- Round 1: burn discards to dig for a Straight (5 of 5 runs, `LN/owner_audit_hands_money.md:325`). Until a joker
  defines the run, play the best hand dealt; Pair was 4 of 41 early hands outside v3 (`:262`).
- One hand levelled hard: Pair level 20-21, Four of a Kind level 12+ (`LN/synthesis.md:16`, `LN/video3/log_c.md:60`).
  Planet-less forum advice is "wrong and must be ignored" (`LN/community_strategies.md:23`). After committing, off-hand
  planets only with Constellation or Satellite (`LN/answers.md:70`).
- Discards: no fixed reserve; dig only when digging beats playing (`LN/answers.md:247`, `:253`). Held cards matter
  (Kings for Baron, Blue Seals, Gold cards) (`:9`). Junk hands as extra discards or for money (`:16`).
- Bosses: reroll with Director's Cut or Retcon once, mainly Violet Vessel, The Wall, The Needle, The Plant with a
  face-card build (`LN/answers.md:104`, `:108`). Never skip a blind except for an Investment Tag in Ante 1 (`:15`).
- Packs: always look at Buffoon packs (`LN/answers.md:85`); always open Spectral packs, Immolate first (`:21`);
  Hanged Man over money Tarots (`:14`); with Constellation always take a planet (`:19`); with Hologram every Standard
  pack (`:135`); with Vampire feed it enhancement Tarots (`:122`).

---

## B. What BalatroLLM built from it, and what was measured

### B1. Built (asserted to help unless B2 says measured)
| Piece | What it does | Where |
|---|---|---|
| Joker tags and tiers | Blueprint and Brainstorm tagged xMult, tier A early and S late; flat jokers downgraded; Idol "generally avoid" | `BL/src/balatrollm/knowledge.py:294-315` |
| `joker_order` | Chips, +Mult, scaling, xMult; **the copy target is the hand-defining joker (for example Baron), else the strongest xMult**; Blueprint left of it, Brainstorm's target leftmost | `BL/src/balatrollm/analysis.py:4782-4840` (rule from S4, `LN/plan4.md:46`) |
| `discard_phase_order` | The owner's in-blind switch: copier onto the joker a discard pays, then back before the play | `analysis.py:4726-4779`, `BL/src/balatrollm/bot.py:1084-1100` |
| `shop_impact` (SCORE) | Value of each offered joker = sampled per-hand score with it minus without it, on the board in its best order; growing and fading jokers also shown "in 3 rounds"; what each held joker adds; WEAKEST; the best sell-one, buy-one swap | `analysis.py:5841-5969`, `grown` at `:5519-5570` |
| `swap_plan`, `_carry` | Buying at a full board is one action: the harness sells the joker whose swap gains most; hand-defining, growing and synergy jokers are never sold; economy jokers sellable once money is at $25. Part of the advice bundle that lost in passes 4-5 (`auto_swap_jokers`), never tested alone | `analysis.py:5814-5832`, `:6022-6100` |
| Strength check, WINS claim, boss check | Sampled chance to clear the next blind; boss-specific check | `analysis.py:4332-4381`, `:5573-5678` |
| Dig-or-play line, shop money lines | Fact lines: "play now X% / dig Y%"; money and interest after each buy | `analysis.py:3077-3659`, `:1523-1580` |
| Book | Luna's own write-ups and rules per game | `BL/src/balatrollm/book.py`, `LN/pass8_luna_book_I.md` |
| `rearrange` tool | Luna sets the whole joker order in one call, in the shop and during a blind, with a guard of 2 consecutive rearranges | `BL/src/balatrollm/strategies/mastery-noadvice-line/TOOLS.json`, `manifest.json` |

### B2. Measured (paired final ante on the same game labels, a win counts 9)
| Pass | Comparison | Result (95% CI) | Reading | Source |
|---|---|---|---|---|
| 2 | Owner's rules built into the harness vs pass 1, 20 games | +0.4 ante, 8 up and 8 down | no measurable change; Ante 2 money still about $2 against his $18 | `LN/pass2_report.md:6-10` |
| 3 | + strength-check changes, 20 games | +0.55, about -0.7 to +1.8 | no measurable change; the check called 8 of 19 fatal blinds COMFORTABLE | `LN/pass3_report.md:13-22` |
| 4 | **Advice OFF vs ON, same code** (unplanned) | **+0.87 (+0.38, +1.36)** | the advice bundle hurt | `LN/pass4_report.md:16`, `:21-24` |
| 4 | Fixes bundle; strength check + shop investment; play-for-the-win | -0.05; +0.07; -0.20 | all inside noise | `LN/pass4_report.md:13-15` |
| 4 | Luna reads her own book | -0.25 (-0.68, +0.18), wins 1 vs 5 | no help; the owner then made the book write-only | `LN/pass4_report.md:18`, `LN/answers.md:262` |
| 5 | **Advice OFF vs ON, pre-registered** | **+0.95 (+0.42, +1.48)** | confirmed; advice off is the base since | `LN/pass5_report.md:7-10` |
| 5 / 6 / 7 | Dig-or-play fact line, three versions | -0.32 (-0.77, +0.13); +0.08 (-0.34, +0.51); +0.08 (-0.32, +0.48) | a wash; kept in pass 7 only by the "mean at least 0" rule | `LN/pass5_report.md:10-13`, `LN/pass6_report.md:9`, `LN/pass7_report.md:9-13` |
| 8 | Shop money fact lines | -0.12 (-0.50, +0.26) | dropped; Luna cited them mostly to justify buys | `LN/pass8_report.md:10-14`, `:260-266` |

- **The only effects whose interval excludes zero are the two "advice off" results.** "Advice" was the owner's habits
  turned into suggestions, vetoes and automatic actions (suggested play, PRIORITY lines, auto swap-sell, Buffoon-first
  refusal, deadline commit, automatic boss rerolls: `LN/answers.md:223`; automatic joker reorder and the in-blind
  phase order: `LN/pass4_plan.md:86`, `LN/pass4_w1_report.md:48`). **Rules and automatic actions imposed on the player
  hurt as a bundle.** The score numbers (SCORE, WINS) were on in both arms, so they were never tested against their
  absence; the two fact lines that were tested alone (dig-or-play, money) were washes.
- One text lesson was tried in games: the Mark lesson in pass 3 (The Mark won 3 of 3, but pass 1 had won the same
  three games without it); retired in pass 4 (`LN/pass3_report.md:19-20`, `LN/answers.md:205`).
- Behaviour measures, not outcomes: with advice off Luna still picked the top-gain joker 96% of the time and a
  winning listed play 98% (`LN/pass4_report.md:23-24`); she sold jokers herself 506 times in 60 games where the
  harness had sold 242 for her (`LN/pass5_report.md:49`).
- **Never isolated in an arm (asserted only):** joker ordering, the in-blind copy switch, the copy-target rule, the
  3-round growth valuation, the tiers. The automatic reorder went off together with the rest of the advice
  (`manifest.json` of `mastery-noadvice` and `mastery-noadvice-line`: `auto_reorder_jokers` false, `joker_phase_order`
  false), so its own effect is unknown. How often Luna uses `rearrange` herself is not reported.
- Estimator accuracy (6 Nov, before later fixes): exact on 59% of 408 plays, too low on 32%; plays with Brainstorm
  were off in 5 of 6 (`LN/hand_estimation_research.md:13-22`). Copies of held-card jokers were added in pass 2.
- Level: the advice-off base wins 9-14 of 100 real games, mean final ante about 6.3 (`LN/pass7_report.md:10`,
  `LN/pass8_report.md:11`). One recorded copier path: Blueprint copying Spare Trousers, won (`LN/pass8_report.md:280`).
- **Anecdotes, not a rate: Luna sometimes sells copy jokers.** Blueprint "bought at +24,178 and sold in the same shop"
  under a misread book rule about Verdant Leaf (`LN/pass4_l1_report.md:97-99`); "sold Brainstorm at the boss", again
  Verdant Leaf, where selling a joker is the counter (`LN/pass8_luna_book_I.md:306`); Blueprint bought and later sold
  (`:571`). A value number on screen did not always mean keeping.

### B3. Lessons that were wrong or reversed
- "Pair is the main hand from hand 1": rejected by the owner (`LN/answers.md:114`). "Fill all five slots in Antes
  1-3": removed (`:59`). A 20% swap margin: dropped (`:64`). Late blind skips: only to speed up won games (`:15`).
- Idol as xMult, Red Card as a scaling joker, The Lovers as useless: corrected (`LN/answers.md:121-122`, `:39`).
- The first Blueprint rule was wrong twice: it aimed at the strongest xMult instead of the hand-defining joker, and
  misdescribed Brainstorm (`LN/plan4_review_fable.md:15`).
- Luna's Buffoon reading ("buy and sell quickly") was a mishearing, corrected by the owner (`LN/answers.md:85`).

---

## C. What can go into RL training (no reward terms)

**Words used here.** PPO learns only from actions the agent itself picked during training games; those are stored in
its *buffer*. The *gradient* is the push an update gives to an action's probability; an action that is never picked
gets no push. The *critic* is the part of the network that estimates how many blinds a state is still worth. *M* and
*B* are the plan's two readouts (copy-joker acquisitions per 1,000 games; blinds). *AO2* is my name for a corrected AO.

**What the obstacle is, and is not.** A copier offered at a full board needs two agent actions, a sale and then a buy,
and the board is full at 90-97% of late visits (`RL/notes/research/training_review_2026-11-19/improvements.md:94-95`).
But the agent already makes that pair for jokers it wants: it buys Ice Cream at 92% and Popcorn at 83% of affordable
late offers on those full boards, and shop06's ban hurt "because it interrupted sell-then-buy swaps" (`improvements.md:97-99`).
So the mechanics are not the obstacle. **The agent does not think a copier is worth a sale**, and with good reason:
in training a bought copier sat at the right end and copied nothing. A scripted buy never reaches PPO's buffer
(built-in advisor finding 3), so the agent must come to pick the buy itself. I therefore rank by two questions: does
the proposal let the agent *experience* boards where a copier works, and does it put gradient on the agent's own buy?

| # | Proposal | Form | Comes from | Reuses | Expected effect | Cost | Risk | Measured by |
|---|---|---|---|---|---|---|---|---|
| 1 | **Copier scenario bank + paired value test.** Record shop states where Blueprint or Brainstorm is affordable. From each, the same copy plays two branches: its own choice, or "sell the weakest joker (economy first when rich), buy the copier, keep it, order it" | baseline and source of states | A1 (S4, G3, v2 10:18) | `late_starts.py` recorder and exact replay; Round 24's 8,764 captured exits; rule R's trade executor; the state injection in `buy_probability.py` | No training. Says what a copier is worth in blinds on the agent's own boards, at test-time-rule precision; decides whether 3-5 are worth building and supplies their states | Small | Offers are rare (41 Blueprint offers at exit in 1,350 games), so the bank needs tens of thousands of recorded games. R orders boards with AO, so this test inherits AO's blind spot: split the result by whether the copy target is in AO's table, or do 2 first | Paired blinds per state with CI, by copy target |
| 2 | **Correct AO, then run it in training (AO2).** Count Baron, Photograph and other held-card or per-card jokers as copy targets (or choose the order by engine score); start at Ante 1 | scripted step | A1 targets, A2; Luna `joker_order` | `joker_order_rule.py`; R's board scorer; the plan's native scripted step | Ordering and keeping: a copier beside Baron stops looking useless, so a kept copier pays in training | Small for the table; it changes evaluation AO, so it needs its own cheap test-time arm first (about +/-0.1) | Few boards differ (a copier is held in 75 of 3,000 games); count the affected boards from records before building | AO2 minus AO, deal-paired |
| 3 | **Start part of training from the bank**: states with a copier on offer, and states just after a score-checked copier trade with the board ordered | training-state selection | A1; RL shop13 | `--late-starts`; bank from 1 | Keeping and the critic: the agent plays hundreds of times more copier boards than the "few dozen" buys the plan forecasts, so the critic can learn they are worth more; that is what makes its own sampled buy look good | Small after 1 | shop13 read +0.084 +/- 0.333 (no measured reading); shop04s gave exposure without uptake; watch Antes 1-4 | Share of policy steps on copier boards; copier sales within one blind; M and B |
| 4 | **Teacher labels on the trade**: on bank states where branch 2 of the test beat branch 1, label the sale and then the buy | teacher (imitation) | A1, A3 ("excellent joker: buy it and replace another") | `--teacher-labels` loss (shop12, shop18); R's rule as labeller | Buying: gradient on the agent's own sell and buy rows without waiting for it to sample them | Medium: a label recorder for shop rows (today's labels are hand play) | shop12 and shop18: agreement rose, blinds did not; without 2 and 3 the agent may buy and then resell | Agreement on held-out bank states; buy rate per affordable offer; B |
| 5 | **Offer value feature**: for each offered joker, the board's score with it over without it in the best order, also for offers a full board hides; for each held joker what it adds | observation feature | Luna `shop_impact`; owner D1, A4 item 5 | AO2's score (0.01-0.7 ms per board); R's scorer for an engine version (too slow in Python for training) | Buying: a copier's worth depends on the board, which one identity number cannot say | Medium: observation change, honesty audit, migration, clean-clone regression | Never tested alone in Luna (B2); run10: scored discards changed which, not when; useless for his targets unless 2 is done | Buy probability on bank states before and after; M |
| 6 | **No-sell mask for copy jokers** (a training aid; evaluation separately) | mask | A1 (never seen selling one); R class K | `table.rs` mask | Keeping only: stops the 19-of-28 resale | Small | A hard rule; a copier with nothing to copy is stuck; shop06's ban HURT | Copier holds; branch results of 1 |
| 7 | **One-move reorder ("move joker i leftmost"), later also during a blind** | action + scripted steps | A1 (each of his moves is "drag X leftmost"); Luna's one-call `rearrange` with a guard of 2 | AO's swap executor | Ordering by the agent; removes shop08's undo loops (33-41% of swaps) by construction | Medium-large | Small gain; stall risk needs a cap | After 1-4 only |

**Why this order.** 1 is cheap, needs no training, and tests what the plan assumes ("a copier moves games past Ante
5-6"). 2 repairs the scripted step the owner already approved, and 1's result is only fair to copiers once 2 is in.
3 lets the agent live on boards where a copier works; 4 pushes on the buy itself; 5 gives the network the number the
owner works out in his head. 3 and 4 lean on machinery that has only read no measured reading so far, which is why 1
comes first.

**Considered and not ranked: sell-and-buy as one shop action.** Luna's harness did this (`swap_plan`), and rule R's
trades are worth +0.340 (+0.254, +0.426). But the agent already chains sale and buy for jokers it wants (above), so the
one-step row would not fix copier buying, and in Luna it sat inside the bundle that lost.

**What should NOT be brought over**
- **His habits as a rule bundle.** Measured on both sides: Luna's advice bundle cost 0.87 and 0.95 antes (B2); RL
  shop14 OH -0.169 (-0.338, +0.0003), shop15's four parts and shop16 all no measured reading, shop06's ban HURTS -0.29
  (`RL/README.md:76-78`; `improvements.md:48`). Use his play as states, labels and baselines (1, 3, 4), not as vetoes.
- **Money floors and money fact lines.** RL: a reserve cost about one blind and forced spending read no measured
  reading (`RL/notes/design_ideas.md:74`, shop05). Luna: money lines -0.12 and made money makers look like costs. His
  own $25 is "not a hard rule".
- **A dig-or-play signal as a feature first.** Three Luna versions were a wash; RL run10 the same. RL's lookahead
  player (LH) is the measured route for hand play.
- **Main-hand commitment rules or deadlines** ("Pair from hand 1" was wrong; the deadline commit was part of the
  advice bundle), **the book or lessons** (-0.25), **Luna's strength check** (miscalibrated; Round 24's engine
  estimate has AUC 0.975).
- **The in-blind copy switch now**: real in his play, but it needs swaps during hands and a board the agent rarely has.
- **An xMult buy list**: his picks are conditional (A3), and shop15 XAO and shop16 already read no measured reading.

---

## D. Where the RL planning notes disagree with his actual play
1. **AO cannot see his copy targets.** His observed targets were Mail-In Rebate, Baron, Space Joker and Spare
   Trousers; his stated Blueprint target is Baron. AO's value table has 23 +Mult and 28 xMult jokers and only Spare
   Trousers of those four (`RL/scripts/joker_order_rule.py:123-152`; no `j_baron`, `j_photograph`, `j_mail`,
   `j_space`). On his own S4 board AO would aim Blueprint at the plain Joker (+4 Mult), the only table joker there.
   The plan lists this only as "S does not see chips or money jokers" (`RL/notes/decisions/rust_port/shop26_plan.md:196`);
   Baron-class jokers are also missing. Rule R inherits it, because R scores each board in AO's order. Luna fixed the
   same mistake after his answer (B3).
2. **Antes 1-2.** AO and the plan cover Antes 3-8 (`shop26_plan.md:47`). He reorders in Ante 1 and bought Brainstorm in
   Ante 2 (A1, A2), and the agent's own Brainstorm buys are "mostly in Antes 1-3" (`RL/.../shop26/facts/facts.md:136`).
   A copier bought in Ante 1 or 2 would play those blinds unordered; how many of the buys fall there is not split out.
3. **"Brainstorm does not depend on its own position"** is used as evidence against order as the cause
   (`RL/notes/research/training_review_2026-11-19/owner_decision_joker_order.md`). Brainstorm depends on what is
   leftmost, and he arranges that before buying (v2 10:12). In training the leftmost joker is whatever was bought
   first and cannot be changed, so Brainstorm's low buy rate is consistent with the order problem.
4. **Rule R never sells money jokers** (class E, `RL/scripts/replacement_rule.py:125-129`) and never buys or sells
   Space Joker (class U). He sells the economy joker first when rich (`LN/answers.md:99`) and sold Rocket to buy Space
   Joker. With the agent at $50-142 in Antes 4-8, R's protected economy jokers are the ones he would let go.
5. **OH (shop14-16) was not a faithful copy of his play**, so "owner habits read no measured reading" is a verdict on
   that rule. Its xMult list came from a criterion "decided by recommendation" (the rule's docstring), not from his
   picks: it holds Loyalty Card and The Idol, which he rejects, and Blackboard, which he calls hard to use
   (`RL/scripts/owner_habits_rule.py:88-91`; A3). shop16 removed only Flower Pot, Baron and three hand-type jokers. It bought "the leftmost
   affordable" listed joker rather than the one that fits. It sold Brainstorm 18 times to make room (`facts.md:154-155`);
   he sells a weak or economy joker to fit a copier, never the reverse. It never bought a copier, never rerolled.
6. **"More copy jokers" as the route to wins** (`shop26_plan.md:22-23`). In his five wins a copier was held in two and
   Blueprint in none; the common engine was one hand levelled hard plus a growing or xMult joker and deck shaping
   (`LN/synthesis.md`). Part of his copier value came from the in-blind switch, which a shop-exit reorder cannot give.
   So expect a kept copier to be worth less to the agent than to him; proposal 1 measures it before more is built.
7. **Offers seen.** He rerolls 1-2.5 times per shop from Ante 4 with money above $25 (A5); the agent rerolls 0.43-0.71
   times per rich visit while holding $50-142 (`improvements.md:94-96`, `:229-230`). A Rare joker is found by seeing
   many offers, so the agent's Blueprint encounters are few for a second reason. Forced spending alone read no measured
   reading (shop05), so this is a fact for exposure counts, not a proposal.

---

## Not verified
- Joker names the video logs mark "inferred" (Brainstorm in v2 before the score check, several commons). The two
  Brainstorm buys are confirmed by score arithmetic in the logs; I did not re-watch video.
- `LN/answers.md` is a reading of dictated answers; I did not open the raw dictation or the answer document.
- Whether Luna's own `rearrange` calls happen often, and any separate effect of ordering in Luna: not reported anywhere I read.
- How many RL copier boards have a best target outside AO's table (decides proposal 2's exposure): not counted.
- Whether the shop13c line was built with the shop head's `offers` context on: not checked.
- The planning thread's buy-probability probes (`facts/buy_probability/`) were unfinished when I read them, and its
  two files disagree by a large factor; I did not use them for any ranking.
- Cost figures in the C table are my estimates. The S4 claim in D1 is read from the table, not run.
- Coverage. Read in full: `LN/answers.md`, the v2 and v4 copier passages, the audit's summary sections
  (`owner_audit_hands_money.md:232-471`, `:806-865`), `synthesis.md`, `community_strategies.md`, the RL files named in
  the brief. Headlines only: the pass 2-8 reports. By search only: `open_questions.md`, `notes.md`, `learning_log.md`,
  the v1, v3 and v5 logs, the per-game analyses, Luna's books. Not opened: `lesson_candidates_pass*.md`,
  `boss_reroll_facts.md`, the traces, `private/`. A habit recorded only there is missing here.
