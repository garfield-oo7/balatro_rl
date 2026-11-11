# shop06 plan: how far short the agent falls, and a ban on late fading jokers

Written 11 Nov 2026 by the shop06 planning thread (mcp:d4977a47). Inputs: facts `notes/decisions/shop06_facts.md` (Sol
facts r1 OBJECT, fixed; r2 AGREE: `notes/decisions/advisor/rust_port/shop06_facts_sol_r{1,2}.md`); owner round 7
(`notes/decisions/owner_questions.md`, all recommendations taken, 11 Nov about 22:30 SGT). **Status: draft for the
owner's approval. Nothing is built or run before the owner approves it.**

## 1. Question and hypothesis

- **Question.** Does the shop head's late buying limit the late game? The broad form ("buying judgement limits the late
  game") cannot be tested in one step; this pass tests one narrow, concrete piece of it and records what the failures
  look like.
- **G1 (description, no hypothesis).** When a game ends, how far short of the blind's target does the agent fall, with
  what hands and discards left, and what board? No file records this today (facts gap 1).
- **G2 hypothesis.** In Antes 4-7 the agent acquires fading jokers (Ice Cream 92%, Popcorn 83%, Gros Michel 68% of the
  affordable offers it saw; facts 1d). If those buys cost blinds, forbidding them (everything else its own choice) raises
  blinds per game on the paired panel. A NO MEASURED READING or HURTS does **not** show that hand play or the deal is the
  limit; it only rejects this restriction (Sol r1.8).
- Not a reward term, no training: a play-time rule and passive recording only.

## 2. G1: the per-blind recorder

**What it records** (one row per blind reached, into `blinds.csv` beside the existing `runs.csv` / `events.csv`):
deal, copy, ante, blind index (0-23), Small/Big/Boss, the boss's key, the target (blind chips), the chips scored, beaten
or not, hands played and discards used (and how many were left), money at blind end, and the board at the blind's start
**in order**: each joker's key, edition, sell value and its live ability values (mult, x_mult, chips, extra). Also a
`hands.csv`: each hand played, its poker hand type and score, so the played-hand mix stops being read from Planets
(facts gap 6).

**How.** A passive wrapper in the style of `HandEventWrapper` (`scripts/rust_shop_panel.py`): it reads the state after
each step and passes every call through unchanged. It sits in every arm of `rust_shop_panel.py` from now on.

**Gates (G1 is valid only if all pass; a failure means fixing the recorder, no strategy reading):**
1. Identity: shop04c_s1 arm A with the recorder gives the same blinds on all 300 deals as `per_seed.csv` and the same
   `events.csv` as `shop_baseline/shop04c_s1+ownshop`; 10 traced games give the same (step, action, state hash) trace
   with the recorder on and off (the shop04 offers-check pattern).
2. Completeness: every blind reached has exactly one row, and the last row of every lost game is a blind not beaten.
3. The recorded end board equals `runs.csv` `jokers_at_end` on every game.

**Readout (descriptive; decides nothing):** for the blind that ends each game: chips scored / target (distribution by
ante and Boss vs not), hands and discards left, board composition; the same for blinds passed narrowly. Played-hand mix
by ante. Joker counts on the recorded boards, to replace the reconstruction of `board_facts.py`.

## 3. G2: the fading-joker ban (arm "AF")

