# Round 34 choice-of-lever council, round 1: GLM seat

Seat: GLM (opencode-go/glm-5.3), written 27 Nov 2026, working independently of the other seats under the brief's
independence rule (no `advisor/round34_*` file other than this one was opened; no T3 thread was read).
Brief: `notes/decisions/rust_port/round34/lever_brief.md`. Read-only: no code edits, no commits, no games, no
training, no Mac access. Scratch scripts (single-process, `nice`): `/tmp/round34_lever_glm/{b2_effect,b2_extra,
b2_decomp,b1_decomp}.py`; their outputs are quoted below because /tmp does not last.

**[recomputed]** marks numbers from this seat's own scripts over the existing records. **[as read]** marks facts read
from a file and not executed. Every other number is copied from the file cited next to it.

## Recommendation

**Round 34 should give the agentic shop its better try where the records say the remaining losses live: one
deck-construction purchase rule for the baseline stack (a scripted Tarot / Standard-pack / Spectral purchase at
Antes 4-8 shops, the owner's own deck-building plan, never a reward term), gated by a no-games first step that (a)
closes Round 33's record — I4 on the existing (b2) output, the frozen (b2) readouts, and the undo decomposition that
settles whether RRL can be reopened — and (b) screens deck-offer exposure on the existing Round 32 Phase 1 records.**

Hypothesis, in one sentence: the baseline's fatal wall is a score shortfall at the late bosses (the Ante 8 Boss losses
score a median 52% of target [as read, `notes/decisions/rust_port/round31/closeout/closeout_facts.json` via entry 71]),
the shop never builds a deck to close it (Tarot buys about 0.01 per visit; RedeemVoucher never chosen in 60,000 games
[as read, `rust_port/shop26/stageC/closeout/failure_facts.txt`]), and a purchase rule that converts the measured cash
hoard into deck construction is the only untried, owner-endorsed mechanism aimed at that wall.

The same no-games step also answers the brief's candidate 1: **my recomputation says RRL stays closed.** The (b2)
record's +0.65 blinds is a fixed-weight deployment number, and the one adaptation channel it does measure — the
network keeping what R/RR buys — is worth about +0.02 blinds per game (section "Feasibility"), far below the +0.17
reopen bar frozen in `round33/step1_prereg.md` section 10.

## Route to the win rate

- **Trained agent: none.** Nothing trains in Round 34. The lever is a test-time scripted rule on the fixed shop13c
  finals inside the current baseline stack, on the pattern of R/RR78 (shop21/25) and the forced-buy K arms (shop26
  Stage B): a new arm `LHF2RR78DKAOa4` (name for this note only) = `LHF2RR78AOa4` plus one deck-construction purchase
  at Antes 4-8 shop exits. Every arm keeps `ao` (AGENTS.md joker-reorder rule); LHF needs its own route admission
  (`scripts/rust_scripted_shop.py:413` pins LHF routes [as read, Sol r1]).
- **Against which control:** the baseline `LHF2RR78AOa4` itself, deal-paired. This is the one lever family in the
  brief that can raise the headline by construction: a HELPS verdict replaces the reference stack, exactly as RR78
  replaced RR in Round 27 (`README.md` row Round 27) and LHF in Round 29 (row Round 29). The comparison is on the
  stack the panel already measures, so a pass converts directly into the panel row.
