# Round 34 choice-of-lever council: brief round 2 (Sol and Opus)

Written 27 Nov 2026 (about 04:30 SGT) by the Round 34 thread. Same rules as round 1 (`round34/lever_brief.md`; read
it again for the constraints, the reading list and your limits). Repository root as in round 1, branch `round34`.
Advisor before this brief: the built-in advisor tool (Fable).

Round 2 votes are Sol's and Opus's (AGENTS.md "Autonomy"). Round 1 also had two independent seats at the owner's
request, GLM 5.3 and Gemini 4 Neon (high). They do not vote, and they are not in round 2, so this brief states their
strongest case for them. Read all four round 1 notes:

| Seat | Note | Pick | Trains? |
|---|---|---|---|
| Sol | `advisor/round34_lever_sol_r1.md` | The three Stage C P slot-1 copies inside the unchanged LHF2RR78AOa4 stack against the shop13c parents; 900-game pilot on 300 hash-picked spent 980000-980999 deals; stop under 5 net wins | No |
| Opus | `advisor/round34_lever_opus_r1.md` | RR78K: a scripted one-blind lock on selling a joker RR78 just bought; complete (b2) and run I4, then zero-fill replay of the 654 exposed games; stop under +0.05 blinds (central forecast +0.02 to +0.04, so a likely close-out) | No |
| GLM | `advisor/round34_lever_glm_r1.md` | A scripted deck-construction purchase rule (Tarot / Standard / Spectral) for the baseline stack; first a no-games exposure screen on Round 32 Phase 1 records | No |
| Gemini | `advisor/round34_lever_gemini_r1.md` | `shop_score`: public-information board-score features on `obs["shop_actions"]` (current score, leave-one-out per joker, best swap, buy gain), a +1M continuation of shop13c with AO1 in training; a speed/honesty check, then a 3-vs-3 mechanism screen on spent 939000-939999 | Yes |

## The owner's messages since round 1 (verbatim)

1. "Might want to use the GLM 5.3 in Gemini a bit more sparsely so you can think about how to bet utilize that."
   (Agreed plan, campaign log: GLM and Gemini only at named checkpoints from now on, one model each, blind.)
2. "We don't need to go by the Gemini competition of our we already have a good feedback of data from the last few
   runs that we can reference and get a reference of how many hours it takes to get one run all the way using the
   MacBook, so that should be fine. Focus on the cold quality in the review for now."
   **The coordinator's reading (not confirmed by the owner):** price every option from measured Mac runs, not from a
   new timing spike; correctness checks such as a feature honesty test stay as tests, not as priced gates; review
   effort goes to code quality, deepest where code changes play or admits evidence.

Standing (25 Nov): "give the agentic shop a better try; I think we have very few tries for that right now."

## What the coordinator checked (against the files)

1. **(b2) RR78AO1C minus AO1C = +0.650 blinds per game** (SE 0.038, positive on all 15 copies, wins 198 vs 117 of
   7,342), from the 7,342 played games. Recomputed independently by Opus, GLM and Gemini; Sol's raw means (14.6995 vs
   15.3534) agree. All 158 unplayed games belong to `shop26c2p5_s3`. Descriptive only: I4 never ran. Same-deal
   RAO1C minus AO1C is +0.251, so RR78AO1C minus RAO1C is +0.399 (rerolls and the Ante 7-8 scope together).
2. **The keep channel is small.** Coordinator recompute on (b1) (15,000 games joined to C2-O by copy and deal): games
   with no R trade differ by exactly 0 (11,594); games where the agent later sold every R buy +0.944 (1,596 games);
   games with at least one kept R buy +1.134 (1,810). GLM reported +0.948 / +1.134. The gap times the share of fully
   undone games is about +0.02 blinds per game, and it is descriptive (which games end up "kept" is not random).
   Opus's lock forecast (+0.02 to +0.04) and Gemini's own fallback figure (+0.05 to +0.12) point the same way.