**The rule (frozen in the pre-registration).** In Antes 4-7 (ante read from the state, as shop05's rule), in the `shop`
and `pack_opening` phases, mask every action that would acquire `j_popcorn`, `j_ice_cream` or `j_gros_michel`:
BuyCard of such a shop card and PickPackCard of such a pack card. If the mask would leave no legal action, the rule steps
aside for that decision and the step is counted. Everything else (selling, buying anything else, rerolls, leaving) stays
the agent's own greedy choice. Implemented once, in the shared rule style of `scripts/shop_search_rule.py`, so a later
training route cannot drift from the panel route.

**Counters (per game, recorded):** decisions where the rule removed a legal action; decisions where it **changed the
greedy choice** (the unmasked argmax was a banned acquisition); step-asides; joker sales in the same visit before a
changed decision (a sale made to make room for a banned joker).

**Exposure gate.** At least 30 games per copy in which the rule changed the greedy choice at least once. A copy below 30
is reported as "inadequate exposure" and gives no verdict; HELPS needs all three copies above the gate.

**Primary verdict (shop05's rule, unchanged).** AF minus A, paired per deal within copy, copies-mean with 95% CI
1.96 x sd / sqrt(300), with `logs/shop01c_primary.py --arm shop04c --suffix +shopAF --base shop04c`. Control rows: the
recorded plain greedy rows `shop04c_sK` (equal to arm A on every deal, checked again in the identity gate).
- **HELPS:** exposure gate met on all three copies, all three pairs present, CI above 0, and the review below clean ->
  write up; propose training or teacher work **to the owner** (no training without approval).
- **HURTS:** CI below 0 -> reject the ban; write up.
- **NO MEASURED READING:** CI includes 0 -> stop this arm; write up; report to the owner.
- The interval is over these 300 deals for these three copies, not over future copies. No other rule is tried on the
  panel in this pass, and the antes and joker list are not changed after results.

**Review before acting on HELPS (not stop rules):** churn (joker sales per game, round trips, as F8 and
`step1_sales_review.py`); what replaced the banned jokers (keys, xMult count on the recorded boards); dead ends,
truncations (600-step cap), step-asides; any gain through an engine loophole does not count.

**Secondary (descriptive, never decides):** per-ante pass rates; money at shop entry by ante; wins; G1's shortfall
readout for AF vs A on the deals where the rule changed a choice.

## 4. Sequence (one build thread; Linux for code and tests, Mac for panels)

0. **Pick-up.** Read this plan, the facts, round 7, `notes/campaign_protocol.md`; campaign-log `start` row.
1. **Build** (tests first, `tdd` skill; `blast-radius` before touching `rust_shop_panel.py` / `rust_scripted_shop.py`):
   the recorder wrapper, the AF rule and its counters, `blinds.csv` / `hands.csv` writers, a readout script. Unit tests
   on 796xxx deals: recorder pass-through identity, one row per blind, end board = `jokers_at_end`; AF masks only the
   three keys, only in Antes 4-7, only acquisitions, steps aside when nothing else is legal; counters correct on a
   hand-built state.
2. **Cost check** on the Mac: one 20-deal row with the recorder, timed, so the real cost replaces the 11-min estimate.
3. **Code review**: fresh GPT-6.1-Sol council (up to 3 rounds; AGREE with no open objection).
4. **Pre-registration** `notes/decisions/rust_port/shop06/preregistration.md`: sections 2-3 verbatim, the costs from
   step 2; fresh Sol freeze review; sha256 and commit in a campaign-log row (freeze).
5. **Runs** (Mac, systemd user units, `--out` resumable, workers sized from `scripts/machine.py`): G1 row
   `shop04c_s1` arm A with the recorder; check its gates. Then AF rows `shop04c_s1-3`. Heartbeat (T3 `schedule_task`,
   about 2 h, bound to the run thread) armed before the first unit; a completion wake on each unit.
6. **Results**: primary, exposure, review, G1 readout; data rows via the export scripts; Sol results review (protocol
   step 6); lab-notebook entry 46 and results page; README row; restore the Mac `~/jru/wt_launch` checkout (standing rule).
7. **Close**: handoff rewritten; questions round for the next pass (it will include unmasking joker reordering, below).

## 5. Threads

- This planning thread: owner approval of this plan, then launches the build thread and settles itself once the launch
  is logged.
- **Build-and-run thread** "shop06 build": Opus 5.5, medium effort; steps 0-7; it hands the watching of the Mac units to
  its own run thread if its context grows long (campaign protocol step 8).
- Not ours: the jackdaw #49 upstream fix ("jackdaw #49 fix" thread).

## 6. Not in this pass (recorded for later)

- **Unmask joker reordering in the shop** (owner round 7 Q6: next pass). The agent cannot move jokers today
  (SwapJokersLeft/Right masked since the run01 stall fix); Blueprint, which the owner rates as perhaps the strongest card,
  needs it. It changes the action space, so it gets its own facts, blast-radius check and pre-registration; G1's ordered
  boards give the baseline.
- Owner's late buys (round 7 Q5, `notes/design_ideas.md`): Constellation, Campfire (with economy and per-ante reset),
  Baseball Card, Blueprint; sell Ice Cream / Popcorn for them. Candidates for test-time rules, teachers or features.
- Saved-state continuations with a stronger board, and a board x hand-player 2x2 (Sol r1.9).
- Any training. A HELPS in G2 comes back to the owner as a proposal.

## 7. Costs

- Build: the recorder, the AF rule, tests and readout; about a day of agent work including two Sol councils.
- Mac panel time: G1 one row plus G2 three rows, about 44 min at shop05's speed (about 11 min per 300-deal row with many
  workers); the recorder's overhead is measured in step 2 before the freeze. Linux: code and tests only, at most 2 cores.
