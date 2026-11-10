# Amendments to the frozen plan (`notes/decisions/advisor/jackdaw_rust_upgrade_plan.md`, sha256 3ea36fa8…1d1be)

The frozen plan file stays unchanged. Each amendment below names its source and the plan text it changes.

## A2 (owner, 9 Nov 2026): Stage 5 on the Mac without waiting for shop03; the Mac for any stage

- **The owner's answer:** "yeap you can do that, if required, you can start work on the Mac evens before stage 4 if
  required if the linux dev box is busy with another Balatro project and the threads are all full".
- **What changes:** the stage table says Stage 5 runs "after shop03 closes" (plan:162), and "Stage 5 waits for shop03's
  close" (plan:168).
  - Stage 5 now runs on the MacBook as soon as Stage 4 passes, even if shop03 is still running on the Linux box.
  - Any stage may use the Mac when the Linux box is busy. Stages 0-4 already do.
- **What does not change:**
  - Stage 5 still needs Stage 4 passed. It uses Stage 4's candidate install and provenance checks.
  - The council still reviews every stage.
  - The usual rules for panel replays and `data/` still hold. The Stage 5 rows go to `data/jackdaw_0.2.3/` on the
    branch.
  - No CSV-writing script (`scripted_shop.py --record`, `reevaluate.py`) runs while shop03's main checkout is writing
    its own CSVs, unless the two write different files. This is checked before Stage 5 launches.
  - shop03 and `main` are not touched.

## A3 (owner, 9 Nov 2026, about 17:50 SGT): score API on the Mac now; scope extended to shop boards

- **The owner's answer:** "Yes to both". The two questions:
  1. install Rust on the Mac now and move the score API's heavy checks there;
  2. extend the score API to the shop's what-if boards, as a second step once the first part is proven.
- **What changes:**
  - The Mac install no longer waits for the fold-in. The score API build thread gets at most 4 Mac processes, in its
    own mirror `~/jru/wt_sapi`.
  - The score API scope grows from the Stage 2 menus to the Stage 3 shop boards (Valuation, `BoardSequence`,
    lookahead) as a second step. That step needs its own facts, advisor and plan, and the owner's approval before it is
    built.
- **What does not change:**
  - The shop-board step is additive: the `from_dict` pad route stays, and a capability check selects the new route.
  - Its oracle is Stage 3's recorded outputs.
  - The first part stays one upstream PR, as authorised. Whether the shop step joins that PR or becomes a follow-up PR
    is a question for the owner in the new plan.
- **Relayed to:** the score API build thread (`mcp:9edc5e71…`), with steer `jru-owner-scoreapi-mac-shop-1`.

## A4 (owner, 9 Nov 2026, about 18:10 SGT): the what-if computation entirely in Rust

- **The owner's words:** "build this same mechanic onto rust so that, we don't have to call the python engine even our
  own wrapper at all".
- **What changes:** after the first part's proof and council, the score API grows a batch call. Given a game and a list
  of combos (play menus, shop boards, lookahead nodes), Rust computes every what-if board and returns the fields, so
  Python only passes the request and reads the answer.
- **What does not change:**
  - It is additive, with the old route kept behind a capability check.
  - It must be bit-equal to Stage 2's and Stage 3's recorded outputs.
  - It needs its own facts, advisor and plan, and the owner's approval before it is built.
- **Relayed to:** the score API build thread (`mcp:9edc5e71…`), with steer `jru-owner-scoreapi-allrust-1`.

## A5 (owner, 9 Nov 2026, about 18:20 SGT): the port must match or beat 42404f6's speed

- **The owner's words:** "ensure that at the very least match or even better outperform the old python engine, because
  in addition to being faithful to the game I moved over to rust cause of the speed improvement that comes with rust".
- **What changes:** speed becomes a gate. The frozen plan said speed is not part of "done" (decision 16 in
  `stage2.md`). Now Stage 6 (switching `main`) requires the Rust port to match or beat 42404f6 on the same machine and
  with the same method:
  - **Main row:** steps per second of the training environments on checkpoint-driven play, using the run07_s1 and
    run10_s1 drivers from `stage2/build/c12/`. Random play does not count; it meets almost no random boards (Opus r1
    R2).
  - **Secondary rows:** shop C cost per visit and lookahead cost per decision. Stages 5 and 7 pay these.
