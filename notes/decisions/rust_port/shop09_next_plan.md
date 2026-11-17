# shop10 plan: continue the shop04c copies under obs v2 (the 6b continuation), then read them on v2

Status: **r3, Sol plan r3 AGREE; awaiting the owner's explicit approval.** The owner approves this plan explicitly before anything is built, trained or run.

Sources:
- Owner round 11 (`owner_questions.md` "Round 11: shop09 escalation", answered 13 Nov 2026, about 20:08 SGT):
  - Q1 Train first, which permits training for this pass;
  - Q2 base = v2 copies, with two readouts;
  - Q3 the Mac is back;
  - Q4 keep 3 x 300 and the rule shape;
  - Q5 the 2x2 measurement next.
- The shop09 result (`rust_port/shop09/results/README.md`).
- Round 10 6b.

Pass name: **shop10**. Run names: `shop10v_sK`, where `v` means "continued on obs v2". The questions thread "shop09
escalation questions" wrote this plan. A new build thread made from the approved plan builds it. Paths without a
prefix are under `notes/decisions/`.

## 1. Facts (each checked against the code or data; Sol plan r1 finding 11 audited F1-F12)

| # | Fact | Evidence |
|---|---|---|
| F1 | shop09 played the shop04c finals (trained on v1) under obs v2. D (AO) = -0.107 +/- 0.263 (CI -0.369 to +0.156). Validity PASS. The frozen rule says ESCALATE_TO_OWNER. The six v2 cells `shop04c_sK+ov2` and `shop04c_sK+ov2+shopAO` are recorded in `data/jackdaw_0.2.3/per_seed.csv:27002-28801` | `rust_port/shop09/results/README.md`; `rust_port/shop09/results/readout/readout.txt` |
| F2 | The trainer supports a v2 warm start. `--init-from` makes a new run folder and records the start zip's sha256. `--obs-version v2` works on the native route only; it refuses a module without obs v2 and writes `obs_version`, `obs_v2_version`, `s9_seed` and `v2_digest` into the provenance. A `--resume` must repeat the version it was launched with. The provenance labels this continuation's version, not the lineage's history | `scripts/train_ppo_baseline.py:294,332,357-358,369-373,432-436,463-468,568-587` |
| F3 | The control recipe is shop05c / shop08c: `--init-from shop04c_sK/final.zip --shop-actions --discard-menu --actions 640 --seed-in-prefix --native --native-threads 4 --resume-lr 1e-4 --resume-ent-coef 0.01 --n-envs 5 --torch-threads 2 --timesteps START+1000000 --seed K`. START is each zip's own counter: s1 and s3 3,003,392, s2 3,002,992. A copy ends at START + 1,000,960 (391 rollouts of 2,560). **Gates:** untrunk, update health and stop S1-S3 at START + 250k / 500k / 750k. Health is active only through +500k. On the final, **only untrunk is a gate**; S1-S3 there are a mandatory readout, not a stop. The lane needs pass records for every milestone gate plus final untrunk | `rust_port/shop05/preregistration.md:182-195`; `rust_port/shop08/preregistration.md:224-228`; `scripts/shop08_mac_lanes.sh:228-240`; `scripts/shop02_checks.py:195-217` |
| F4 | `shop08c_sK` is shop04c_sK's plain +1M v1 continuation under that recipe (swaps masked), on the shop08 module a29e497e. With AO it measured +0.166 (h 0.325, CI -0.159 to +0.490) against shop04c (v1). Its finals are pinned in `rust_port/shop08/results/training/finals_shop08c.sha256`. Production training took about 22 min for 3 copies side by side, at 761-766 steps/s (the 102,400-step smoke ran at 786-790) | `rust_port/shop08/preregistration.md:47-65,477-481`; `rust_port/shop08/results/eval/RESULTS.md:44`; `rust_port/shop08/results/training/control_arm_summary.md:6-14` |
| F5 | Each worker's unseeded training deal names are `TRAIN<seed>x<worker>` plus its local reset counter. A v2 copy with seed K and the same worker layout replays the same ordered deal names as `shop08c_sK`, but its trajectories differ: actions, episode lengths, the table RNG and resets change how many deals each worker reaches. A recovery builds a new environment and restarts the counters. As in shop08, the continuation also replays deal names that the shop04c lineage met, and the panel has already shaped this line of work | `scripts/train_ppo_baseline.py:439-446,535-537`; `native/crates/balatro_native/src/env.rs:196-208`; `rust_port/shop08/preregistration.md:206-214` |
| F6 | The shop09 module matches the shop08 module on the golden records: H4 golden_nat is IDENTICAL on 1,582 records. That is regression evidence, not proof that every state matches. Besides removing private information, v2 also changes these: it withholds some public information during gated blinds, changes the discard sample (L1), changes Stone candidate handling, drops times_played (L6), and reseeds the table RNG at every reset (S9), so oversized action tables can offer different actions. The Python, torch and platform versions may also differ from shop08c's | `shop09_plan.md:17-37,135-141`; `native/crates/balatro_native/src/native.rs:148-158`; `rust_port/shop09/preregistration.md:254,297-303`; `rust_port/shop08/results/training/manifest_shop08c_s1.json:45-73` |
| F7 | Registry: `TRAINED_OBS_VERSION` lists only `shop04c_sK/final.zip` (v1). `rust_shop_panel.identity` refuses a v2 identity for an unlisted model. `reevaluate.ROWS` has only `shop04c_sK+ov2` | `scripts/reevaluate.py:151-160`; `scripts/rust_shop_panel.py:151-158` |
| F8 | `obs_version.check_pair` always refuses a pair whose trained versions differ, before it considers its pinned-v1 evaluation exception. Both readouts compare v2-trained copies against v1-trained copies, all played on v2 | `scripts/obs_version.py:77-119`; `scripts/shop09_check.py:54-65,307-308` |
| F9 | `scripts/shop08_mac_lanes.sh` accepts only RUN = shop08c or shop08r. It requires `PY` and `MODULE_SHA256` and checks the imported module's hash. It takes the budget, gate spacing, threads and restart flags from environment variables. The separate launcher (`rust_port/shop08/build/launch_mac.sh`) enforces the frozen commit, a clean checkout, the freeze hashes, the start-model hashes, the run folder and the interpreter path. The lane's `RECOVER` has no recovery limit, and the trainer records recoveries without capping them | `scripts/shop08_mac_lanes.sh:38-64,151-178,202-206`; `rust_port/shop08/build/launch_mac.sh:18-36,60-65`; `scripts/train_ppo_baseline.py:588-592` |
| F10 | A trained arm against its base reads to about +/-0.3 (a planning estimate). Earlier plain continuations: shop04c minus shop03 +0.366 (h 0.316); shop08c+AO minus shop04c+AO +0.166 (h 0.325) | `rust_port/shop04/results/verdicts.txt:11-19`; F4 |
| F11 | The v2 panel ran 6 cells x 300 in 25 min 52 s on 9 workers, with the shadow v1 and exposure counters (measured). On a non-panel smoke the v2 job took about 1.8x the v1 job. The clean-clone regression's "about 1.5-2 h" is a projection from earlier passes. Native v2 training speed has not been measured | `rust_port/shop09/results/README.md:144-149`; `rust_port/shop09/preregistration.md:265-269`; `shop09_plan.md` section 8 |
| F12 | The Mac pause is lifted (owner, Round 11 Q3). `~/jru/shop09_run` (results.json 49e9ce1f, ckpt, clone) still waits for removal, which the shop09 build thread owns | campaign 08:48Z, 12:08Z; Round 11 Q3 rule |