- **Why the learned-shop training routes do not get the round (measured, not preference):**
  - *RRL (candidate 1).* The reopen rule (`round33/step1_prereg.md:444`) needs a measured forecast of about +0.17
    blinds. The (b2) partial record, (b1) and the undo rate together give this [recomputed], and the answer is no
    (details in Feasibility): the keep channel is +0.02 to +0.04 blinds per game, and the spend-the-hoard channel is
    *negative* in the games where RR78 rerolled without trading (-0.21 blinds per such game, [recomputed]). The
    +0.65 [recomputed] is "the total effect of adding RR78 to these fixed copies on these spent deals" — the T1
    wording — and is precisely the part both screen arms would share, so it is not a training forecast.
  - *Keep-what-R-buys (candidate 2).* Killed by the same decomposition: games where the agent later sold **every**
    R buy still gained +0.948 blinds per traded game against +1.134 when at least one was kept [recomputed,
    `b1_decomp.py`]. R's trades pay even when fully undone; there is almost nothing for "learn to keep" to recover.
  - *The newer network inside the baseline stack (candidate 3).* No existing record answers it — I verified all 30
    shop26c2 rows in `data/jackdaw_0.2.3/shop26c/C2O/eval_summary.csv` are `+shopAO1C` arms [recomputed], and the
    Round 33 arms are AO1C-based — but the forecast is flat: the 15 P copies' learned-only mean is 14.64 against the
    parents' panel AO 14.62 / 14.82 / 14.66 ([as read, `c2o_result.md` and the C1/C2-O rows of `README.md`]), a
    difference of -0.06 [recomputed arithmetic], and any stack transfer is smaller than the learned-only difference.
    It also cannot beat the baseline even if it "passes": a pass would only justify swapping the fielded network for
    an equal one. Ranked low (Alternatives).
  - *Scripted hand player in the training loop (candidate 4).* About 270 core-hours per lane [as read, Opus r1
    section 4]; unaffordable under any cap this project has used.
- **A learned-only comparison is therefore not the right first step this round**: every affordable learned-only
  route was measured shut in Round 33 or by this seat's recomputation, and the one remaining affordable lever that
  can move the panel is the stack itself. The deck rule is also where the owner's own direction points twice
  (`notes/design_ideas.md`: "spend money on building the deck"; "teach the model to modify the deck"), which the
  brief counts as real weight for the agentic shop: the deck *is* the shop's product.

## Feasibility (before anything is built)

**The exposure count for the deck lever is not yet recomputed.** The records that hold it (Round 32 Phase 1's 1,655
recorded baseline games with every shop and pack decision, 437 MB [as read, Round 32 row of `README.md`]) sit in the
Mac archive, not on this machine, and reading them is the first step's job. What is already measured:

- The wall: 236 of 3,000 baseline games lose at the Ante 8 Boss, median 52% of target, 109 below half [as read,
  `round31/closeout/closeout_facts.json` via entry 71; `round29` row]. Winners need multipliers by Ante 8
  (`design_ideas.md`, owner).
- The hoard to spend: median shop-entry cash $76 at Ante 5 and $153 at Ante 8; 74-75% of Ante 8 visits buy no joker,
  planet or pack [as read, `failure_facts.txt`]. Tarot buys ~0.01 per visit at Antes 4-8; RedeemVoucher 0 in 60,000
  games, though not masked [as read, same file].
- The parents decline the owner's late buys on panel games: Constellation 0/45, Campfire 0/29, Baseball Card 2/33,
  Hologram 0/65, Vampire 0/35 affordable Ante 4-7 offers [as read, `notes/decisions/shop06_facts.md:25`].
- The class is untried: no round ever made a Tarot / Standard / Spectral purchase its action. The tested purchase
  rules were jokers (shop14/15/16: OSAO -0.046 ± 0.140, no measured reading [as read, `README.md` shop16 row]),
  vouchers (AOV -0.010 ± 0.088 [as read, shop19 row]) and Director's Cut (DC, harm from the early-ante purchase
  [as read, Round 30 row]). Round 32's roster included Tarot/pack classes but none was judged: all eight late rules
  stayed unresolved [as read, Round 32 row], and per the Round 32 reporting rule its per-cell numbers are not
  evidence for anything here.
- Forced purchases can move blinds when the target is right: Stage B's Kk (copier buy with a sale bar) moved +0.832
  on Blueprint-eligible games, +0.049 across the whole scan [as read, `README.md` shop26 Stage B row]. That is the
  sizing precedent for a forced deck buy on its trigger games.

