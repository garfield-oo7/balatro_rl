# shop04 plan: Spectral experience on shop03's line (pass 2 on the Rust engine)

Written 10 Nov 2026 (about 18:00 SGT) by the questions-and-next-plan thread (mcp:2634a544) from the owner's round 5
answers (`notes/decisions/owner_questions.md`, Round 5, including the correction block and Q1r/Q3r). Not a
pre-registration: the build thread drafts `notes/decisions/rust_port/shop04/preregistration.md` from this plan and
freezes it with a fresh Sol review. Facts behind it: entry 43, `notes/decisions/rust_port/first_campaign/results/`,
the fact-gathering report summarised in section 7.

Owner approval: the owner answered every round 5 question and wrote "you may start building this training and let me
know once the results are in" (10 Nov). Read as: approval of this plan *as derived from those answers*. Any change
of substance after the reviews (arms, seeds, verdict rule, the Spectral rules, evaluation route, budget beyond
section 6) goes back to the owner before it takes effect. The freeze itself is delegated to the Sol council (AGREE,
at most 3 rounds, then the owner), as for shop03.

## 1. Question and hypothesis

**Question.** If the agent gets real experience with Spectral packs during training, does it learn to use them well
enough to beat the same training without that experience?

**Hypothesis.** shop03's agents almost never open a Spectral pack (2 Spectral picks in 900 own-shop games) because
they never tried one, so the network has no estimate of what they are worth (an exploration problem). Opening
affordable Spectral packs for the agent in a share of training games, while it still chooses which card to take and
when to use it, lets it learn their value. Expected effect on blinds: small and uncertain (Spectral packs are rare
and many Spectral cards carry a cost); the pass is also worth running for the Spectral use readouts and the guard.
In nudged games the agent never decides *whether* to open a Spectral pack, only what to do inside it; the buy
decision is learned only from the un-nudged games. So the hypothesis can fail even if the agent learns to use the
cards well: the headline mechanism readout is how often the agent opens Spectral packs **by itself** in test games
(a mechanism readout, not proof that what it does with them is good).

**Secondary question.** Does 1M more steps of shop03's own recipe still help (copy 3 was still climbing:
13.66 / 13.74 / 13.95 / 14.22 at 250k / 500k / 750k / final)?

## 2. Arms (one change between them)

| | shop04c_sK (control) | shop04s_sK (Spectral) |
|---|---|---|
| start | `runs/jackdaw_0.2.3+scoreapi.597d581/shop03_sK/final.zip` (record sha256 at the freeze), 2,002,432 steps | same |
| recipe | shop03's trainer flags unchanged (hand play unfrozen, own shop, lr 1e-4, ent 0.01, n-envs 5, native route), `--timesteps` = start + 1M, `--run-name shop04c_sK` | the same plus the Spectral layer below, `--run-name shop04s_sK` |
| training seeds | 1, 2, 3 | 1, 2, 3 |
| engine | campaign module c25bdbf6 (unchanged; no Rust change in this pass) | same |

