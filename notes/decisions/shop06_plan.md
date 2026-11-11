# shop06 plan: how far short the agent falls, and a ban on late Popcorn and Ice Cream

Written 11 Nov 2026 by the shop06 planning thread (mcp:d4977a47). Inputs: facts `notes/decisions/shop06_facts.md` (Sol
facts r1 OBJECT, fixed; r2 AGREE: `notes/decisions/advisor/rust_port/shop06_facts_sol_r{1,2}.md`); owner round 7
(`notes/decisions/owner_questions.md`, all recommendations taken, 11 Nov about 22:30 SGT). **Amendment (owner, round 7 follow-up 7a/7b): G2 bans Popcorn and Ice Cream only; Gros Michel is not banned (when it
dies it unlocks Cavendish, a good buy when no xMult joker is held). The ban is a measurement; if it HELPS, training would
discourage these buys through a teacher or feature, never a reward term.** **Status: draft for the
owner's approval (Sol plan r1 OBJECT fixed; r2 AGREE; amendment reviewed in r3 AGREE, `advisor/rust_port/shop06_plan_sol_r3.md`). Nothing is built or run before the owner approves it.**

## 1. Question and hypothesis

- **Question.** Does the shop head's late buying limit the late game? The broad form ("buying judgement limits the late
  game") cannot be tested in one step; this pass tests one narrow, concrete piece of it and records what the failures
  look like.
- **G1 (description, no hypothesis).** When a game ends, how far short of the blind's target does the agent fall, with
  what hands and discards left, and what board? No file records this today (facts gap 1).
- **G2 hypothesis.** In Antes 4-7 the agent acquires the fading jokers Ice Cream and Popcorn (92% and 83% of the
  affordable offers it saw; facts 1d). If those buys cost blinds, forbidding them (everything else its own choice) raises
  blinds per game on the paired panel. A NO MEASURED READING or HURTS does **not** show that hand play or the deal is the
  limit; it only rejects this restriction (Sol r1.8).
- Not a reward term, no training: a play-time rule and passive recording only.

## 2. G1: the per-blind recorder

**What it records** (one row per blind entered, into `blinds.csv` beside the existing `runs.csv` / `events.csv`):
deal, copy, the blind's identity **latched at blind entry** (ante, slot Small/Big/Boss, blind index = 3 x (ante - 1) +
slot, the boss's key), the target (blind chips), and, captured at the blind's end **before CashOut** (CashOut resets
hands and discards; a beaten Boss queues the ante increment): chips scored, hands played and left, discards used and
left, money, and the outcome: beaten / lost / truncated (600-step cap) / dead end. Boards, **in order**, at blind entry
and at blind end: each joker's key, edition, sell value and its full ability data as the snapshot gives it (raw state,
not a computed joker value). A `game_end` record per game holds the final ordered board. `hands.csv`: one row per
executed PlayHand, read from the engine's last-score record right after that step only (it persists between steps):
the poker hand type and the score; this replaces the Planet proxy for the played-hand mix (facts gap 6). Reads go
through `snapshot_of` (no replay, no random draw).

**How.** A passive wrapper in the style of `HandEventWrapper` (`scripts/rust_shop_panel.py`): it reads the state after
each step and passes every call through unchanged. It sits in every arm of `rust_shop_panel.py` from now on.

**Gates (G1 is valid only if all pass; a failure means fixing the recorder, no strategy reading):**
1. Identity: shop04c_s1 arm A with the recorder gives the same `runs.csv` rows (all 300 unique panel deals) and the
   same ordered shop and hand events as `shop_baseline/shop04c_s1+ownshop` (the `panel_compare.py` pattern), and the same
   blinds as `per_seed.csv`. Ten traced non-panel games (796xxx) give the same (step, action, state hash) trace with the
   recorder on and off.
2. Completeness: every blind entered has exactly one row with its identity; a game that ends in a blind has a last row
   "lost"; a game cut by the step cap or a dead end has its outcome recorded as such (it may end in a shop); wins end on
   the Ante 8 Boss "beaten".
