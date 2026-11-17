# shop05 plan: money-aware shop search (next pass after shop04)

Written 11 Nov 2026 by the round-6 questions thread (mcp:b29a43f5). Sources: owner answers, round 6 in
`notes/decisions/owner_questions.md` (all recommendations, plus the correction block of 11 Nov); facts
`notes/decisions/shop05_facts.md` (letters below refer to its sections); shop04 results `notes/decisions/rust_port/shop04/`.
Approval: the owner delegated plan approval to a fresh GPT-6.1-Sol council (AGREE, at most 3 rounds, else back to the
owner). Reviews: `notes/decisions/advisor/rust_port/shop05_plan_sol_r*.md`. **Approved: Sol r2 AGREE (11 Nov 2026).**

## 1. Question and hypothesis

Question: does making the shop search with idle money (rerolls while money stays at or above the $25 interest cap, in
Antes 4-7) raise blinds beaten?
Hypothesis (Sol, shop04 results r1): the late-game bottleneck is finding upgrades while holding ample cash, not rare-card
exposure. Evidence for it: about 60% of games end at Antes 5-6; agents hold $63-66 at the Ante 5 shop, about $100 at
Ante 7. Evidence against a simpler story: when an affordable upgrade (by shop C's judgement) was on display, the agent
bought it 86-92% of the time (offers check on shop03; it only saw offers the agent's own choices displayed, so what extra
rerolls would show is unmeasured). This pass measures that, and its outcome, before any training.
Never a reward term: the rule is an action-mask constraint, disclosed as part of the recipe.

## 2. The rule (fixed here; the pre-registration copies it verbatim)

Define for a shop decision: `ante in 4..7`, `price` = the current reroll price (base $5, +$1 per paid reroll this
round; 0 when a free reroll is available), `rich` = `dollars - price >= 25` (dollars, not spendable dollars: interest is
computed on dollars; facts H3), `k` = number of actions the agent has taken in this shop visit while the rule bound.

- **AM, mask form (drives the branch).** The rule binds when `ante in 4..7 and rich and k < 5`. While it binds,
  NextRound (leave shop) is masked out; every other legal action stays legal. The agent picks freely (reroll, buy, sell,
  use, open a pack). Each action taken while it binds increments `k`. With `k = 5` the rule releases for the rest of the
  visit. Not active in pack_opening. If NextRound is the only legal action, the rule does not bind (no dead end).
- **AR, swap form (secondary, descriptive).** At test time only: when the model picks NextRound while
  `ante in 4..7 and rich and r < 5` (`r` = rule rerolls this visit), a Reroll is executed instead. Hook after
  `model.predict` (`scripts/rust_scripted_shop.py:1003`, facts A3, H2). Cannot be trained (PPO would store an action
  that never ran), so it never drives a decision.
- Cap 5: from $63 at the $25 floor, money allows exactly 5 rerolls at base price ($5+6+7+8+9); from $100, 8 (facts H3).
  One cap for every row; no second cap.
- Review triggers (not stop rules) in AM rows: sells of jokers taken while the rule binds; more than 10% of rule-bound
  actions being sells is reported and examined game by game before any branch decision is acted on.
- Recording: every rule-bound action in the events.csv `rule` column (`AM` / `AR`), a per-visit count of rule-bound
  actions, the rule's parameters in `identity()`, and the offers shown after every reroll as keys and costs only
  (`offers=` passed to `play_seed`; facts B; not valued by shop C, which would cost 2.7x a panel).

## 3. Crash guard (both routes, every arm)

Scope (Sol r1 finding 2): only **card-targeted UseConsumable entries** (ordinary `needs_targets` entries and the
explicitly expanded Aura entries). Untargeted entries (The Hermit, Planets, Temperance, Black Hole, ...) are never touched.
Rule, under a forced-selection boss (The Cerulean Bell): drop a card-targeted entry when the forced card is not among its
targets **and** `len(targets) + 1 > max` of that consumable. The engine prepends the forced card and deduplicates, then
accepts `min <= count <= max` (jd `action.rs:255-278`, `consumables.rs:278-285`). `max` comes from the per-entity target
metadata (`mod_num` / `max_highlighted`), never inferred from the table (tables are subsampled, `table.rs:73-82,108-116`).
Aura: max 1 by special case (its metadata says 0; engine needs exactly one editionless card, `consumables.rs:241-249`).
No table regeneration and no RNG draws to get the metadata.
Where: panel route `scripts/balatro_wrappers.py:225-229` (next to the existing forced-card filter for play/discard);
training route Rust `native/crates/balatro_native/src/table.rs:216 wrapper_mask`; rebuild the campaign module (new hash);
the four cross-route tests change together (facts D, H1).
Regression tests, both routes: one-target consumable without the forced card refused; multi-target without the forced
card below max accepted; multi-target without it at max refused; any set containing the forced card accepted; Aura with
and without the forced card; an untargeted consumable stays legal under Bell; masks and table indices with no forced
card unchanged; the crash snapshot (`notes/decisions/rust_port/shop04/crash/crash_*.json`) has no refused entry left; for
every masked-in card-targeted entry in Bell states, `step` accepts it.
Disclosure: the control is no longer bit-for-bit shop04c's recipe; it differs only in Bell states (Ante 8). The primary
of step 2 is clean (both arms carry the guard); secondary "control minus shop04c" mixes 1M more steps with the guard.

## 4. Sequence for the build thread (Mac for runs; Linux for code and tests)

0. Facts step (no build yet):
   - Restore Mac `~/jru/wt_launch` (3 CSVs back, 9 untracked folders to `~/jru/attic/wt_launch_20261111/`) after
     confirming each file is byte-identical to this branch (standing rule, round 6 Q8b).
   - Ankh case (round 6 Q7): replay shop04s_s2 + shopAS on deal 100153 (facts G): `play_seed` with `decisions=[]` to find
     the step; a pass-through wrapper saves `game.to_dict()` before and after the Ankh pick. Check first: recorded rows
     reproduce (blinds 13, two Blue Jokers at the end). Answer: slots full before? Negative kept? Write
     `notes/decisions/rust_port/shop05/facts/ankh_100153.txt`.
   - shop04 entropy and critic curves (round 6 Q8a, facts F): export from each run's `tb/ppo_0/` (copy 2 of shop04c
     has two event files from the resume; `export_tb_curves.py` pointed at the versioned run dir). Short readout.
   - Bug draft (round 6 Q6): correct the suggested fix (exact rule, section 3) and the test (mask legality vs `step`
     acceptance, not vs `legal_actions()`, which lists one target set per consumable). Then a fresh Sol review of the
     draft; the owner posts it. The agent posts nothing.