## 2. What and why

- **What.** Continue the three v1-trained shop04c finals for +1M steps each under obs v2. The recipe is shop08c's, with
  `--obs-version v2` added and nothing else changed. The results are the `shop10v_sK` finals: a v1-trained lineage,
  continued for +1M on v2, and evaluated only through v2 (public) inputs.
- **What this does not do.** It does not erase the lineage's v1 history; the owner chose a continuation, not a new
  lineage (round 10 6b, round 11 Q1). From here on, the network's inputs are honest, every later gain is measured
  through that interface, and the training inputs are honest as well.
- **Why.** Every model the project has trained so far trained only on v1 inputs. A policy that keeps training on
  hidden information cannot stand behind a win claim (AGENTS.md goal 2).
- **How this serves the win rate.** Every later gain (LH, AO, a better shop) is measured on these copies. Measured on
  an honest interface, those gains can count toward a real win rate.
- **Base.** The `shop10v_sK` finals become the base for the LH v2 + AO 2x2 measurement, whatever R1-R3 show (round 11
  Q2, fixed before any data). The only exception is section 6's stops.
- **Hypothesis** (stated in advance, not a gate):
  - R1 is above zero: the continuation recovers the v2 drop and adds the usual +1M gain.
  - R2 is near zero.
  - Neither readout is expected to resolve at about +/-0.3.