3. **GLM's candidate-3 forecast (-0.06) is not a same-deal measurement.** It compares the P copies' AO1C mean on
   939000-939999 with the parents' panel AO rows on 100000-100299: different deals and a different reorder. No shop13c
   row exists on 939000-939999 in `data/jackdaw_0.2.3/shop26c/`. No record compares P with the parents in any stack on
   the same deals.
4. **Opus's 15-vs-3 power figure for candidate 3 answers a recipe claim** ("does a +1M continuation help"). Sol's
   design is a deployment claim about three fixed copies, paired by deal, like every test-time rule round. Opus must
   answer Sol's design as specified: the live questions are its screen's pass rate at zero lift (Sol's own figure:
   about 21%) and what a pass buys.
5. **Stage C's 3-vs-3 lesson.** C1 measured O minus P **+0.434** (CI +0.307 to +0.561) on 3 vs 3 copies
   (`shop26/stageC/c1/c1_result.md` line 73); C2-O at 15 vs 15 measured **-0.030** (CI -0.181 to +0.122) and called it
   unresolved; "C1's +0.434 did not replicate" (`c2o/c2o_result.md` lines 47-80). Gemini's K3 (+0.15 pooled blinds at
   3 vs 3) sits under one copy-level SE (about 0.16 at copy sd 0.2). A 3-vs-3 screen can gate on mechanism (behaviour
   that the features should change), not on blinds.
6. **Controls already exist for a shop_score screen.** 15 O copies (AO1 inside training, from shop13c, +1M) and 15 P
   copies (plain +1M) with C2-O records on 939000-939999 and 974000-974999. A shop_score lane with AO1 in training
   differs from O only by the features, so new treatment lanes could be compared with the existing O copies, if the
   build reproduces O's recipe exactly (same code, seeds, steps) except the feature columns.
7. **shop_score's cost, from measured rates (owner's direction).** R's scorer in (b1) cost 1.046 s per game for about
   20.5 scored boards per game (3.41 current-board scores plus 17.11 candidate preflights; `rao_*` counters, 1,000
   games of `b1/ckpt`), so about **0.05 s per scored board**. Gemini's features score, per distinct shelf, the current
   board, each held joker left out, each affordable swap and each buy: on the order of 10-25 boards per shelf, at about
   14.6 shop visits per game (`failure_facts.txt`), before caching across actions within a shelf. That puts the
   feature cost on the order of **7-18 s per game** against AO1C's 4.2 worker-s per game (Round 33 I0), so a lane
   would cost about 2.5-5 times a plain Stage C lane, unless the scorer is made cheaper (fewer samples than R's 32).
   This is an order-of-magnitude bound for the seats to tighten from the records, not a measurement of the feature.
   The build touches `native/` or the observation code, so the clean-clone regression and a blast-radius pass apply.
8. **shop_score's forecast is a model.** "+0.25 to +0.45" assumes PPO captures 35-60% of the test-time rule effect.
   Under the T1 wording rule that is not a measured forecast. Its precedents (run06's scored hand menu +2.69 blinds;
   the shop menu shop01b to shop03 +3.96) came from much weaker starting agents. Gemini's K1 (fewer undos of R buys)
   gates on a behaviour item 2 values at about +0.02.
9. **GLM's deck rule is not yet a rule.** The Round 32 roster already held Tarot and pack classes; none was judged
   (all eight late rules unresolved). The network never used a Tarot that targets playing cards
   (`round32/facts/phase0_data.md` line 155), so a scripted Tarot buy needs its own targeting policy, which GLM's note
   does not define. Whether the Phase 1 records hold declined deck offers was not checked; they are Mac-side.

## The synthesis to vote on (S1-S5)

**S1. Settled facts.** RRL and the R/RR teacher stay closed (no measured +0.17 forecast; the teacher can at most copy
a rule the baseline already runs). (b2) stays unresolved under Round 33's frozen plan; its 7,342 played games are
descriptive facts (item 1). The figures in items 1-9 are adopted as the council's facts unless a seat shows one wrong.

**S2. The keep channel closes without a build.** Candidate 2 (keep-what-R-buys by training) and RR78K close on item
2's measurement and the three seats' consistent sizing; no RR78K build, no (b2) completion run in Round 34. Opus's r1
note offered this ("close candidate 2 and the keep part of RRL on the models in section 3.4 alone"). Opus: accept, or
say why a 0.2-Mac-hour run whose central forecast sits under its own kill is worth its build and review.

**S3. The lever.** Choose one of:
- **(A) Sol's P-in-baseline deployment test**, as Sol specified (no training; LHF route admission; 900-game pilot on
  spent 980000-980999 against Round 29's controls, about 3-4 Mac h; then 1,500 fresh deals 927000-928499, about 28
  Mac h; then the panel). What a pass buys: a better network inside the headline stack (a direct headline route). Sol:
  defend the screen's 21% pass rate at zero lift, or tighten it.