3. Keys only: the `game_end` board's keys equal `runs.csv` `jokers_at_end` on every game (editions and live values are
   not checked by this gate).
4. Source values: acceptance asserts on hand-built 796xxx states that each recorded field equals the snapshot field it
   comes from, including the boundary cases (Boss beaten -> next ante; CashOut; truncation in a shop; a loss on the last
   hand).

**Readout (descriptive; decides nothing):** for the blind that ends each game: chips scored / target (distribution by
ante and Boss vs not), hands and discards left, board composition; the same for blinds passed narrowly. Played-hand mix
by ante. Joker counts on the recorded boards, to replace the reconstruction of `board_facts.py`. The recorder runs in
every row of this pass (G1 and the AF rows).

## 3. G2: the fading-joker ban (arm "AF")

**The rule (frozen in the pre-registration).** In Antes 4-7, ante read as `round_resets.ante` exactly as shop05's rule
(so the shop after the Ante 3 Boss is in, the shop after the Ante 7 Boss is out; both boundaries tested), in the `shop`
and `pack_opening` phases, mask every action that would acquire `j_popcorn` or `j_ice_cream`:
BuyCard of such a shop card and PickPackCard of such a pack card. If the mask would leave no legal action, the rule steps
aside for that decision: the original legal mask is used unchanged and the step-aside is counted (an originally empty
mask is a dead end, counted separately). Everything else (selling, buying anything else, rerolls, leaving) stays
the agent's own greedy choice. Implemented once, in the shared rule style of `scripts/shop_search_rule.py`, so a later
training route cannot drift from the panel route.