## 3. Design

| | `shop10v_sK` (new, trained) | Comparator (i) | Comparator (ii) |
|---|---|---|---|
| Model | `shop04c_sK/final.zip` (sha256 `rust_port/shop05/start_models.sha256`) + 1M on v2 | the shop04c finals, untrained | `shop08c_sK/final.zip` (sha256 `finals_shop08c.sha256`) |
| Training | F3's recipe + `--obs-version v2`, seed K | none | none (shop08) |
| Evaluated | v2, arms A and AO, greedy, 300 panel deals | recorded in shop09 | v2, arms A and AO (6 new cells) |

- **Panel.** 12 new cells, all on obs v2:
  - `shop10v_sK+ov2` and `shop10v_sK+ov2+shopAO`;
  - `shop08c_sK+ov2` and `shop08c_sK+ov2+shopAO`.

  The run uses `rust_shop_panel.py --arms A AO --export-arm-a`, with exposure counters on as in shop09 and workers
  from `scripts/machine.py`.
- **Registry.**
  - `TRAINED_OBS_VERSION` gains `shop10v_sK/final.zip: v2` and `shop08c_sK/final.zip: v1`.
  - For `shop10v`, the panel identity refuses a registry entry that disagrees with the training manifest's
    `obs_version`.
  - `reevaluate.ROWS` gains the `+ov2` rows, panel-only like shop09's.
- **Readouts.** All descriptive, with no verdict labels and no base gate:
  - **R1, the deployed system against its v2 starting point:** `shop10v_sK+ov2+shopAO` minus
    `shop04c_sK+ov2+shopAO`. It mixes the extra training with adaptation to the v2 recipe.
  - **R2, at equal budget:** `shop10v_sK+ov2+shopAO` minus `shop08c_sK+ov2+shopAO`, both deployed on v2. It removes
    the extra-training difference. It still includes every v2 change in F6 (gates, L1, Stone, L6, S9) and the
    build/runtime differences. **Neither R1 nor R2 estimates reliance on private information alone.**
  - **AO.** AO is the same fixed rule on both sides of R1 and R2, but it acts on different learned shops and boards.
    So the AO contrasts compare deployed systems, not policies alone.
  - **R3:** R1 and R2 on arm A. These describe the policy without AO.
  - **How each R1-R3 contrast is computed:** copies-mean, deal-paired, with the 95% CI over the 300 deals
    (`logs/shop01c_primary.py` formula). Each prints D, the 95% CI, the half-width h, per-copy lines and wins. It also
    prints "descriptive; no decision rule; no base gate" and, for scale only, the boundary at which a shop09-style rule
    would have fired: the lower CI end below -0.3 means D < h - 0.3 (equality does not fire). That boundary is marked
    inapplicable to this pass (round 11 Q4). The CIs are deal uncertainty, conditional on these three copies.
  - **R4, diagnostics** (counts and curves, no CIs):
    - exposure counters;
    - training curves (entropy, critic, training blinds at the gates);
    - the final S1-S3 readout;
    - where games end (ante and blind histogram, the tail), and shop actions;
    - a loophole review (stalling, idle actions, masked actions).
  - **Not read:** `shop08c` on v2 against its own v1 rows. That pairs v1-evaluated rows with v2-evaluated rows, which
    would need a second exception. The owner approved two readouts.