1. Build, test-first (`tdd`, `blast-radius` before, `review-diff` after): the crash guard (section 3); the AM mask rule
   on both routes behind a flag off by default; the AR swap arm in `rust_scripted_shop.py`; arms `AM` and `AR` in the
   panel driver; recording (section 2). Sol code review (fresh, read-only) until AGREE.
2. Acceptance: re-run arm A for shop04c_s1/2/3 on the 300-deal panel with the guard in; every row must equal the
   recorded shop04c rows (facts D5 predicts no change). A difference stops the pass and comes back to the owner.
3. Pre-registration `notes/decisions/rust_port/shop05/preregistration.md` covering step 1, the branch rule and step 2;
   Sol freeze review; freeze (sha256 + commit + log row) before any step-1 row is played. Sol's AGREE stands in for the
   owner's approval (owner, 11 Nov: "Don't need my approval, go through a sol review"); the owner is told.
4. Step 1, no training: shop04c_sK finals, panel deals 100000-100299, greedy, official 0.2.3 wheel, arms A (from step 2),
   AM, AR. Rows recorded with the export scripts. About 13 min per 300-game job on one worker; `--chunks` over 12 Mac
   workers (facts C).
   - **Primary:** AM minus A, paired per deal within copy, copies-mean with 1.96 x sd / sqrt(300), the frozen
     shop04 tool (`logs/shop01c_primary.py --arm shop04c --suffix +shopAM --base shop04c`). HELPS / HURTS / NO MEASURED
     READING by the same rule as shop04.
   - Secondary (descriptive, never decides): AR minus A, same tool; per-ante pass rates; money at entry and rerolls per
     visit by ante; rule-bound actions per visit and their kinds (reroll, buy, sell, other); share of rule-bound visits
     where an offer shown after a rule reroll was bought; panel wins.
   - **Branch rule:** primary HELPS -> step 2. NO MEASURED READING or HURTS -> stop, write up, bring it back to the
     owner (no training). A review trigger from section 2 that fires -> examined and reported before step 2 starts.
   - Advisor round on the result (campaign protocol step 6), notebook entry interim.
5. Step 2, only on HELPS: two arms from `~/jru/wt_launch/runs/jackdaw_0.2.3+scoreapi.597d581/shop04c_sK/final.zip`,
   3 copies x 1M steps each (START 3,002,432, `--timesteps 4002432`), shop04's hyperparameters and lanes
   (`scripts/shop04_mac_lanes.sh` pattern; about 30 min per copy, 3 lanes, about 1 h in all; facts E):
   - shop05c: plain continuation (control), guard in.
   - shop05m: continuation with the AM rule in the training mask, guard in.
   - **Primary:** shop05m with AM on minus shop05c plain (A), paired, copies-mean. Four cells as shop04
     (shop05m AM/A, shop05c AM/A) for attribution: training effect vs test-time rule.
   - Secondary: shop05c minus shop04c (A; "more training", guard disclosed); 3,000-deal win panel per final (never
     chooses; 5% interim milestone); checkpoint rows at 250k/500k/750k; hand-play drift; entropy and critic curves;
     rule-bound sells; failure readouts as shop04.
   - Stop rules and monitoring copied from the shop04 pre-registration (KL and clip in the first 500k, gates at 250k),
     plus a heartbeat (`schedule_task`, bound to the run thread, about 2 h).