- **Known gap:** the score API thread estimates run07 at about 550-650 steps/s after the first part, against 1,067 on
  42404f6. A5 is therefore not met by the first part alone. After the first part's gates, a checkpoint-driven run07 step
  is profiled end to end, to choose the next piece to move into Rust: the A4 batch call, the observation and feature
  encoding, or the wrapper.

## A6 (owner, 9 Nov 2026, about 18:20 SGT): fewer tests and less scaffolding

- **The owner's words:** "reduce the number of smoke tests and everything that you are doing, we have a lot of
  scaffolding and tests that we run, reduce the number of testing".
- **Cuts decided by the coordinator** (these remove duplication; no check of correctness is lost):
  1. One full gate run per stage, on the Mac. No Linux duplicate, and no coordinator rerun of a helper's full tests:
     the coordinator reads the Mac gate log and spot-checks one file.
  2. Builders run only their own test files before finishing. The full gate runs once, at stage end.
  3. A failing negative control written before each helper or unit test is no longer required. The mutation controls
     on the gate comparisons stay, because they stop a comparison from passing vacuously.
  4. Stage 3 step 13: the 26 old Stage 3 test files are not all ported. Only behaviour that no A or T gate covers is
     ported, with one table "old test -> covered by".
  5. Stage 3 step 12: lookahead + C T on 10 seeds instead of 30 (about 2.4 h per engine saved). Greedy + C stays at 30.
  6. Stage 4: the wrong-hash install check runs once per machine with one installer, and the Mac smoke test is a subset.
  7. The speed table becomes a gate deliverable (A5), not a footnote.
- **Not cut without the owner's answer:** rule 1, the exact match against 42404f6 on the A and T gates (owner question
  round, 9 Nov).
- Builders A and B keep their current briefs; their remaining test cost is minutes. The cuts apply from the steps 10-14
  brief and Stage 4.

## A7 (owner, 9 Nov 2026, about 18:20 SGT): reviews by GPT-6.1-Sol only

- **The owner's words:** "message everything that is using the council method currently to just switch over to the sol
  6,1 for the code review and not use opus anymore".
- **What changes:** owner rule 2 (two reviewers, both AGREE) becomes one reviewer, GPT-6.1-Sol (delegate_task `codex`,
  `gpt-6.1-sol`, reasoningEffort high, serviceTier priority). A stage passes when Sol says AGREE with no open
  objection. At most 3 rounds, then the owner. Finished Opus reviews stay on the record.