- **Version exception (F8): opt-in, identity-bound, deny by default.**
  - `check_pair` keeps refusing different trained versions by default, for every existing caller.
  - It gains a separate, explicit capability argument. Only `shop10_check.py` passes it, and only after validity.
  - The capability admits a pair only when all of these hold:
    - eval v2 on both sides;
    - trained v2 against trained v1, exactly;
    - the same copy K and the same arm;
    - the pair is in the frozen allow-list (the R1-R3 pairs);
    - the same frozen v2 digest;
    - both full expected identities pass the readout's pin chain.
  - `allow_pinned` is not widened.
  - Refusal tests: cross-copy, cross-arm, reversed version labels, unexpected versions, a changed digest, a changed
    model hash, a missing version, a name/provenance mismatch, and an unlisted pair. Positive tests: each allowed
    pair.
- **Validity first,** as in shop09:
  - each cell has 300 games, deals 100000-100299 once each;
  - masked_taken 0, no dead ends, no truncation;
  - identity equal to the pinned expected identity;
  - AO accounting as `shop07_check.py:173-200`;
  - results hashed before recording, and `--record-from` reads the validated bytes, as in shop09.
- **Training gates** exactly as F3 (shop08c's convention, stop variant `--s2-noswap control`). A fired milestone gate
  or a failed final untrunk stops that copy.
- **Warm start from a v1 zip.** `--init-from` loads the shop04c final through `load_for_resume` with the v2
  environment attached. The observation space is built by the same constructor for v1 and v2. It depends on the
  action, discard, shop and swap settings, not on the obs version (`scripts/native_env.py:40-55,64-83`;
  `scripts/native_vec_env.py:119-140`). Shop09 H7 also holds. No zip migration or architecture change is expected.
  The load keeps the optimizer state and the inherited counter, and sets lr and entropy explicitly. The smoke
  (section 4) demonstrates the load, the updates and a recovery.
- **Launcher and recovery.**
  - `scripts/shop10_mac_lanes.sh` copies `shop08_mac_lanes.sh` with these changes:
    - RUN = shop10v;
    - `--obs-version v2` on both the fresh and the `--resume` command;
    - the module pin;
    - logs under `logs/shop10/`;
    - **one recovery per copy, counted before the attempt.** Under the per-copy lock, and before it spawns the
      `--resume` trainer, the lane writes a durable attempt file (`RUN_sK.recovery_attempt`). A second attempt file
      refuses to start and leads to the stop in section 6. This holds even when the first attempt crashed before the
      trainer appended to `manifest.recoveries` (`train_ppo_baseline.py:568-592` appends only after a successful load).
      When the load succeeds, the attempt file is reconciled with the manifest entry.
  - **A frozen launcher `rust_port/shop10/build/launch_mac.sh`**, one policy, *refuse, then pass fixed values*:
    - **Preflight checks:** the frozen commit, a clean checkout, the freeze hashes, the start-model hashes, the module
      hash, the interpreter path, the run folder, and `scripts/machine.py` before three lanes start.
    - **Refusals at production entry:** it refuses to start if any smoke or recipe override is set in its environment
      (`LANE_STEPS`, `GATE_EVERY`, `NENVS`, `TORCH_THREADS`, `NATIVE_THREADS`, `ALLOW_RESTART`).
    - **Fixed values:** it passes the frozen recipe values to the lanes explicitly, under `env -u` as shop08's
      launcher does (`rust_port/shop08/build/launch_mac.sh:60-65`).
    - **Recovery** is a separate, explicit one-copy command (`launch_mac.sh recover K`). It runs the same preflight and
      is subject to the attempt-file limit.
    - **`DRY=1`** is implemented in this launcher; it is not inherited. It runs every check and prints every command,
      then exits **before** any nohup, caffeinate, trainer or panel process starts. Stub children test this.
- **Pins, in two stages.** The `shop10v` model hashes exist only after training.
  - **Stage one (the freeze):**
    - the recipe, gates, readouts and allow-list;
    - the full expected identities of the six `shop08c_sK+ov2` cells, from `finals_shop08c.sha256`;
    - templates for the six `shop10v` identities: every field except the three model hashes;
    - the v2 digest `7d6e2895`, unchanged;
    - an immutable reference manifest of the six recorded shop09 cells: per_seed row hashes and `identity.json`
      hashes.
  - **Digest safety.** The v2 digest hashes `V2_SOURCES` and the native crate sources (`scripts/public_view.py:438-460`).
    None of the files this plan edits is among them: `obs_version.py`, `reevaluate.py`, `rust_shop_panel.py`, the lane
    and launcher, `shop10_check.py`. A change to a digest file needs an amendment.
  - **Freeze check for the shop09 cells.** Regenerate their identities and compare like with like: the recorded
    `identity.json` adds `model` and `thresholds`, and those are removed before the comparison
    (`scripts/shop09_check.py:73-77`). A mismatch is diagnosed first. If it is only a version or provenance artefact
    and the engine, flags and AO are unchanged, the six cells are re-run (about 26 min) as a new, separately named
    reference, chosen and bound before training. The original manifest stays unchanged. A changed engine, AO or flags
    is not repaired by a re-run; it goes to the owner.
  - **Stage two (after training, before the panel).** A recorded, reviewed finals check (as
    `rust_port/shop08/results/eval/finals_check.txt`). It may only insert the three `shop10v_sK/final.zip` hashes into
    the frozen templates. First it requires, per copy, that these match the frozen recipe:
    - the manifest's `init_from` hash, the seed, the v2 version and digest, and the effective lr and entropy;
    - the module pin and START;
    - **the final counter, by a rule frozen now.** Let T = START + 1,000,000 and B = 2,560, the frozen loaded
      `n_steps x n_envs` (5 envs x 512).
      - Without a recovery, the final counter is START + 1,000,960.
      - With the one permitted recovery from checkpoint counter C <= T, it is C + B x ceil((T - C) / B). This covers
        C = T: a crash after the last milestone save but before the final save.
      - C must be the latest completed milestone checkpoint, with its hash and sidecar, the original milestone anchor
        and the recovery manifest entry.
      - The recovery must use the same recipe, runtime, module and digest, and every original production gate is
        still required.
      - An unexpected extra learning step or an early final refuses;
    - every gate pass record;
    - the recovery history.

    There is no checkpoint selection and no substitution: the final is `final.zip`.

## 4. Acceptance before the freeze

1. **Unit tests** (written first):
   - registry and panel-identity refusals (manifest version against the registry);
   - the `check_pair` capability and every refusal in section 3;
   - the readout tool on synthetic rows: equal rows give 0; a missing copy or deal is refused; h and D < h - 0.3 are
     printed;
   - the stage-two finals check: one wrong field refuses. Fixtures for: a wrong recovered final counter, a
     non-latest or substituted checkpoint, a changed target or rollout size, and a changed recovery recipe;
   - the lane's recovery limit: a successful recovery; a second attempt refused; a first attempt that fails before
     the manifest append still uses up the allowance;
   - the launcher: each override refused, and `DRY=1` exits before any child starts (stub children);
   - failing gate checks, on fixtures.
2. **Lane smoke** in an isolated clone (no production weights or rows):
   - three lanes side by side, `LANE_STEPS=102400 GATE_EVERY=50000`, as shop08's A6 (`rust_port/shop08/preregistration.md:477-490`);
   - every milestone gate and the final untrunk pass, with pass records;
   - the manifest carries `obs_version v2` and v2 digest `7d6e2895`;
   - steps/s is measured under three-lane contention and compared with shop08c's 786-790 in the same smoke setup;
   - one smoke copy is interrupted and recovered through the recovery command. The checks: the anchor is restored;
     the gates are still required; the recovery is recorded in the manifest; the final counter equals the frozen
     rule's value for its C; a second attempt is refused.
3. **Identity and readout smoke, in two parts.** Production validity and the pair capability stay strict.
   - **(a) Real jobs on 10 non-panel deals, in isolated output:**
     - a smoke `shop10v` checkpoint's identity reads trained v2 from the manifest;
     - a `shop08c+ov2` identity reads trained v1;
     - smoke validity, with the deal range as a parameter, passes;
     - `--record-from` keeps the bytes;
     - the production readout refuses non-panel deals, as expected (shop09 did the same:
       `rust_port/shop09/preregistration.md:260`).

     Smoke identities are bound separately from production ones.
   - **(b) Synthetic 3 x 300 panel inputs run the whole chain:**
     - the stage-one and stage-two pins, validity, and R1, R2 and R3 against both comparator sources;
     - h and the D < h - 0.3 line;
     - every refusal path.
4. **Launcher dry run** (`DRY=1`) at a named candidate freeze commit and hash set, before the formal freeze: the
   preflight passes; a leftover override is refused; no child starts.
5. **Clean-clone regression** at the last code commit:
   - the module is built from scratch;
   - H4 golden_py and golden_nat are IDENTICAL;
   - all suites pass as at the shop09 freeze;
   - the v2 digest is unchanged.
6. **Reviews:** `review-diff`, then a fresh Sol code review, then a fresh Sol freeze review. Each passes on AGREE with
   no open objection, at most 3 rounds, then the owner.

## 5. Build and run steps (new build thread; Mac via `ssh mac`, Linux for git and edits only)

0. **Pick-up:**
   - a start row in the campaign log;
   - the Mac state: `~/jru/wt_launch` clean, and the shop04c and shop08c finals checked against their sha256 files;
   - a heartbeat (about 2 h);
   - every long job durable, with a completion wake.
1. **Blast radius** on: the trainer's v2 and resume path, `obs_version.py`, `reevaluate.py`, `rust_shop_panel.py`, the
   readout tool, the lane and the launcher.
2. **Tests first** (section 4.1).
3. **Code:**
   - the lane, the launcher and the registry rows;
   - the `check_pair` capability;
   - `scripts/shop10_check.py`: validity, stage-one and stage-two pins, the R1-R4 readouts from the validated results
     file, and `--record-from` as shop09.
4. **Smokes and the regression** (sections 4.2-4.5).
5. **Reviews:** `review-diff`, then the Sol code review.
6. **Pre-registration** `rust_port/shop10/preregistration.md`:
   - sections 2-3 verbatim;
   - the commands, the module and v2 digests, START per copy;
   - the measured v2 steps/s;
   - the allow-list, the stage-one pins and the disclosures (F5, F6, section 3's readout wording).

   Then the Sol freeze review and the freeze row.
7. **Training:** a run thread "shop10 training" (one thread per batch):
   - the frozen launcher, three lanes, nohup + caffeinate, a completion wake;
   - the gates per F3;
   - the stage-two finals check;
   - an advisor round on the training curves;
   - the result to the build thread.
8. **Panel:** a run thread "shop10 panel":
   - the 12 cells, validity, the record from the validated file, the readouts;
   - the Sol post-evaluation review;
   - the result to the build thread.
9. **Write-up:**
   - a lab-notebook entry: what the continuation changed, R1-R4 in section 3's wording, what they do not mean, and the
     failure analysis;
   - the README row;
   - the results page rebuilt and published;
   - both URLs to the owner.
10. **Close:**
    - the Mac checkout restored (round 6 Q8 b);
    - heartbeats deleted;
    - the handoff rewritten;
    - a questions thread for the 2x2 measurement plan (LH v2 + AO on `shop10v`, all four cells on v2);
    - threads settled once their evidence is committed and pushed.

## 6. Stop rules and outcomes (fixed now)

- **What the training gates are for.** They stop broken training: a stall, a frozen trunk, unhealthy updates. They
  decide nothing about the base.
- **When a copy stops.** A fired milestone gate, a failed final untrunk, a second crash (a recovery beyond the one
  allowed), a failed stage-two check or an invalid panel cell stops that copy. The thread comes back to the owner
  before any readout or measurement. The evidence is kept, and a rerun needs a reviewed amendment. There is no
  substitution and no two-copy result.
- **When all three copies train and validate:** the `shop10v` finals are the base for the 2x2. R1-R4 are reported,
  whatever their sign or size, in section 3's format.
- **Loopholes.** A loophole is written up as a failure, not a result.

## 7. Cost (Mac; projections, not caps)

| Item | Projection | Basis |
|---|---|---|
| Build, tests, smokes, reviews to freeze | about 4-8 h of thread time; about 2.5-3.5 h of Mac time | lane smoke about 10-15 min (shop08 A6: 102,400 steps x 3 lanes); recovery smoke; clean-clone regression about 1.5-2 h (projection, F11) |
| Optional re-run of the six shop09 reference cells | about 26 min | only on the freeze-check branch in section 3 |
| Training: 3 copies x 1M, three lanes | about 22-35 min | 22 min on v1 (F4); v2 speed from the smoke |
| Panel: 12 cells x 300 on v2 | about 50-55 min | 6 cells in 26 min (F11) |
| Total Mac time | about 4-5 h | round 11 said about 3-4 h; the longer smoke, the recovery test, the identity checks and 12 panel cells (not 6) add about 1 h |

- A v2 training slowdown past 2x is reported in the pre-registration. It is not a stop.
- No reward terms. No LH run in this pass. No change to the panel or to the number of copies (round 11 Q4).

## 8. Risks

- **v2 training speed is unknown.** The smoke measures it.
- **The training deals overlap shop08c's (F5).** The ordered deal names are shared but the trajectories are not, and
  the deals reuse the parent lineage's. This is disclosed; it is not fresh-deal or unseen-panel evidence.
- **The module and runtime differ from shop08c's (F6).** H4 regression evidence only; the difference is disclosed.
- **R1 and R2 will probably not resolve (F10).** The base does not depend on them.

## 9. Not in this pass

- The LH v2 + AO 2x2 (next plan).
- Learned reordering (parked).
- Changing the copies or the panel.
- Late-game starts.
- Any reward term.

## 10. Review history

- **Built-in advisor (Fable), r1.** The advisor's points and what was done:
  - two-stage pins;
  - the six shop09 reference cells pinned;
  - the extra shop08c v1-against-v2 readout dropped, because it would need a second exception;
  - notes on resume and init-from;
  - the answer time corrected;
  - the cost difference stated;
  - the win-rate sentence added.
- **Sol plan r1 (`rust_port/advisor/shop10_plan_sol_r1.md`): DISAGREE.** Findings 2 and 3 were blocking; both were
  checked against the code and confirmed.
  - **2.** Only untrunk gates the final; final S1-S3 are a readout; health is active only through +500k
    (`shop08/preregistration.md:224-228`, `shop08_mac_lanes.sh:228-240`). F3 and section 6 are corrected.
  - **3.** A 20k smoke cannot exercise the gates. Replaced by shop08's A6 smoke setup plus a recovery test.
  - **Should-fix items, all applied:**
    - 4: R2's wording, F6's list of v2 changes, and AO as a deployed-system contrast;
    - 5: F5 qualified, with the parent-deal reuse disclosed;
    - 6: stage-two templates, three models (not six), 1,000,960, the shop08c finals pin, and a diagnose-first rerun
      branch;
    - 7: an opt-in, identity-bound capability;
    - 8: a frozen launcher, the preflight, override clearing and the recovery count;
    - 9: the readout format, with D < h - 0.3 for scale only;
    - 10: lineage wording.
  - **Notes 11-13:** F4 and F11 labels corrected (smoke against production steps/s; measured against projected);
    costs updated.
- **Sol plan r2 (`rust_port/advisor/shop10_plan_sol_r2.md`): DISAGREE.** r1 findings 2-5 and 7-13 were RESOLVED.
  Two new blocking findings, both confirmed against the code:
  - **3.** The recovered final counter was "the recorded value". It is now frozen as C + B x ceil((T - C) / B), with
    the checkpoint bound and refusal fixtures added.
  - **4.** A 10-deal readout cannot pair with the 300 panel references (`shop09_check.py:627-668`; shop09 prereg
    `:260`). Acceptance is split into real non-panel jobs, with the readout expected to refuse, and synthetic 3 x 300
    inputs for the whole chain.

  Should-fix items, applied:
  - **5.** One launcher policy (refuse overrides, pass fixed values), a separate recovery command, and `DRY=1`
    implemented and tested at a candidate freeze commit.
  - **6.** A durable recovery-attempt file written before the spawn, with a fixture for an early failure.
- **Sol plan r3 (`rust_port/advisor/shop10_plan_sol_r3.md`): AGREE**, no open objection. r2 findings 3-6 are RESOLVED. One should-fix item is carried into the build:
  - **6.** The lane smoke recovers through an isolated smoke profile with its own short-budget configuration and
    pins. It runs the same recovery and attempt-counting code and checks the counter against T_smoke = START +
    102,400, B = 2,560. Production keeps the +1,000,000 target and the override refusals. The build must also check
    the loaded rollout size (`n_steps x n_envs`), not the CLI default. This is shown in the code and freeze reviews.