- **(B) Gemini's shop_score, restated by the coordinator from items 5-8:** build the features (honesty and step-0
  parity as tests); price lanes from item 7's measured rate; train 3 lanes (one per lineage, O's recipe plus the
  features); compare with the existing O copies' C2-O records by mechanism only (named shop behaviours the features
  should move, thresholds stated now); a pass leads to a pre-registered 15-copy verdict sized from the screen's own
  copy spread, inside the cap. The learned-shop route the owner asked for.
- **(C) GLM's deck rule,** only with a defined rule (what to buy, which targets) and a checked exposure source.
- **(D) Another**, with its evidence.

Each seat: name one, give its first step, its kill (numeric, stated now) and its Mac hours from measured rates.

**S4. Does Round 34 train?** Three of four round 1 seats said no, against the owner's standing ask. Each seat answers
explicitly: yes (which lever) or no. If no, state what measurement or budget would make the *next* round train, so
that the owner can be told plainly why the learned shop is not being trained.

**S5. Review weight (owner direction 2).** Full review, at most 3 rounds, for code that changes play or admits
evidence (route admission, model and deal pins, feature honesty, identity checks, gate arithmetic). One round for
logging, formatting and input validation of files the code writes. One real-job smoke per changed launch path. If the
build touches `native/` or the observation code, the clean-clone regression runs once. One Gemini code review
(blind, high) of the evidence-admitting code alongside Sol's; one GLM recompute of the verdict numbers at the result.

## If round 3 still splits

Fixed now, before any vote: the more conservative text is **S1 + S2 + S5**, and the lever is the one with the lower
Mac-hour cost to its first kill among those neither voting seat blocks. If both seats block every option, Round 34
closes with no lever and the choice goes to the owner with both seats' reasons.

## What each seat writes

1. Answer the other voting seat's strongest point by name (Sol: Opus's "no learned-shop candidate has a forecast a
   training design can detect within the budget"; Opus: Sol's "the claim is about deploying three fixed copies, so the
   deal is the unit").
2. S1-S5, one paragraph each: accept, or replacement text.
3. For your S3 choice: first step, numeric kill, Mac hours from measured rates, and what comes after.
4. Anything in another seat's note (any of the four) you checked and found wrong, with the file.

Limits as in round 1 (read-only, no games, no training, no Mac; at most 2 cores of small diagnostics; scratch under
`/tmp/round34_lever_<seat>/`).

Output, by absolute path:
- Sol: `/home/lostcase/.t3/worktrees/balatro_rl/round34-698c39afa3637f3f/notes/decisions/rust_port/advisor/round34_lever_sol_r2.md`
- Opus: `/home/lostcase/.t3/worktrees/balatro_rl/round34-698c39afa3637f3f/notes/decisions/rust_port/advisor/round34_lever_opus_r2.md`

End with one line per statement, `S1: AGREE` or `S1: DISAGREE` (and so on to S5; a DISAGREE carries replacement text
above), then `VERDICT: AGREE` only if every statement is AGREE with at most non-blocking wording notes, else
`VERDICT: DISAGREE`, then one line `ORDER: <A | B | C | D>, <second choice>` with a one-sentence reason.