**RRL's forecast, recomputed (the brief's candidate-1 question).** Sources: the verified (b1) checkpoint
(`~/balatro_backup/from_mac/round33/out/b1/`, I2/I3-passed), the capped (b2) checkpoint
(`.../round33/out/b2w12/`), and the control rows `data/jackdaw_0.2.3/shop26c/C2O/per_seed.csv`. All [recomputed]:

| Quantity | Value |
|---|---|
| (b1) pooled effect, sanity check | +0.2373 — reproduces `round33/results/gates.txt` gate 3 exactly |
| (b1) no-trade games (11,594 of 15,000) | exactly 0.0000 (identity, as I2 requires) |
| (b1) traded games (3,406) | +1.0452 per traded game |
| (b1) trades fully undone later (1,626 games) | +0.9483 per traded game |
| (b1) at least one R buy kept (1,780 games) | +1.1337 per traded game |
| **Keep channel: undo share x kept-minus-sold x traded share** | 0.515 x (+0.185) x 0.227 = **+0.022 blinds per game** |
| (b2) RR buys later sold | 35.1% of 6,422 trades (2.2% bought back) — keep channel in the RR78 world ≤ +0.035 |
| (b2) reroll-only games (1,849 of 7,342) | **-0.2136** per game — spending on rerolls without a trade does not pay |
| (b2) traded games (4,013) | +1.2948 per traded game, wins 155 vs 69 |

So the two adaptation channels anyone has named measure at +0.02-0.035 (keep) and negative (spend-before-floor:
the floor stops, 5.04 per game [recomputed, `b2_extra.py`], block mostly rerolls, which are worth nothing without a
trade). Board-shape adaptation is unmeasured. **No honest derivation from (b1), (b2) and the undo rates reaches
+0.17. RRL stays closed under its frozen rule.** The +0.65 number, for the record [recomputed, `b2_effect.py`]:
RR78 at the P copies' own exits gained **+0.6500 blinds per game (t(12) 95% [+0.569, +0.731])** on the 7,342 played
games, positive on all 15 copies (+0.44 to +0.91), wins 198 vs 117 (2.70% vs 1.59%, descriptive). It is real and
large, but it is what *both* RRL screen arms would get for free, and it must not be read as a training forecast
(T1).

**How I handle (b2)'s caps and gaps** (the brief's hard constraint): the 158 unplayed games are all from one copy,
`shop26c2p5_s3` [recomputed], and their control blinds average 14.78 against 14.70 for the played set
[recomputed] — no material deal-selection bias in control terms; the residual risk is a mild length bias among the
last in-flight games, confined to one of 45 copy-deal cells. But **I4 never ran**, so (b2) is formally unresolved:
step 1 runs I4 on the existing 7,342 whole-line games before any (b2) number is cited in a decision document. If
I4 fails, the RRL verdict stands anyway on the verified (b1) record alone (the keep channel uses only (b1)).

**Numeric kill thresholds, stated now.**

- **K-screen (free, stops the deck lever before any game):** in the Round 32 Phase 1 records, count Ante 4-8 shops
  of the baseline world where a deck-construction offer (Arcana/Standard/Spectral pack, or a single Tarot, on offer
  or inside an affordable pack) was declined while the agent could pay with at least $25 left. If **fewer than 30%
  of the games that lose at an Ante 7 or 8 Boss had at least one such offer, or fewer than 20% of all 1,655 recorded
  games did, the lever stops.** Reasoning: at a trigger share p and per-trigger effect e, the overall effect is p x e;
  the RR78 precedent measured +0.049 ± 0.024 on 600 fresh deals for a rule acting on a subset [as read, Round 27
  row], so p < 0.2-0.3 makes any honest verdict undetectable no matter how good the rule is.
- **K-pilot (spent deals, stops the lever after ~3-5 Mac hours):** the paired pilot on spent 980000-980999 against
  the Round 29 record (the DC/LD exact-pair pattern) stops the lever if the per-trigger-game effect is **at or below
  +0.15 blinds**, or if a DC-style harm guard fires (blinds before the target harmed, 95% CI below 0 — Round 30's
  S2 pattern; its harm sat in the early-ante economy, -82 of -107 blinds from Ante 4 buys [as read, Round 30 row]).
