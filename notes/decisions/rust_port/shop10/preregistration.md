# shop10 pre-registration: the shop04c finals continued +1M on obs v2 (shop10v_sK), read on v2

Status: **FROZEN** (freeze row in the campaign log, with this file's sha256 and `freeze.sha256`). The owner asked on
14 Nov 2026 (about 02:25 SGT) to cut testing to the minimum and start training at once; the Sol freeze review runs in
parallel with training and a blocking finding stops the panel (section 6). After the freeze
this file is not edited; changes are dated amendment rows in `notes/decisions/jackdaw_rust_upgrade_campaign.tsv`.

- Plan: `notes/decisions/rust_port/shop09_next_plan.md` (r3, Sol plan r3 AGREE), approved by the owner 14 Nov 2026 about
  00:29 SGT (`notes/decisions/owner_questions.md` "shop10 plan approval"). Owner Round 11: Q1 train first (training
  permitted), Q2 base = the v2 copies with two descriptive readouts, Q4 3 copies x 300 deals and the rule shape kept.
- Build thread "shop10 build" (mcp:d8d24530). Build evidence `notes/decisions/rust_port/shop10/{blast,build,pins}/`.
- No reward terms. No LH run. No change to the panel or the number of copies.

## 1. Sections 2-3 of the approved plan (verbatim)

### 2. What and why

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

### 3. Design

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

## 2. Fixed values (measured or pinned in the build)

| Item | Value | Source |
|---|---|---|
| Start models | shop04c_s1 4ef81db9..., s2 a7967a0a..., s3 1da68d9e... | `rust_port/shop05/start_models.sha256`; checked on the Mac at pick-up |
| START per copy | s1 3,003,392; s2 3,002,992; s3 3,003,392 (read by the lane from each zip) | F3 |
| Target, rollout | T = START + 1,000,000; B = loaded n_steps x n_envs = 512 x 5 = 2,560; final START + 1,000,960 (391 rollouts) | plan section 3 "Pins" |
| Recovered final | one recovery from the latest complete milestone C <= T: C + 2,560 x ceil((T - C) / 2,560) | plan section 3 |
| Native module (training) | `_native.abi3.so` sha256 a64713100c134368ddf360bf8a3bb3ddb236151253da72703b782fe4e5b26061, built 2026-11-13T16:36Z from bab6960 (clean clone), native tree b41afca8c4e682ee1e5788da1b560d391d0160ac, jackdaw 0.2.3+scoreapi.597d581 `_core` 1daf7510, venv `~/jru/shop10_work/module/venv` (Python 3.13) | `build/module_build.sh`, campaign row 16:3xZ |
| v2 digest | 7d6e289596972040c4f5ca082a0321488bdee785b700c3f759ca685051e50357 (unchanged from shop09) | module STATUS; `pins/v2_digest.txt` |
| Evaluation route | official jackdaw 0.2.3 wheel, venv `~/jru/venvs/py-rust023` (as shop09) | shop09 pre-registration |
| v2 training speed | 745-747 steps/s per copy, three lanes side by side, smoke profile (102,400 steps) on the Mac, against shop08c's 786-790 in the same setup: about 5% slower; one run per side; production projection about 22-23 min | `build/lane_smoke.md` |

## 3. Commands

Training (run thread "shop10 training", from inside the production run clone `~/jru/shop10_run` at the freeze commit
FREEZE; the launcher refuses unless it is that clone's own file):

    bash notes/decisions/rust_port/shop10/build/launch_mac.sh FREEZE start          # three lanes, copies 1 2 3
    bash notes/decisions/rust_port/shop10/build/launch_mac.sh FREEZE recover K      # only after a crash amendment row

Each lane runs `scripts/shop10_mac_lanes.sh shop10v K`, which trains

    $PY scripts/train_ppo_baseline.py --init-from runs/jackdaw_0.2.3+scoreapi.597d581/shop04c_sK/final.zip \
        --shop-actions --discard-menu --actions 640 --seed-in-prefix --native --native-threads 4 --obs-version v2 \
        --resume-lr 1e-4 --resume-ent-coef 0.01 --n-envs 5 --torch-threads 2 --timesteps START+1000000 --seed K \
        --run-name shop10v_sK

with gates (untrunk, health, stop S1-S3 `--s2-noswap control`) at START + 250k / 500k / 750k, untrunk on the final, the
final S1-S3 readout recorded, the loaded rollout size checked on every checkpoint and the final, and at most one
recovery per copy counted before the attempt (the attempt line lists the complete milestones; a recovery is refused
when the manifest already records one).

Stage two, after training and before the panel: `scripts/shop10_check.py finals --out E --report R` (a reviewed
record, as shop08's `finals_check.txt`). It verifies the stage-one pins, checks each copy against the frozen recipe and
counter rule (section 2), every gate pass record, the final S1-S3 readout record (`shop10v_sK.gates/stop_sK_final.readout`)
and the recovery history, then inserts the three final.zip hashes into the frozen templates (E).

Panel (run thread "shop10 panel"): `scripts/rust_shop_panel.py --agents shop10v_s1+ov2 shop10v_s2+ov2 shop10v_s3+ov2
shop08c_s1+ov2 shop08c_s2+ov2 shop08c_s3+ov2 --arms A AO --export-arm-a` on the 300 panel deals (100000-100299), workers
from `scripts/machine.py`, exposure counters on; then `shop10_check.py validity --expected E`, `record --data-out
data/jackdaw_0.2.3` (records only the bytes validity hashed, refuses a file named twice, an alias or a byte-identical
copy, and any job set other than the twelve cells once each), `readout` (R1-R4).

## 4. Allow-list and stage-one pins

Allow-list of the version exception (exactly these 12 pairs, K = 1, 2, 3): R1 `shop10v_sK+ov2+shopAO` vs
`shop04c_sK+ov2+shopAO`; R2 `shop10v_sK+ov2+shopAO` vs `shop08c_sK+ov2+shopAO`; R3 `shop10v_sK+ov2` vs `shop04c_sK+ov2`
and vs `shop08c_sK+ov2`.

Stage-one pins (`notes/decisions/rust_port/shop10/pins/pins.sha256`):

    # pins.sha256 (sha256 3bf6a1cce4aec7871fb72c209a0f0817824a503e026769cd53d7139cefa59e74)
    11947299e7832dd191d1e16bf8d78f926c1350f060031bed6d6d6e04e4c408bf  shop08c_expected.json
    65d0a2e3d1876dccf243574b565b7165dac3f11e8404b66cc2b7cf1baf145516  shop10v_templates.json
    48f534419841bcac48b0f98957109f04b0a4f386d1b55c363ed95dd66fd3b4d1  v2_digest.txt
    6c034567e36454720b8abaa6b9992ed6dca81f54e29717a86338b1930f01d6ca  shop09_reference_manifest.json

`shop08c_expected.json`: the full expected identities of the six shop08c_sK+ov2 and +ov2+shopAO cells (model hashes equal `finals_shop08c.sha256`). `shop10v_templates.json`: the six shop10v identities but the model hash (checked against the real lane-smoke models: equal but for the hash). `v2_digest.txt`: 7d6e2895. `shop09_reference_manifest.json`: per-cell per_seed row hashes and `identity.json` sha256 of the six recorded shop09 cells (R1 comparator). Every `shop10_check.py` subcommand verifies this chain first.

The six shop09 reference cells regenerate equal to their recorded `identity.json` (minus `model` and `thresholds`) and
to the shop09 expected file, before and after the build's edits (`pins/freeze_check_shop09*.txt`): no re-run.

## 5. Disclosures

- **Deals (F5).** The ordered training deal names equal shop08c_sK's, and the continuation replays deal names the
  shop04c lineage met. Trajectories differ. The panel has already shaped this line of work. This is not fresh-deal or
  unseen-panel evidence.
- **Module and runtime (F6).** The training module differs from shop08c's (a6471310 vs a29e497e). Besides removing
  private information, v2 withholds some public information in gated blinds, changes the discard sample (L1), Stone
  handling, drops times_played (L6) and reseeds the table RNG at every reset (S9). H4 golden records are regression
  evidence only.
- **Readout wording (section 3).** R1 mixes the extra training with adaptation to v2. R2 removes the extra-training
  difference but still includes every v2 change and the build/runtime differences. Neither estimates reliance on
  private information alone. AO contrasts compare deployed systems. The CIs are deal uncertainty conditional on these
  three copies. The D < h - 0.3 line is printed for scale only and does not apply to this pass.
- **Lineage.** The shop10v finals are a v1-trained lineage continued +1M on v2; the provenance labels this
  continuation's version only.
- **Build additions beyond the plan's letter (all stricter):** a fired `rollout_sK_<milestone>` gate stops a copy whose
  loaded n_steps x n_envs is not 2,560 (Sol r3 finding 6); the launcher also pins the native tree, uses a dedicated run
  clone, allows only shop04c_s1..3 and shop10v_* in its run folder, refuses leftover shop10v artefacts and RECOVER in its
  environment; the `record` step is a `shop10_check.py` subcommand bound to validity's sha256 instead of
  `rust_shop_panel --record-from`; one shop09 test (`tests/test_shop09_versioning.py`) accepts v2-trained shop10v rows,
  which the plan's registry requires.
- **Build additions from the reviews (stricter):** the production launcher refuses unless it is the production clone's
  own file (Sol code r1 finding 1); the final S1-S3 readout is written per copy and stage two requires it (review-diff
  r1 spec 4); every `shop10_check.py` subcommand verifies the stage-one pin chain first (spec 1); a smoke record needs
  `--smoke` and cannot write `data/jackdaw_0.2.3` (spec 2).

## 6. Acceptance record (plan section 4)

| Plan 4 item | Result | Evidence |
|---|---|---|
| 4.1 Unit tests | pass on the Mac at the final code: test_shop10_lanes 64 (1bbf7ce; lane and launcher unchanged since), test_shop10_check + test_shop10_registry + test_shop09_check + test_shop09_versioning 147 (686636c) | campaign rows 18:0xZ-18:1xZ |
| 4.2 Lane smoke | pass at f00997f: 3 lanes, gates +50k/+100k and final untrunk, manifests obs v2 / 7d6e2895 / a6471310, loaded rollout 2,560; copy 2 killed after +50k and recovered: expected final 3,106,752 written before, got 3,106,752; second attempt refused; v2 speed 745-747 steps/s (clean run) | `build/lane_smoke.md`, `build/smoke_r1/lane/` |
| 4.3a Identity smoke (10 non-panel deals) | pass at c9058b8 (= code of 686636c): pins verify, shop10v reads trained v2 from the manifest, shop08c v1, validity PASS, record keeps the bytes, production readout refuses non-panel deals, manifest without obs_version refused | `build/idsmoke_final/` |
| 4.3b Synthetic 3 x 300 chain | covered by tests/test_shop10_check.py (stage-one and stage-two pins, validity, R1-R3 against both comparator sources, h and the D < h - 0.3 line, refusals) | 4.1 |
| 4.4 Launcher dry run | at the freeze commit, in the production clone, before the start (recorded in the freeze row) | campaign log |
| 4.5 Clean-clone regression | partial, then stopped on the owner's instruction (14 Nov about 02:25 SGT: cut testing to the minimum and start training; AGENTS.md "Tests: the minimum, then run"). At 1bbf7ce: module rebuilt from scratch (b2acbea7, build-path dependent), E_fixtures and cargo pass, every Python suite passes except 6 cases of test_shop09_versioning under the module's scoreapi wheel, which compare against identities recorded on the official wheel (the same file passes 25/25 on the official wheel): an environment difference, not a regression. Golden records not run; this pass changes no native or observation code (native tree b41afca8, v2 digest 7d6e2895 unchanged) | `build/regression_1bbf7ce_STATUS.txt` |
| 4.6 Reviews | review-diff r1 (fixed); Sol code r1 DISAGREE (fixed), r2 DISAGREE (fixed), r3 AGREE. The Sol freeze review runs in parallel with training on the owner's speed instruction; a blocking finding stops the panel and goes to the owner | `advisor/shop10_code_sol_r{1,2,3}.md` |

## 7. Stop rules and outcomes (plan section 6, verbatim)


- **What the training gates are for.** They stop broken training: a stall, a frozen trunk, unhealthy updates. They
  decide nothing about the base.
- **When a copy stops.** A fired milestone gate, a failed final untrunk, a second crash (a recovery beyond the one
  allowed), a failed stage-two check or an invalid panel cell stops that copy. The thread comes back to the owner
  before any readout or measurement. The evidence is kept, and a rerun needs a reviewed amendment. There is no
  substitution and no two-copy result.
- **When all three copies train and validate:** the `shop10v` finals are the base for the 2x2. R1-R4 are reported,
  whatever their sign or size, in section 3's format.
- **Loopholes.** A loophole is written up as a failure, not a result.