**Counters (per game, recorded, on AF's own trajectory):**
- **removed**: decisions where the rule removed at least one legal action (step-asides excluded).
- **changed**: decisions where the greedy action under the ordinary legal mask (every existing guard applied, before AF;
  the "baseline choice") differs from the greedy action under the effective mask after AF and any fallback (the "AF
  choice"). Both are argmax over legal entries only, from the same observation and action table, by one forward pass
  whose logits are masked twice (no second policy call, no random draw). A step-aside is never "changed". Each changed
  decision logs step, visit, both action indices, types and keys, and the removed entries.
- **step_asides**; **dead_ends** (as above).
- **prior_sales** (descriptive, not an intention): distinct joker-sale steps earlier in the same visit as a changed
  decision, each counted once even before several changed decisions; a visit runs shop -> pack -> shop as in
  `shop_search_rule.py`; logged with the sold key, the joker count and the acquisition offers then visible. AF leaves
  sales legal, so a sale followed by a blocked buy is part of the treatment; these games are reviewed before any HELPS.

**Exposure gate (applied before the primary tool's label is adopted; the tool itself knows nothing about exposure).**
A copy is exposed when at least 30 of its 300 games (>= 30) have at least one changed decision. If any copy is below 30,
the whole G2 verdict is **INADEQUATE EXPOSURE**: the statistics are reported descriptively and no HELPS, HURTS or NO
MEASURED READING is declared.

**Primary verdict (shop05's rule, unchanged; only when every copy passes the exposure gate).** AF minus A, paired per
deal within copy; for each deal the mean of the three copies' differences; CI = mean +/- 1.96 x (sample sd of those 300
per-deal means) / sqrt(300), as `logs/shop01c_primary.py:65-67` computes it:
`logs/shop01c_primary.py --arm shop04c --suffix +shopAF --base shop04c --data data/jackdaw_0.2.3/per_seed.csv`
(the default `--data` is the old 42404f6 dataset). Control rows: the recorded plain greedy rows `shop04c_sK`. Their
equality with arm A was proven on all 900 games in shop05's acceptance (`shop05/preregistration.md`, arm-A check); this
pass rechecks s1 only (G1 gate 1) and records that the s2/s3 model, engine and flags provenance is unchanged.
- **HELPS:** exposure gate met on all three copies, all three pairs present, CI above 0, and the review below clean ->
  write up; propose training or teacher work **to the owner** (no training without approval).
- **HURTS:** CI below 0 -> reject the ban; write up.
- **NO MEASURED READING:** CI includes 0 -> stop this arm; write up; report to the owner.
- The interval is over these 300 deals for these three copies, not over future copies. No other rule is tried on the
  panel in this pass, and the antes and joker list are not changed after results.

**Review before acting on HELPS (not stop rules):** churn (joker sales per game, round trips, as F8 and
`step1_sales_review.py`); what replaced the banned jokers (keys, xMult count on the recorded boards); dead ends,
truncations (600-step cap), step-asides; any gain through an engine loophole does not count.

**Secondary (descriptive, never decides):** per-ante pass rates; money at shop entry by ante; wins; the shortfall
readout for AF vs A, **paired on s1 only** (the only copy with a recorded A row); s2 and s3 AF shortfalls described
alone. Recording A for s2/s3 would be a budget change and is not in this pass.

## 4. Sequence (one build thread; Linux for code and tests, Mac for panels)

0. **Pick-up.** Read this plan, the facts, round 7, `notes/campaign_protocol.md`; campaign-log `start` row.
1. **Build** (tests first, `tdd` skill; `blast-radius` before touching `rust_shop_panel.py` / `rust_scripted_shop.py`):
   the recorder wrapper, the AF rule and its counters, `blinds.csv` / `hands.csv` writers, a readout script. Unit tests
   on 796xxx deals: recorder pass-through identity, one row per blind, gates 2-4; AF masks only the two keys (and otherwise-legal Gros Michel acquisitions stay available in shop and pack phases; Sol plan r3.3), only in
   Antes 4-7 (both boundaries), only acquisitions, steps aside when nothing else is legal; changed-choice computed by
   one forward pass with no policy or RNG side effect, checked against the actual deterministic `predict` (eval mode,
   no-grad, tie handling; Sol plan r2.4); counters correct on hand-built states.
   **Provenance:** the new streams go into the JSONL checkpoints and survive resume, chunk merge and CSV export; the AF
   config and the recorder schema version join the cache identity, and a cache without the new streams or with another
   version is refused. Recording must not overwrite or delete existing evidence: `shop_baseline/shop04c_s1+ownshop`
   (including its `offers.csv`) is compared, not replaced; new rows go to new folders (e.g. `+ownshopG1`).
2. **Cost check** on the Mac: one 20-deal **non-panel** (796xxx) arm-A row with the recorder, timed, so the real cost
   replaces the 11-min estimate. No panel deal is played before the freeze.
3. **Code review**: fresh GPT-6.1-Sol council (up to 3 rounds; AGREE with no open objection).
4. **Pre-registration** `notes/decisions/rust_port/shop06/preregistration.md`: sections 2-3 verbatim, the costs from
   step 2; fresh Sol freeze review; sha256 and commit in a campaign-log row (freeze).
5. **Runs** (Mac, systemd user units, `--out` resumable, workers sized from `scripts/machine.py`), owned by a fresh run
   thread the build thread launches before the first unit: G1 row `shop04c_s1` arm A with the recorder; check its gates.
   Then AF rows `shop04c_s1-3`. Heartbeat (T3 `schedule_task`, about 2 h) and a completion wake on each unit, both bound
   to the run thread.
6. **Results**: primary, exposure, review, G1 readout; data rows via the export scripts; Sol results review (protocol
   step 6); lab-notebook entry 46 and results page; README row; restore the Mac `~/jru/wt_launch` checkout (standing rule).
7. **Close**: report and results committed; page and notebook published and the URLs given to the owner; heartbeat
   deleted; final steers sent; handoff rewritten; finished run and build threads settled; questions round for the next
   pass in a new questions thread (it will include unmasking joker reordering, below).

## 5. Threads

- This planning thread: owner approval of this plan, then launches the build thread and settles itself once the launch
  is logged.
- **Build thread** "shop06 build": Opus 5.5, medium effort; steps 0-4, 6 and 7.
- **Run thread** "shop06 runs": launched by the build thread after the freeze; owns step 5 (units, heartbeat, wakes),
  steers results back to the build thread, settles itself after its final steer.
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