6. Close-out per campaign protocol step 7; lab-notebook entry 45; README row; handoff; next questions round.

## 4b. Requirements carried from Sol plan r1 (non-blocking findings; the pre-registration and build must meet them)

- Naming (r1.1): AM is "a bounded requirement to take another shop action", not "forced rerolls". A HELPS is not proof
  that rerolls alone helped; the action-kind readout stays.
- Counter semantics (r1.3): `k` resets once per real shop visit; survives shop -> pack_opening -> shop; OpenBooster
  counts once, nothing binds or counts inside the pack; survives money dropping below eligibility and rising again; same
  semantics in Python, native training, autoreset and crash recovery; independent per vector env. Tests: five zero-cost
  actions, sells, pack return, parallel envs. Ordinary rewards and step accounting for every executed action. Free
  rerolls: Chaos the Clown and D6 Tag tested separately; never test eligibility with `price > 0` or divide by price.
- Disclosures (r1.3): the money test guarantees the *available reroll* keeps $25, not that every allowed buy does
  (buys may go below $25 or into Credit Card debt); $25 is the fixed default interest cap, not raised by vouchers.
  Every rule-bound joker sale is a review trigger; the >10% share is an extra aggregate flag. Action kinds, packs, dead
  ends and truncations are reviewed before acting on HELPS; a gain through an engine loophole does not count.
- Step-1 test (r1.4): freeze AM, cap, branch and statistic before any AM row; exactly one row per deal 100000-100299
  per copy and arm (add input validation to the verdict tool: duplicates, wrong deals); all three copy pairs needed for
  HELPS, missing-copy rule inherited from shop04; report per-copy differences and the copies-mean interval as
  uncertainty over panel deals for these copies; disclose repeated use of this panel. No cap change and no promotion of
  AR if AM fails.
- Step-2 attribution (r1.5): name cells M_on / M_off / C_on / C_off; freeze C_on-C_off, M_on-C_on, M_off-C_off,
  M_on-M_off and the per-deal interaction (M_on-M_off)-(C_on-C_off), each with the copies-mean interval; compute the
  interaction (shop04's `attribution.py:25` hard-coded zero). Win panel: M_on and C_off, deals 400000-402999, per-copy
  Wilson, pooled descriptive, never `--record` into the 300-deal CSV. Checkpoint rows state their mask mode. Nothing
  selects a copy or checkpoint.
- Acceptance and provenance (r1.6): the arm-A replay runs into a new output and cache directory (no cached games),
  checks all 900 unique deals and compares gameplay fields and events, not only blinds; guard version in every arm's
  identity, AM/AR settings in theirs. Offers as keys and costs need a new light logging path (passing `offers=` runs the
  shadow C valuation, `rust_scripted_shop.py:967-988`); prove logging on/off gives identical traces; offer records carry
  visit, step and offer identity. No claim of "upgrades found" from keys and costs alone.
- Costs and provenance (r1.6): size from `scripts/machine.py`; a short throughput smoke after the module rebuild; record
  actual costs. The freeze spells out milestone counters, per-copy start hashes and history (shop04c_s2's recovery),
  stop and recovery rules and the new module hash. Advisor round after each finished run and evaluation; a completion
  wake signal plus the heartbeat.
- Carry-forward (r1.7): passive Spectral recording in every panel; the corrected bug draft reviewed by Sol before the
  owner posts it; no pushes.

- From Sol plan r2 (non-blocking, before freeze): (a) disclose that step 1 tests AM at inference on existing copies, that
  a failure does not show a trained AM cannot help, and that step 2 is a gate-selected continuation on reused panel deals,
  not independent confirmation; (b) freeze the row mapping M_on `shop05m_sK+shopAM`, M_off `shop05m_sK`, C_on
  `shop05c_sK+shopAM`, C_off `shop05c_sK` (plus checkpoint identifiers and mask modes) and validate that each contrast
  reads the intended rows; (c) keep the old shop04c comparison files, specify the compared gameplay and ordered event
  fields (excluding only documented timing/provenance), and check new against old before any baseline row is
  overwritten; "900 unique deals" = 900 (copy, deal) pairs, each copy exactly 100000-100299; (d) the budget enumerates
  primary, attribution, checkpoint and win-panel jobs plus gates and the throughput smoke; actual costs recorded.

## 5. Threads

- Build thread (Opus 5.5, medium; this plan): steps 0-4 above, then launches its own run thread for step 2 if the
  branch says so. Steers, never queue.
- Questions thread (this one) settles once the build thread is launched and this plan is committed.

## 6. Not in this pass

No scored shop (round 5 Q3r branch not triggered), no late-game starts, no Spectral arm or pack rules, no Ghost Deck, no
reward change, no port-backlog work, no pushes, no posting of the bug report by an agent, no Fable sub-agents.

## 7. Costs

Step 0-2: a day of build at most, under 1 h of Mac panel time. Step 1: 9 panel jobs (3 already counted in acceptance),
about 30 min on 12 workers. Step 2: about 1 h training, about 2 h of panels and win panels.
