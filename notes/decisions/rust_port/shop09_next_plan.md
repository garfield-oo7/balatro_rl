# shop10 plan: retrain the shop04c copies under obs v2 (the 6b continuation), then read them on v2

Status: **DRAFT, not approved.** The owner approves this plan explicitly before anything is built, trained or run.

Sources:
- Owner round 11 (`owner_questions.md` "Round 11: shop09 escalation", answered 13 Nov 2026, about 20:08 SGT). Q1 Train
  first, which permits training for this pass. Q2 base = v2 copies, two readouts. Q3 the Mac is back. Q4 keep
  3 x 300 and the rule shape. Q5 the 2x2 measurement next.
- The shop09 result (`rust_port/shop09/results/README.md`).
- Round 10 6b.

Pass name: **shop10**. Run names: `shop10v_sK`, where `v` means trained on obs v2. Written by the questions thread "shop09
escalation questions". It is built by a new build thread made from the approved plan.

## 1. Facts (each checked against the code or data)

| # | Fact | Evidence |
|---|---|---|
| F1 | shop09 played the shop04c finals (trained on v1) under obs v2. D (AO) = -0.107 +/- 0.263 (CI -0.369 to +0.156). Validity PASS. The frozen rule says ESCALATE_TO_OWNER. The six v2 cells `shop04c_sK+ov2` and `shop04c_sK+ov2+shopAO` are recorded in `data/jackdaw_0.2.3/` | `rust_port/shop09/results/README.md`; `advisor/shop09_eval_sol_r1.md` |
| F2 | The trainer supports a v2 warm start: `--init-from` (new run folder, start zip's sha256 in the manifest) and `--obs-version v2` (native route only; it refuses a module without obs v2 and writes `obs_version`, `obs_v2_version`, `s9_seed` and `v2_digest` into the provenance). A `--resume` keeps the version it was launched with | `scripts/train_ppo_baseline.py:294,332,357-358,432-436,463-468,571-586` |
| F3 | The control recipe to copy is shop05c / shop08c: `--init-from shop04c_sK/final.zip --shop-actions --discard-menu --actions 640 --seed-in-prefix --native --native-threads 4 --resume-lr 1e-4 --resume-ent-coef 0.01 --n-envs 5 --torch-threads 2 --timesteps START+1000000 --seed K`. START is each zip's own counter: s1 and s3 3,003,392, s2 3,002,992. Gates run at START + 250k / 500k / 750k and on the final (untrunk, update health, stop S1-S3) | `rust_port/shop05/preregistration.md:182-195`; `scripts/shop08_mac_lanes.sh:1-30` |
| F4 | `shop08c_sK` is shop04c_sK's plain +1M v1 continuation under that recipe (swaps masked), on the shop08 module a29e497e. With AO it measured +0.166 (CI -0.159 to +0.490) against shop04c (v1). Training took 22 min for 3 copies in parallel lanes at about 790 steps/s | `shop08/preregistration.md:47-50,60,480,584`; `shop08/results/eval/RESULTS.md:44`; campaign 12 Nov 07:43Z |
| F5 | Training deals depend only on the seed: prefix `TRAIN<seed>x<worker>`. A v2 copy with seed K therefore starts on the same training deal stream as `shop08c_sK`. The streams can drift apart as episode lengths differ | `train_ppo_baseline.py:35,310,528,536` |
| F6 | The shop09 module is v1-identical to the shop08 module on the golden records (H4 golden_nat IDENTICAL). A v2 continuation differs from shop08c in the obs version and its S9 table-RNG contract, which reseeds the table RNG at each reset. Only the module build differs otherwise | campaign 13 Nov 05:52Z, 06:47Z, 08:04Z |
| F7 | Registry: `TRAINED_OBS_VERSION` lists only `shop04c_sK/final.zip` (v1). `rust_shop_panel.identity` refuses a v2 identity for a model not listed. `reevaluate.ROWS` has `shop04c_sK+ov2` only | `scripts/reevaluate.py:150-160`; `scripts/rust_shop_panel.py:151-157` |
| F8 | `obs_version.check_pair` always refuses a pair whose trained versions differ. Both readouts compare v2-trained against v1-trained copies played on v2, so each needs a narrow, reviewed exception. The v1/v2 exception that exists today covers only the pinned shop09 references | `scripts/obs_version.py:13-15,95-120`; `scripts/shop09_check.py:61` |
| F9 | `scripts/shop08_mac_lanes.sh` accepts only RUN = shop08c or shop08r and pins the module sha256 and PY | `scripts/shop08_mac_lanes.sh:37-46` |
| F10 | A trained arm against its base reads to about +/-0.3 (3 copies x 300 deals). Earlier plain +1M gains were +0.37 (shop03) and +0.166 (shop04c). Readout (i) mixes "trained on honest inputs" with "trained more"; readout (ii) separates them at equal budget | Round 6 facts; F4; Round 10 facts 5 |
| F11 | Measured costs: the v2 panel ran 6 cells x 300 in 25 min 52 s on 9 workers, with the shadow v1 and exposure counters (about 1.8x the v1 cost). A clean-clone regression with the module build and suites takes about 1.5-2 h. Not measured: native v2 training speed | shop09 results "Wall time"; campaign 05:03Z; `shop09_plan.md` section 8 |
| F12 | The Mac pause is lifted (owner, Round 11 Q3). `~/jru/shop09_run` (results.json 49e9ce1f, ckpt, clone) still waits for removal, which the shop09 build thread owns | campaign 08:48Z; Round 11 Q3 rule |

## 2. What and why

- **What.** Train the three shop04c finals for +1M steps each under obs v2, with shop08c's recipe changed only by
  `--obs-version v2`. The results are the `shop10v_sK` finals, trained on honest inputs from here on.
- **Why.**
  - After shop09, every model the project has saw hidden information in training (round 10 6b).
  - A win claim must not rest on a policy shaped by information a player cannot see (AGENTS.md goal 2).
  - Toward the win rate: every later gain (LH, AO, a better shop) is measured on these copies. A base trained on
    honest inputs makes those gains count toward a real win rate, not one that depends on peeking.
- **Base.** The `shop10v_sK` finals become the base for the LH v2 + AO 2x2 measurement, whatever the readouts below
  show (round 11 Q2, fixed before any data). The only exception is a copy that fails training or validity (section 6).
- **Hypothesis**, stated in advance but not a gate:
  - Training on v2 recovers what v1 inputs gave the copies, so readout (i) is above zero.
  - Readout (ii), at the same budget, is near zero: the honest inputs cost little once the policy has trained on them.
  - Neither readout is expected to resolve at about +/-0.3.

## 3. Design

| | `shop10v_sK` (new, trained) | Comparator (i) | Comparator (ii) |
|---|---|---|---|
| Start | `shop04c_sK/final.zip` (sha256 `rust_port/shop05/start_models.sha256`) | the same finals, untrained | `shop08c_sK/final.zip` (already trained, v1) |
| Training | +1M, F3's recipe plus `--obs-version v2`, seed K, START from the zip | none | none (done in shop08) |
| Evaluated | v2: arms A and AO, greedy, 300 panel deals | recorded in shop09 (`shop04c_sK+ov2`, `+ov2+shopAO`) | v2: arms A and AO (6 new cells) |

- **Panel.** 12 new cells, all on obs v2: `shop10v_sK+ov2`, `shop10v_sK+ov2+shopAO`, `shop08c_sK+ov2` and
  `shop08c_sK+ov2+shopAO`. The run uses `rust_shop_panel.py --arms A AO --export-arm-a`, exposure counters on as in
  shop09, and workers from `scripts/machine.py`.
- **Registry.**
  - `TRAINED_OBS_VERSION` gains `shop10v_sK/final.zip: v2` and `shop08c_sK/final.zip: v1`.
  - For `shop10v`, the registry entry must equal the training manifest's `obs_version`; the panel identity refuses a
    disagreement.
  - `reevaluate.ROWS` gains the `+ov2` rows, panel-only like shop09's.
- **Readouts** (descriptive, no verdict labels, every one with point estimate, 95% CI and half-width):
  - **R1 (i):** `shop10v_sK+ov2+shopAO` minus `shop04c_sK+ov2+shopAO`. Copies-mean, deal-paired, CI over the 300
    deals (`logs/shop01c_primary.py` formula).
  - **R2 (ii):** `shop10v_sK+ov2+shopAO` minus `shop08c_sK+ov2+shopAO`, the same way.
  - **R3:** the same two on arm A.
  - **R4:** per-copy lines, wins, exposure, and training curves (entropy, critic, training blinds at the gates).
  - **Not read:** `shop08c` on v2 against its own v1 rows (shop09's D for shop08c). It would pair rows evaluated on
    v1 with rows evaluated on v2, which needs a second exception (a pinned shop08c reference manifest). The owner
    approved two readouts, so it is left out.
- **Version exception (F8).**
  - `check_pair` gains one narrow allowance: same `eval_obs_version` v2 on both sides, different
    `trained_obs_version`. It applies only to the R1-R3 pairs, listed in a frozen allow-list.
  - Everything else stays refused.
  - Tests cover the allowed pairs and the refusals: an unlisted pair, v1 eval, a missing version, and a name/provenance
    mismatch.
- **Validity first,** as in shop09:
  - each cell has 300 games, deals 100000-100299 once each;
  - masked_taken 0, no dead ends, no truncation;
  - identity equals the pinned expected identity (see "Pins" below);
  - AO accounting as `shop07_check.py:173-200`.
- **Training gates** as shop08c's, with stop variant `--s2-noswap control`. A fired gate stops that copy (shop08
  convention) and the thread goes to the owner. The lane's crash recovery (`RECOVER=1`, `--resume`) must also pass
  `--obs-version v2`, because `--resume` refuses a version change (`train_ppo_baseline.py:432-436,569-570`).
- **Warm start from a v1 zip.** `--init-from` loads the shop04c final through `load_for_resume`
  (`train_ppo_baseline.py:578-586`), with the v2 environment attached. Obs v2 has the same keys, dtypes and shapes as
  v1 and stays inside its bounds (shop09 H7), so the load should succeed. The smoke (section 4.2) confirms the load and
  the first update.
- **Pins, in two stages.** The `shop10v` model hashes exist only after training, so one freeze cannot pin everything.
  - **At the freeze:** the recipe, gates, readouts and allow-list, plus the expected identities of the six
    `shop08c_sK+ov2` cells. Also a reference manifest of the six recorded shop09 cells (`shop04c_sK+ov2`,
    `+ov2+shopAO`): their per_seed row hashes and `identity.json` hashes. And the v2 digest, which must still be
    `7d6e2895`.
  - **Digest safety.** The v2 digest hashes `V2_SOURCES` and the native crate sources (`public_view.py:438-460`). None
    of the files this plan edits is among them (`obs_version.py`, `reevaluate.py`, `rust_shop_panel.py`, the lane
    script, `shop10_check.py`). A change to a digest file needs an amendment.
  - **Freeze check for the shop09 cells:** regenerating their identities must give the same bytes. If not, the six
    shop04c v2 cells are re-run (about 26 min) inside this pre-registration, and R1 pairs with the re-run.
  - **After training, before the panel:** a finals check (as `rust_port/shop08/results/eval/finals_check.txt`)
    records the six `shop10v` final sha256 values and writes their expected identities. This is a recorded, reviewed
    step in the panel run thread, not a change to the frozen rules.

## 4. Acceptance before the freeze

1. Unit tests: the registry and panel-identity refusal (manifest version against the registry), the `check_pair`
   exception and its refusals, the readout tool on synthetic rows (equal rows give 0; a missing copy or deal is
   refused).
2. A v2 training smoke on the Mac: one copy, about 20k steps (`LANE_STEPS`), every gate exercised. It records steps/s
   against v1's about 790, and the manifest carries `obs_version v2` and the pinned v2 digest `7d6e2895`.
3. The panel identity for a smoke `shop10v` checkpoint reads trained v2 from the manifest. A smoke `shop08c+ov2` reads
   trained v1.
4. Clean-clone regression at the last code commit: module from scratch, H4 golden_py and golden_nat IDENTICAL, all
   suites as at the shop09 freeze.
5. `review-diff`, then a fresh Sol code review, then a fresh Sol freeze review. Each passes on AGREE with no open
   objection, at most 3 rounds, then the owner.

## 5. Build and run steps (new build thread; Mac via `ssh mac`, Linux for git and edits only)

0. **Pick-up:**
   - start row in the campaign log;
   - Mac state: `~/jru/wt_launch` clean, the shop04c and shop08c finals hashed against `start_models.sha256` and
     shop08's manifests;
   - heartbeat (about 2 h);
   - every long job durable with a completion wake.
1. **Blast radius** on the trainer's v2 path, `obs_version.py`, `reevaluate.py`, `rust_shop_panel.py`, the readout
   tool and the lane script.
2. **Tests first** (section 4.1).
3. **Code:**
   - `scripts/shop10_mac_lanes.sh` (a copy of `shop08_mac_lanes.sh`: RUN = shop10v, `--obs-version v2`, the
     shop09/shop10 module pin, logs under `logs/shop10/`);
   - the registry rows;
   - the `check_pair` exception;
   - `scripts/shop10_check.py` (validity, the R1-R4 readouts from the validated results file, `--record-from` as
     shop09).
4. **Smokes** (section 4.2-4.3) and the clean-clone regression.
5. **Reviews:** `review-diff`, then the Sol code review.
6. **Pre-registration** `rust_port/shop10/preregistration.md`: sections 2-3 verbatim, commands, module and v2 digests,
   START per copy, the measured v2 steps/s, the allow-list, the stage-one pins (section 3). Then the Sol freeze review and
   the freeze row.
7. **Training:** a run thread "shop10 training" (one thread per batch):
   - three lanes side by side, nohup + caffeinate, completion wake;
   - gates per F3;
   - the result to the build thread;
   - an advisor round on the training curves.
8. **Panel:** a run thread "shop10 panel":
   - the 12 cells, validity, record from the validated file, the readouts;
   - the Sol post-evaluation review;
   - the result to the build thread.
9. **Write-up:**
   - lab-notebook entry (what training on honest inputs changed, R1-R4, what they do not mean);
   - README row;
   - results page rebuilt and published;
   - both URLs to the owner.
10. **Close:**
    - Mac checkout restored (round 6 Q8 b);
    - heartbeats deleted;
    - handoff rewritten;
    - a questions thread for the 2x2 measurement plan (LH v2 + AO on `shop10v`, all four cells on v2; LH and LH+AO
      new);
    - threads settled once their evidence is committed and pushed.

## 6. Stop rules and outcomes (fixed now)

- **The training gates decide nothing about the base.** They stop broken training (stall, frozen trunk, unhealthy
  updates).
- **A fired gate, a crash beyond one recovery, or an invalid panel cell:** that copy stops. The thread comes back to
  the owner before any readout or measurement. Evidence is kept, and a rerun needs a reviewed amendment.
- **All three copies trained and valid:** the `shop10v` finals are the base for the 2x2 measurement. R1-R4 are
  reported, whatever their sign or size.
- **Every readout states** its point estimate, its half-width and, where a future rule would apply, the estimate at
  which it fires (round 11 Q4).
- **Loopholes.** The loophole review (stalling, idle swaps, masked actions) is part of the write-up. A loophole is
  written up as a failure, not a result.

## 7. Cost (Mac)

| Item | Projection | Basis |
|---|---|---|
| Build, tests, smokes, reviews to freeze | about 4-8 h of thread time; about 2-3 h of Mac time | small code (lane copy, registry, one exception, readout tool); clean-clone regression 1.5-2 h (F11) |
| Training: 3 copies x 1M, three lanes | about 22-35 min | 22 min on v1 (F4); v2 speed measured in the smoke |
| Panel: 12 cells x 300 on v2 | about 50-55 min | 6 cells in 26 min (F11) |
| Total Mac time | about 3.5-4.5 h | round 11 said about 3-4 h; the added identity checks and 12 panel cells (not 6) make it about 0.5 h more |

No reward terms. No LH run in this pass. No change to the panel or to the number of copies (round 11 Q4).

## 8. Risks

- **v2 training speed is unknown.** The smoke measures it before the freeze. A slowdown past 2x is reported in the
  pre-registration.
- **Same-seed training deals (F5)** make shop10v and shop08c partly paired in training. That is an advantage, not a
  confound, and it is disclosed.
- **The module differs from shop08c's (F6).** It is H4-identical on v1, and the difference is disclosed.
- **Readouts R1 and R2 will probably not resolve (F10).** The base does not depend on them.

## 9. Not in this pass

- The LH v2 + AO 2x2 (next plan).
- Learned reordering (parked).
- Changing the number of copies or the panel.
- Late-game starts.
- Any reward term.

## 10. Review history

- Built-in advisor (Fable): pending.
- Fresh GPT-6.1-Sol plan review: pending.