**The Spectral layer (shop04s only)**, a Python wrapper around `NativeVecEnv` (no Rust rebuild; owner accepted the
Python route, 10 Nov):
1. **Nudge, training only** (owner 8a = A): at the start of each training episode, draw with probability p = 0.25
   (owner's "for example 1 in 4"; the build may propose another p from the smoke, as an owner question) whether the
   game is nudged, from an RNG stream independent of the game's. In a nudged game, at every shop decision where a
   Spectral pack is on sale and affordable, the wrapper opens it for the agent. Inside the pack the agent chooses.
   The draw and every nudge are logged.
2. **Pack rules, training AND evaluation** (owner 8c, 8d = A, 8f): when an opened pack shows **The Soul**, it is
   taken (any pack). When a **Celestial** pack shows **Black Hole**, it is taken. Every other choice, including Black
   Hole in a Spectral pack, Immolate, Trance and Medium, is the agent's. If The Soul and Black Hole are both shown
   (only possible in a Spectral pack), The Soul is taken (Black Hole in a Spectral pack is the agent's). A rule fires
   only when its pick is legal (The Soul needs a free joker slot: `shop.rs:537`, `rust_shop_view.py:205`); when it
   is not, the agent chooses among the legal picks, and the case is logged.
3. **Bookkeeping**: a scripted step is an environment step (its reward goes to the agent's next transition; the agent
   gets no gradient for the scripted action). Scripted steps count toward the 600-step cap, which is enforced inside
   the Rust module (`env.rs:240`); shop03's games used at most 185 steps, so the cap is not expected to bind. The
   pre-registration states this difference from the old Python-stack wrapper. Each scripted step also carries the
   per-step reward of -0.02 (`obscompat.rs:78`); accepted as is (about 0.02-0.06 per nudge) and stated in the
   pre-registration, not added back.
4. **Test games**: the agent plays fully on its own except for the two pack rules. No nudge.

## 3. Readouts

**Primary (frozen rule as shop03):** shop04s minus shop04c, own shop, greedy, official 0.2.3 wheel, 300 panel deals
(100000-100299), paired per panel deal, copies-mean over the three training seeds with its 95% CI. HELPS (all three
pairs, CI above 0) / HURTS (CI below 0) / NO MEASURED READING; same stopped-copy rule as shop03.
Both arms are played through the same evaluation code path: shop04s with its pack rules on, shop04c with them off
(its arm-A replay must reproduce its plain rows on all 900 games, as shop03's did).

**Secondary:**
1. shop04c minus shop03 (does 1M more help), same rule, reported as its interval.
1a. **Attribution replays (no training)** (Sol r1 finding 2). Four cells per copy, paired over the same deals:
   S_on (shop04s, rules on: the primary's treatment), S_off (shop04s, rules off), C_on (shop04c, rules on), C_off
   (shop04c, rules off: the primary's control). Report the primary S_on - C_off split as (C_on - C_off), the rules'
   test-time effect on the control agent, plus (S_on - C_on), the training bundle at fixed rules; also S_off - C_off
   and the interaction (S_on - S_off) - (C_on - C_off). Limitation stated in the pre-registration: the shop04s arm is
   the owner-approved *recipe bundle* (training nudge + training pack rules + test pack rules); these cells separate
   test-time help from training, but cannot separate the training nudge from the training pack rules.
2. Spectral use per arm (headline: Spectral packs opened by the agent itself in test games; near zero means the
   hypothesis failed whatever the primary says): cards taken by name, cards used by name,
   rule fires (Soul, Black Hole), and in training the nudge rate (nudged games, nudges per nudged game, Spectral
   picks).
3. Spectral guard (round 4 Q5, unchanged): Ectoplasm used twice or more in a game, Ankh used at full joker slots,
   an Ankh copy that keeps Negative. Review triggers, never stop rules.
4. **Win panel** (round 5 Q5 = A): 3,000 deals 400000-402999, final models of shop03, shop04c and shop04s (9 copies,
   27,000 games), win rate with Wilson 95% intervals and blinds per game. Never used to choose between models.
   Interim milestone (Q6): 5% wins on this panel.
5. Per-ante pass rates, money at shop entry by ante, board dumps, hand-play drift against shop03, checkpoint rows,
   training diagnostics, as in shop03.

## 4. Work before the freeze, in order

0. **Housekeeping** (round 5 Q10, approved): Mac `~/jru/wt_launch`: restore the 3 modified CSVs and move the 9
   untracked `shop_baseline/` folders to `~/jru/attic/wt_launch_20261110/` (byte-identical to this branch, campaign log
   row 2026-11-10T08:30:33Z; re-check before moving). AGENTS.md: replace "The project is at L1" and the "own-shop wins
   only on 100281" line with current facts (shop02 and shop03 own-shop wins on other deals). `port_backlog.md` 11b:
   Ankh M3 is fixed upstream (`notes/upstream/jackdaw_spectral_fixes.md`).
1. **Crash capture hook** (Q4 = A): on `IllegalActionError`, write the failing env's snapshot, wrapper state, the
   chosen action's table entry and mask bit, and the state hash to a capture file, then re-raise (no behaviour
   change; shop03's crash rule applies unchanged). Training: around `self._vec.step` in `native_vec_env.py:157`; find
   the failing env by comparing per-env step counts or state hashes (a refused step leaves its game unchanged).
   Evaluation route: same capture around the wheel's step. Then at most 1 h, at most 2 cores, trying to trigger it
   by playing the actual models (shop02x_s2, the copy that crashed, and shop03 finals) on fresh non-panel deals (a
   numeric range clear of section 4 step 4's list, logged) through the evaluation route with the hook armed; model
   play reaches the late antes and full consumable slots far more often than random play. If a state is captured: a minimal repro
   on the official 0.2.3 wheel and an issue draft for jackdaw, **shown to the owner before anything is posted** (Q4 (i)).
2. **Shop-offers check** (Q3r = A; runs before the pass, decides the pass after it): extend `rust_scripted_shop.py`
   arm A to record every offer at every shop visit (key, set, cost, affordable, dollars held) and shop C's
   with/without value from a shadow valuation that never acts. Proof first: the logging replay reproduces shop03's
   arm-A rows on all 900 games. Run on shop03 finals, 300 panel deals. Report for Antes 4-7: in visits with money
   above $25, how often an affordable joker was on offer that C rates as an upgrade, and whether the agent bought it;
   include deals 100079 and 100279. The result and a recommendation for the following pass (scored shop if good
   affordable jokers went unbought) go to the owner; it does not change this pass.
3. **Spectral layer**, test first (tdd skill): unit tests for the pack-rule decisions and the nudge; with the layer
   present but p = 0 and rules off, the wrapper is bit-identical to plain `NativeVecEnv` on fixed seeds (observations,
   rewards, masks, step counts); the evaluation pack rules make the same choice as the training rules on a shared
   fixture set. blast-radius before, review-diff after.
4. **Win panel**: the seed range 400000-402999 checked against every numeric seed in use (fact report: 0-5999,
   10000+, 100000-100299, 200000-200049, 300000-300299, 700001-797000, 900000-900103, 987654; confirm with a grep and
   the Mac logs) and written into the pre-registration. shop03's win-panel rows depend on nothing in the build: once
   the range is confirmed, they may run while the layer is built (one CSV writer at a time).
5. **Smoke on the Mac** (short, non-panel): steps/s per copy with and without the layer; nudge rate (Spectral packs
   on sale and affordable per 100 training games); steps per game against the 600 cap. **If nudged training games
   see fewer than about 1 Spectral pack opened per 10 games, stop and ask the owner** (the Ghost Deck is the noted
   alternative, round 5 8e; Red Deck is hard-coded today, `balatro_wrappers.py:100`, `env.rs:212`).
6. **One Sol code review** of steps 1-3 (fresh `delegate_task` per round, max 3).
7. **Pre-registration** drafted from sections 1-3 and the shop03 pre-registration's lanes, gates, stop and recovery
   rules; fresh Sol freeze review (max 3 rounds); sha256 and commit in the campaign log.

## 5. Launch, monitor, report

Per `notes/campaign_protocol.md` and shop03's launch machinery (frozen bundle checkout `~/jru/wt_launch` reset to the
frozen commit, `launch_mac.sh`, three lanes, lane K = shop04c_sK then shop04s_sK, RECOVER rule unchanged). The build
thread starts a run-and-results thread before launch (heartbeat and completion watchers armed, as for shop03). After
training: panels (primary and secondaries), win panel, verdicts, advisor round after each finished run and
evaluation (built-in advisor; fresh Sol for results and close-out), data in `data/jackdaw_0.2.3/`, lab-notebook entry
44, the results page Rust card, README row, failure analysis, published URLs to the owner, handoff and the next
questions thread. Stop rules: shop03's (KL and clip in the first 500k; blinds at the checkpoints), unchanged.

## 6. Resources and cost

- **Mac only.** Linux stays off the native route until G6 passes (`port_backlog.md` item 6). Size from
  `scripts/machine.py`.
- Training: unfrozen copies ran at 531-542 steps/s with three side by side (campaign log 05:51Z), about 30 min per
  1M. Two arms per lane: about 1 h plus the layer's overhead (measured in the smoke).
- 300-deal panels: about 5 s per game per worker plain, about 10 s with the scripted-shop tool.
- Win panel: 27,000 games, about 3 h plain-route equivalent at 13 workers, more for shop04s through the
  rules route (estimate from the smoke).
- Build: about a day of agent time (hook, offers logging, Spectral layer, tests, reviews).

## 7. Facts this plan relies on (checked)

- The shop head reads the whole 235-value global row, including money above the interest floor [233] and the interest
  bracket [229] (`scripts/shop_head.py:83,123`; jackdaw `observation.rs:807-810,845-847`): no money feature is
  needed (round 5 correction).
- Native training cannot run scripted shop actions today (`train_ppo_baseline.py:296-303` refuses `--shop C` with
  `--native`; `shop_in_loop.py` imports the old engine). `NativeVecEnv.step_one(i, a)` steps one env without
  autoreset (`native_vec_env.py:54-55`); the layer must splice that env's observation into the batch and handle a
  scripted step that ends the game.
- `obs["shop_actions"]` rows carry the centre key, action type and affordability; the pack kind comes from the pack
  contents or `snapshot(i)`.
- Arm A on the evaluation route has no pack rules today (`rust_scripted_shop.py:609-612, 780-806`): a new `ARMS`
  entry and a pack-phase hook are needed.
- A refused step leaves the game unchanged (`env.rs:224-227`, `engine.rs:66-71`); the vec step returns only the
  lowest failing env's error, without its index (`py_vec.rs:54-56,168`).

## 8. Not in this pass

A money feature (withdrawn); the scored shop (candidate for the following pass, decided by the offers check); late-game
starts; the Ghost Deck (8e = A: later, only if the nudge gives too little exposure); any Rust change or module rebuild;
the parked port backlog (Q9 = A); a change to the advisor cadence (Q7 = A keeps it, with branch rules allowed).

## 9. Revision after Sol plan review r1 (OBJECT; `notes/decisions/advisor/rust_port/shop04_plan_sol_r1.md`)

Each item below supersedes the plan text it names; all are specification, none changes the owner's arms, seeds,
rules or verdict rule.

**R1 (finding 1, rollout boundary).** Scripts run only *after* an executed policy action and *before* its resulting
observation is returned to PPO: the layer drains every mandatory scripted step for that env (nudge pack-open, pack
rules) with `step_one`, then returns the state where the agent next decides. PPO never sees a state the script
replaces, and no scripted action or log-probability is ever stored in the rollout. The scripted steps' rewards are
summed into that same policy transition (one macro transition per policy decision; discounting stays per policy
decision; disclosed: a nudged decision spans several simulator steps). The layer records both policy steps and
simulator steps per episode. Required in the build: batch-row replacement for every observation key and a fresh
mask after a script; terminal and truncation from a scripted step (cap truncation at 600 engine steps) set
`done`, `terminal_observation`, `TimeLimit.truncated`, episode stats and the env's `reset_one` / reset info, with no
reward crossing into the next episode; rollout-level tests for a scripted step that ends at the cap and for a
normal script, plus the disabled-layer identity test. The -0.02 per engine step and the engine-step cap are kept
and disclosed (not a strategy reward). The same layer contract applies at the start of an episode (scripts can run
before the first policy decision only if a pack is open then; otherwise not).

**R2 (finding 2).** Section 3 1a rewritten (four cells, decomposition, stated limitation). The false sentence "a HELPS
that (a) also shows is the rules, not learning" is removed.

**R3 (finding 3, offers check).** "C rates as an upgrade" is defined as C's own buy decision logic run as a shadow
that never acts, frozen at the pre-registration: C's stage, thresholds, reserve policy and valuation seed as in shop
C's panel rows; per offer the log holds free slots, legal sale candidates, direct-buy value per dollar or the
feasible replacement delta (C's sellability and replacement logic, `rust_scripted_shop.py:667-725`), cost and sale
proceeds, and whether the agent bought that same offer (by sort id) before it left the shop. Visits are counted once
per (deal, ante, blind) shop; the denominator is visits at Antes 4-7 with money above $25. The readout is named
"missed opportunities according to shop C", a heuristic, not a conclusive diagnosis of the head. Isolation proof:
before/after assertions on the live game's state hash and the wrapper/table RNG state around every shadow valuation,
and an action/state-trace identity check with logging on vs off, in addition to the 900-game arm-A row identity.

**R4 (finding 4).** The nudge's random stream is derived from (training seed, env index, episode counter) with its own
generator, independent of the game, table/menu and policy streams; on a crash recovery it continues from the
recovered episode counters (stated). With two affordable Spectral packs, the nudge opens the leftmost. Pack kind is
read from the originating booster's metadata (its key), not from the card sets inside. One pure pack-rule selector is
shared by training and evaluation, tested for legal and illegal Soul, Celestial vs Spectral Black Hole, both special
cards in one pack and multi-pick packs. Evaluation counts scripted steps the same way. The evaluation cache identity
adds the rule version and configuration (`rust_shop_panel.py:91-98` today holds only model, engine and flags).

**R5 (finding 5, crash hook).** Before each vector step the hook keeps every env's pre-step identifiers (episode
counter, step count, state hash, wrapper state) and the actions; on the error it captures all envs whose state hash
did not change (the lowest such index is the reported one) with their pre-step context. A failure inside the
capture never replaces the original exception, which is re-raised unchanged. No retry, skip or partial-batch use.
Hunt deals come from a reserved, logged numeric range that excludes the win panel 400000-402999 and every range in
section 4 step 4.

**R6 (finding 6).** Win rates on the 3,000-deal panel are reported with a Wilson 95% interval per copy; pooled counts
across copies are shown as descriptive only (repeated deals are not independent trials). The Mac-log seed check stays
a pre-freeze gate. Stop gates are mapped to two unfrozen arms (shop03's shop03-arm gates, not shop02x's frozen-trunk
check) in the pre-registration.

## 10. Carried from Sol plan review r2 (AGREE; `notes/decisions/advisor/rust_port/shop04_plan_sol_r2.md`)

Plan review closed at round 2. These are pre-freeze build requirements (non-blocking for the plan, required before
the pre-registration freezes):
1. Rollout tests assert the stored action, mask and log-probability, the summed reward, the next observation and the
   numeric returns for: a normal script, a true termination (no bootstrap), and a cap truncation (exactly one
   bootstrap from the final scripted state), keeping the `truncated and not terminated` convention
   (`native_vec_env.py:161-164`).
2. The pre-registration carries the four-cell contrasts and the stated limitation; HELPS is never described as proof
   of the nudge alone.
3. The offers check's shadow-state and action-trace identity checks are implemented; final-row identity alone does
   not count.
4. **Nudge stream across a crash recovery:** per-env logical nudge counters (Python-owned), versioned and saved beside
   each checkpoint, restored before the first resumed draw; in-flight episodes at the crash are abandoned; a missing or
   mismatched sidecar refuses the resume; a test shows recovery does not replay the initial nudge sequence. (Native
   episode counters restart at zero, `env.rs:156`; the trainer builds fresh envs before loading, `train_ppo_baseline.py:444-470`.)
5. The crash hook also covers scripted `step_one` failures; unchanged-hash envs are recorded as *candidates*, not proven
   culprits.
6. Pre-freeze gates and attribution limits from section 9 stay in the pre-registration.