- **Reading applied:** every council and independent review, not only code reviews. The owner can narrow this.
- **Threads told** (9 Nov, about 18:25 SGT): the score API planning thread `mcp:e5c8a687…`, the score API build thread
  `mcp:9edc5e71…`, and the Spectral threads `mcp:ea9d8f15…` and `mcp:ccd17125…` (PR #45). This coordinator applies it
  from Stage 3's gate on.

## Owner answers, 9 Nov 2026, about 18:40 SGT (the A5-A7 question round)

- **Q3, speed gate timing: no wait.** "I say no to this, since I need to progress with this project as well."
  - A5 is amended: Stage 6 (switching `main`) does not wait for the speed gate.
  - The speed gate (match or beat 42404f6 on checkpoint-driven run07_s1/run10_s1 steps/s) becomes a precondition of
    Stage 7: no retraining campaign starts until it is met, or the owner waives it.
- **Q2, instruction files: yes.**
  - `~/.claude/AGENTS.md`, advisor option 2 and the no-Fable rule, now name GPT-6.1-Sol as the only reviewer.
  - The project `AGENTS.md` ("The advisor") and `notes/campaign_protocol.md` (step 2) say the same. These two are edited
    on this branch, so they reach `main` at Stage 6.
- **Q1, exact match: yes, with A8 below.** Rule 1 stays: bit-for-bit against 42404f6 on the A and T gates, and an
  unexplained mismatch blocks.

## A8 (owner, 9 Nov 2026, about 18:40 SGT): built for Rust, not copied from Python

- **The owner's words:** "ensure that the new engine that we are building for rust is optimised for rust and not
  copying everything over from python if something was written in a way that is only optimised for python".
- **What changes:** the port's code may take a different route from 42404f6's, as long as the outputs stay bit-equal.
  - Where 42404f6's code was shaped by the Python engine (whole-state dicts, deep copies, edit-and-reload), the port
    uses Rust's native routes: `clone()`, `preview_play`, the score API and its batch call, views over the live game.
  - Stage 3 decision 3 (one snapshot adapter per decision, close to 42404f6 line by line) is kept for code already
    built and for code where no native route exists yet. New code prefers native routes.
  - Each builder lists every place where it had to keep a Python-shaped pattern, with the reason and the native route
    that would replace it. That list feeds the speed work (A4, A5).
- **What does not change:** exactness (Q1), additive engine changes, and that each engine change is planned and
  approved before it is built.

## A6b (owner, 9 Nov 2026, about 23:00 SGT): trim the suite to the essential tests

- **The owner's words:** "trim the number of total test you are running to run only the most essential and necessary
  test cases ... feel free to push back if you think all of them are necessary".
- **Coordinator's position:** agree in part. The run time is not the cost (a full run takes about 2 minutes on 8 Mac
  processes); the hours go into generating proof data. The real costs of a large suite are maintenance, review time,
  and what lands on `main` at Stage 6. Some tests are essential: they are the only proof that the port matches
  42404f6, or that an admitted rule fix is real.
- **What happens:** one pruning pass after builder A finishes, before the steps 10-14 brief. An Opus helper does it;
  the Stage 3 Sol review checks it. The pass sorts every test into one of three tiers:
  1. **Gate (kept, runs at stage end and before the switch to `main`):**
     - the parity comparisons on recorded data (A, T and C);
     - one reproducer plus one switched-off control per admitted rule fix and per compat measure;
     - one mutation control per comparison harness.
  2. **Quick (a subset of the gate, a few minutes on 1 core):** what builders run while they work.
  3. **Removed:**
     - duplicate checks of the same thing;
     - wall-clock and CPU-time assertions (they test the machine, not the port);
     - the version-label tests;
     - prototype and one-off diagnostic tests whose result is recorded in the notes;
     - ported old tests already covered by a parity comparison.

     Each removal is listed in one table: test, then reason, then the test that covers it.
- **Not removed:** any check that is the only evidence for a gate item, a rule fix or a compat measure.

## A9 (owner, 10 Nov 2026, about 00:40 SGT): training on Rust first; optimisation and the rest follow

- **The owner's words:** "It's ok for the games to play out a little differently, what's more important is to
  implement all of the features and start training on rust. Optimisation and everything else can follow once we are
  actually retraining the seeds on rust. What's more important was to not start from scratch on the rust engine".
- **Taken as follows** (the reading of "not from scratch" is owner question Q1, 10 Nov):
  1. **Game-level divergence does not block.**
     - T replays, the checkpoint-driven splits (20 of 130 run07_s1 games) and Stage 3 step 12 are logged and
       classified later, after the first Rust training launch.
     - The per-decision A gates already built stay as they are. They pass and are cheap, and they are what lets an
       existing checkpoint see the same inputs on Rust.
     - One cheap check stays inside step 10: score API finding 780004 step 44, the same observation with a different
       action mask. A mask bug would change what the agent may do in training.
  2. **The speed gate is no longer a Stage 7 precondition** (A5 superseded). Speed work continues in parallel on the
     owner's yes (`score_api/plan_speed.md` step 1).
  3. **Cut to the first launch:**
     - builder A finishes steps 4-7 (shop C is needed);
     - step 10 is reduced to what the first campaign's recipe needs;
     - readouts are reduced to `evaluate.py` and the export scripts;
     - steps 11-13 (rest), step 12 (T) and the step 14 speed table are deferred;
     - the Stage 3 Sol review is one round;
     - Stage 4 is minimal;
     - A6b pruning is deferred to after the first launch;
     - Stage 5 (panel baselines) runs in parallel with the first campaign, not before it.
  4. **shop03 is not running** (fact, 10 Nov). It has waited since 8 Nov on owner question round 4 in the shop03 thread
     (`shop01_campaign.tsv`, last rows; only smoke folders in `runs/`). The earlier premise "shop03 keeps running in the
     main checkout" (rule 7, A2) was wrong. Nothing in the main checkout blocks Stage 6.