- **K-forecast (the RRL verdict, free):** the committed decomposition script, run at the frozen formula in the
  pre-registration, is the check on this seat's arithmetic. This seat's result: +0.02 to +0.035 — RRL closed. If it
  unexpectedly returns at least +0.17, RRL reopens and the council reorders this plan.

**Detectable effect and budget fit.** The verdict stage is a paired fresh-deal comparison at the RR78 precedent's
scale: 600-1,000 deals, both arms, ~1,200-2,000 games at about 110 worker-seconds per game (LHF stack; 103.4-117.3 s
[as read, `round29/panel/README.md:76` via Opus r1]) = **4-6 active Mac hours**, plus the pilot's 3-5 and the screen's
~0: the whole lever fits in **about 11 active Mac hours**, well inside the ~30-hour cap Round 33's coordinator
suggested (`round33/lever_brief_r2.md:90`) and this seat keeps. Blinds is the primary; wins on 900 panel games
cannot resolve differences under about 1 point, so the panel row is confirmation, not the verdict.

**Deals** (rechecked against `notes/decisions/jackdaw_rust_upgrade_campaign.tsv` [as read], agreeing with
`round33/facts/step1_facts.md` section 4): 939000-939999 spent (C2-O and Round 33, facts only); 934000-938999
reserved, never played; 927000-929999 unspent and unreserved — the fresh verdict block, recheck at freeze;
980000-980999 spent (the pilot's world); 944000-949999 still held for AO2-vs-AO; 981000-982499 reserved for Round
29; 983000-985999 and 953000-955999 released unplayed but code-guarded; Stage C's 971000/973000/974000 blocks all
spent (C1/C2-O). A facts step uses spent deals only; the verdict uses fresh ones.

**How many rounds trained the shop** (the brief's count): across the 24 shop recipes, five deliberate attempts to
change what the shop learns — shop01/01b, shop02, shop04, shop08, shop26 Stage C [as read, Sol r1 section 1, checked
against the `README.md` rows]; since the Rust port only shop04, shop08 and Stage C; **Rounds 24-33 trained nothing.**
The last shop-training gain was shop03's +0.54 (entry 43). The owner's "very few tries" is accurate, and this seat's
finding is harsher: the two affordable remaining training routes (RRL, keep) now measure at or below +0.04 blinds.

## The first step and its cost

**No games are played in step 1.** Three units, all on existing records:

1. **Close (b2):** run I4 (prefix identity of the 7,342 games against the C2-O archive, `scripts/round33_step1.py`
   machinery) and compute the frozen (b2) readouts of prereg section 5, plus this seat's decompositions. Linux,
   single core, well under an hour of CPU; a committed script (about 150 lines + a test, patterned on
   `scripts/round33_step1.py`'s streaming comparators). Output: the RRL verdict (K-forecast) and the first formal
   citation of (b2)'s +0.65.
2. **Deck exposure screen (K-screen):** read the Round 32 Phase 1 archive (Mac `archive/round32/`, or an
   sha256-checked copy to Linux) and count the declined affordable deck offers by ante, joined to where each game
   ended. Read-only; no games; about 0.2 active Mac hours of scanning or a small Linux job.
3. **Trigger freeze:** from the screen's counts, freeze ONE trigger (the offer class and ante window with the most
   support among Ante-7/8-Boss losers) and the pilot's harm guard, in the pre-registration. One trigger only — the
   Round 32 post-mortem's first rule is that a roster of rules with uncheckable cells is how a round dies
   (`round32/closeout/process_note.md`).

**Cost:** about half a day of agent build time, under 1 Linux core-hour and 0.2 Mac core-hours, under 100 MB of new
outputs, zero games. **Disk:** the Phase 1 archive already exists (437 MB [as read]); nothing new is recorded.

**The step that trains is never reached unless K-forecast and K-screen both clear**, and the first training spend
would be RRL's 3-lane pilot (about 10 active Mac hours [recomputed arithmetic from the brief's measured costs:
RR78 adds about 3.5 worker-seconds per game at evaluation — (b2) 8.83 against (b1) 6.446 worker-seconds per game
[recomputed from `results/b1/done.json` figures in `round33_result_review_sol.md` and the b2w12 cap of 5,400 s x 12
workers / 7,342 games] — so a lane runs about 9,500 games x ~4.5 core-seconds ≈ 12 core-hours, wall-bound by RR at
about 8-9 h [as read, Opus r1 section 4]). This seat's arithmetic says K-forecast will not clear, so the pilot is
not this round's plan.

## What comes after (if the screen and pilot pass)

1. **The verdict:** `LHF2RR78DKAOa4` against `LHF2RR78AOa4`, deal-paired, 600-1,000 fresh deals from 927000-928999
   (unspent, unreserved; recheck the ledger at freeze), zero-fill for non-trigger pairs exactly as Round 27/29 did.
   Primary: paired blinds difference; wins reported with their interval. Cost 4-6 active Mac hours.
2. **If HELPS:** the rule joins the reference stack, the 300-seed panel row is played and recorded as usual (900
   games, about 2.5-3 active Mac hours), notebook entry and README row per AGENTS.md "After every training run".
3. **If the pilot passes but the verdict is flat:** record the null with the mechanism readouts (what was bought,
   what the deck looked like at the Ante 8 Boss), and the deck direction moves to the *learned* side — the owner's
   before/after deck valuation ("the same before/after test C uses for jokers, run on the deck",
   `design_ideas.md`) becomes a feature/teacher candidate for the *next* training round, with the pilot's records as
   its label bank. That is the honest path from a scripted win to an agentic one, and it answers the owner's
   direction with a measured foundation instead of a guess.
4. **Either way, step 1's RRL verdict is recorded**, so the next council starts from closed books on the training
   routes rather than a tempting misread number.

## Review weight (process note rules 2 and 4, and the process cost in the brief)

Rounds 32 and 33 died of review weight (46 advisor reports; four Sol review rounds for a facts step
[as read, `round32/closeout/process_note.md`; the brief's process-cost paragraph]). This plan is small; keep the
review small and pointed:

- **Full review (one fresh-Sol round each, not three):** the route admission and the pilot/verdict pairing and
  zero-fill arithmetic (where a defect could admit the wrong evidence); the exposure screen's filter and the
  K-screen computation (it gates the lever); the rule module's legality guards (mask checks, $25 line, harm guard).
- **One round:** the (b2) closure script — its output feeds the RRL verdict, but this seat already computed every
  number independently from two scripts, and the verdict formula is frozen in the pre-registration; a single round
  checking the committed script against the frozen formula is enough.
- **One smoke** of the changed launch path (the pilot) on spent deals, per the standing owner instruction of 26-27
  Nov [as read, `handoff.md`].
- **No clean-clone regression** (nothing touches `native/` or the observation code). Amendments only for cases the
  frozen allocation can reach (process rule 3). A probe-named fix under 10 lines goes to one child (rule 4). Pin the
  Mac hardware UUID and the Linux machine-id (rule 5; both already verified in facts C4).

## Alternatives ranked

1. **(Recommended) The deck-construction purchase rule, screened free first.** Owner-endorsed, aimed at the measured
   fatal wall, untried, and the only affordable lever whose pass directly raises the panel stack.
2. **A House refinement** (Round 29/30 "next" lines): measured weak spot (House saves 23 against 13 new losses
   [as read, Round 29 row]); cheap (~5-6 Mac hours at the LHF-stack price), but the ceiling is about +0.05-0.1 blinds
   and likely no win movement. The fallback if the deck screen kills.
3. **A close-only round:** if the screen kills the deck lever and the House refinement is judged not worth its
   hours, spend no games at all — record the RRL closure and the candidate-3 flat forecast, and tell the owner that
   no affordable measured lever remains this round. Honest, and cheaper than a doomed one.
4. **Candidate 3 (P copies in LHF2RR78AOa4):** unanswered by any record (verified above) but forecast flat (-0.06
   learned-only [recomputed arithmetic from `c2o_result.md` against the parents' panel AO row]), 12.5-15 Mac hours
   (4,500 games at ~110 s [recomputed arithmetic]), and even a pass only permits a null network swap. Run it only if
   the owner wants Stage C's transfer question formally closed.
5. **RRL (candidate 1):** closed by the frozen reopen rule on this seat's recomputation; reopen only if the
   committed script at the frozen formula returns at least +0.17 (this seat's result: +0.02 to +0.035). If reopened,
   the 3-lane pilot with Opus r1's K0/K1/K2 kills is the right shape, about 10 active Mac hours plus build.
6. **Scripted hand player in the training loop (candidate 4a):** about 270 core-hours per lane [as read, Opus r1];
   unaffordable.
7. **Copier teacher v2 (OT repair):** exposure a few percent of games, Stage B all-scan +0.049 [as read, entry 65];
   below any affordable detection.

## Open risks

- **The deck lever's value is unmeasured.** No record anywhere prices a deck purchase; the screen measures exposure,
  not worth, and the pilot can return a flat or harmful reading (the DC precedent: the harm sat in the early-ante
  economy). The two numeric kills are the honest answer: cheap gates at both steps.
- **Selection bias in this seat's decompositions.** Kept-versus-sold and spend-quartile splits are post hoc and
  conditioned on game outcomes; the keep channel is presented as a *ceiling* for exactly that reason. The RRL
  verdict should be recomputed by the committed script before it is recorded.
- **(b2) is unresolved until I4 runs** (its identity check never executed, `round33/results/gates.txt` shows gates
  1-3 only). The +0.65 and the (b2) readouts must not enter a decision document before I4 passes; the RRL verdict
  survives I4 failure because it rests on the verified (b1) record.
- **The Phase 1 records are Mac-side**; the screen needs Mac access or a sha256-checked explicit-file copy to Linux
  (never a whole-folder sync, AGENTS.md storage rules).
- **One trigger, frozen early.** The obvious failure mode is Round 32's: a roster of candidate rules with cells that
  cannot validate. The pre-registration freezes one trigger, and process rule 3 bars amendments for unreachable
  cases.
- **The before/after deck scorer (the owner's valuation idea) has an unchecked feasibility question** (does the
  scorer count held-in-hand and end-of-round effects? `design_ideas.md` names it); the pilot uses the simpler
  forced-buy form, and the valuation belongs to the later learned round.
- **Panel wins cannot resolve small differences** (900 games at ~3% win rate move a few wins either way); the
  verdict is blinds-primary, as every round since 27 has been.
- **The K-screen's 30%/20% floors are this seat's design choices**, argued from the RR78 detection precedent;
  the pre-registration council may set them differently, but it must set them before the screen runs.

LEVER: Round 34's lever is one owner-endorsed deck-construction purchase rule for the baseline stack (a scripted Tarot/Standard-pack/Spectral buy at Antes 4-8 shops, keeping AO, never a reward term), whose first step plays no games: close Round 33's record (I4 on the existing b2 output plus the frozen readouts and the undo decomposition, which this seat computes at +0.02-0.035 blinds and therefore closes RRL under its frozen +0.17 reopen rule) and screen deck-offer exposure on the existing Round 32 Phase 1 records.
KILL: the screen stops the lever if fewer than 30% of the recorded baseline games that lose at an Ante 7 or 8 Boss (or fewer than 20% of all 1,655 recorded games) had at least one Ante 4-8 shop with a deck-construction offer the agent could afford with $25 left and declined — and, later, the spent-deal pilot stops it if the paired effect is at or below +0.15 blinds per trigger game or pre-target blinds are harmed.