## A10 (owner, 10 Nov 2026, about 02:10 SGT): the first Rust campaign runs from this branch

- **The owner's answer** to the first-campaign plan round (`first_campaign/owner_answers.md`, b859c75): "Go with all
  your recommendation, but do you want to wait for the native rust build first?"
- **What changes:**
  - Stage 7's "first Rust campaigns on `main`" is no longer required. The first campaign is shop03:
    - a warm start from `shop02_s{1,2,3}/final.zip`;
    - a shop02x control on Rust;
    - a baseline of shop02_sK replayed on the Rust panel.
  - It runs from branch `jackdaw-rust-upgrade` with `py-rust023` and the official 0.2.3 wheel. If the training smoke
    measures below 30 steps/s per copy, the owner sees the number first.
  - On the Mac, training takes what the port threads leave: about 2 copies side by side.
  - shop03's round 4 (main checkout) is superseded. Its thread was told to stop.
- **The native build:** the campaign does not wait for it. If piece S (the shop rows) has passed its gates by the
  training smoke (plan step 4), the smoke is measured on both routes and the faster one is pre-registered. There is no
  switch after launch.
- **What does not change:**
  - Stage 6 still switches `main` later.
  - The campaign follows `notes/campaign_protocol.md`: pre-registration, a fresh GPT-6.1-Sol freeze review, stop
    rules.

## A11 (owner, 10 Nov 2026): Q11 answered A, the native env keeps going where the dict route's face-down checks would stop

- **The owner's answer**, given in the native-obs thread: "let's just stick to this", meaning option A, accept.
- **The question.** On a face-down hand (The House, The Wheel, The Mark, The Fish), the Python dict route runs
  `_check_rolls` and `_kept_in_round` (`scripts/rust_score.py`) after each trial play and raises `BoundsRouteError` if
  either check fails. The native env builds those boards with `set_roll_bound`, as it does for every hand, so it has
  nothing for those checks to verify.
- **The evidence.** The checks never fired:
  - 0 times in about 300,000 recorded steps, 4,115 of them face-down hand-play steps;
  - 0 times in 3,995 injected edge states.
  Wherever both routes produce a score, the scores are identical, including 1,440 injected low-roll searches.
- **The rule taken.** The native env's contract is "bit-equal wherever the Python route returns an observation". The
  checks are not ported. Recorded in `native_obs/build.md` (de2405d) and in the first campaign's pre-registration,
  variant B.
- **jackdaw 0.2.4** (upstream #47, #48) does not affect this campaign:
  - the native crate is pinned to cb107f4, and the campaign module c25bdbf6 is not rebuilt;
  - the official 0.2.3 wheel is not upgraded;
  - any upgrade comes after the campaign, with its own equality check.

## A12 (owner, 10 Nov 2026): Q10 answered: shop03 trains on the native route

- **The owner's answer**, relayed verbatim by the first-campaign thread: "Ok yes let's stick to the native".
- **The rule taken.** The first campaign uses the pre-registration's variant B:
  - shop03 and shop02x train with `--native`, on campaign module c25bdbf6 (`~/jru/native_obs/campaign/venv`, built from 7b436e5, native/ tree 12dde6fc);
  - each lane launches from a git bundle clone at the frozen sha;
  - the module is not rebuilt during the campaign.
- **Evaluation is unchanged:** the panels run on the official 0.2.3 wheel's dict route into `data/jackdaw_0.2.3/`.
- **This replaces Q4's engine choice for this campaign.** The official wheel stays the evaluation engine and the
  fallback. Linux stays off the native route until G6.
- **Next:** the `reevaluate.ROWS` edit, the fresh Sol freeze review, then the launch (campaign thread).
