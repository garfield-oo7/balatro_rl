# shop04 on jackdaw 0.2.3 (Rust, native route): pre-registration

Written 10 Nov 2026 by the shop04 build-and-launch thread from the approved plan `notes/decisions/shop04_plan.md`
(c660775; sections 9-10 supersede the earlier text they name) and the owner's round 5 answers
(`notes/decisions/owner_questions.md`, "Round 5" to the end). The owner approved the plan as derived from those answers
("you may start building this training and let me know once the results are in", 10 Nov); the freeze is delegated to
a fresh GPT-6.1-Sol council (reviews `notes/decisions/advisor/rust_port/shop04_freeze_sol_r*.md`; AGREE passes, at most
3 rounds, then the owner). At the freeze this file's sha256 and commit go into `preregistration.sha256` and the campaign
log (`notes/decisions/jackdaw_rust_upgrade_campaign.tsv`). Every later change is a dated amendment row, written before
it takes effect. Any change of substance (arms, seeds, verdict rule, Spectral rules, evaluation route, budget) goes to
the owner first.

## Question

If the agent gets real experience with Spectral packs during training, does it learn to use them well enough to beat
the same training without that experience? Secondary: does 1M more steps of shop03's own recipe still help?

**Hypothesis.** shop03's agents almost never open a Spectral pack (2 Spectral picks in 900 own-shop games) because
they never tried one, so the network has no estimate of their worth (an exploration problem). Opening affordable
Spectral packs for the agent in a quarter of training games, while it still chooses the card and its use, lets it learn
their value. Expected effect on blinds: small and uncertain. In nudged games the agent never decides *whether* to open
a Spectral pack, only what to do inside it; the buy decision is learned only from un-nudged games. So the hypothesis can
fail even if the agent learns to use the cards well: the headline mechanism readout is how often the agent opens
Spectral packs **by itself** in test games (a mechanism readout, not proof that what it does with them is good).

## Recipe (two arms; one change between them: the Spectral layer)

| | shop04c_sK (control) | shop04s_sK (Spectral) |
|---|---|---|
| start | `runs/jackdaw_0.2.3+scoreapi.597d581/shop03_sK/final.zip`, 2,002,432 steps (sha256 s1 `a996ca55…`, s2 `fda6e50d…`, s3 `875f2ac2…`; full hashes in `start_models.sha256`) | same |
| what trains | everything (trunk, shop head, critic), as shop03 | same |
| trainer flags (as the lane composes them) | `--init-from runs/jackdaw_0.2.3+scoreapi.597d581/shop03_sK/final.zip --shop-actions --discard-menu --actions 640 --seed-in-prefix --native --native-threads 4 --resume-lr 1e-4 --resume-ent-coef 0.01 --n-envs 5 --torch-threads 2 --timesteps 3002432 --seed K --run-name shop04c_sK` | the same plus `--spectral-nudge 0.25 --pack-rules`, `--run-name shop04s_sK` |
| training seeds | 1, 2, 3 | 1, 2, 3 |
| run folders | `runs/jackdaw_0.2.3+scoreapi.597d581/shop04c_sK` | `runs/jackdaw_0.2.3+scoreapi.597d581/shop04s_sK` |

- **Engine:** the native route, campaign module balatro_native `_native.abi3.so` sha256
  `c25bdbf64279fcc49a1dde7e916b897f9662ad02d405bc7a24252e8e2e4dddf7`, venv `~/jru/native_obs/campaign/venv` on the
  MacBook (jackdaw 0.2.3+scoreapi.597d581), as shop03 (its pre-registration "Recipe" for provenance). No Rust change, no
  rebuild, no upgrade in this pass. Every manifest records the module sha256, `repo_commit` (the frozen commit),
  `native_tree` and `native_dirty` false; shop04s manifests also record `spectral_layer` (configuration and the
  module file's sha256).
- **Training deals:** `--seed-in-prefix` as shop03: env i of copy K deals `TRAIN<K>x<i>_<counter>`, the counter
  restarting at 0 in each new run folder. Both arms of seed K play the same deal names; they diverge after the first
  differing action. No panel, win-panel or hunt seed.
- **Step counter:** continues from 2,002,432; checkpoints at 2,002,432 + k x 50k; 250k / 500k / 750k into the run are
  2,252,432 / 2,502,432 / 2,752,432. Target `--timesteps 3002432`; whole rollouts of 2,560 steps, so an uninterrupted
  copy ends at 3,003,392 (391 rollouts, 1,000,960 new steps; the lane smoke's 153,600-step copies ended exactly on 60
  rollouts). Results record each copy's actual final counter.

### The Spectral layer (shop04s only; `scripts/spectral_layer.py`, owner round 5 8a-8f)

1. **Nudge, training only** (8a = A): at the start of each training episode, a draw with p = 0.25 decides whether the
   game is nudged. In a nudged game, at every shop decision where a Spectral pack is on sale and affordable (OpenBooster
   legal, which the engine allows only when affordable, and cost <= dollars − bankrupt_at), the layer opens it; with
   two such packs, the leftmost. Inside the pack the agent chooses. Every draw and every nudge are logged
   (`<run>/spectral_layer.jsonl`, one `episode_end` line per episode, one line per scripted step).
2. **Pack rules, training and evaluation** (8c, 8d = A, 8f): an opened pack showing **The Soul**: it is taken (any
   pack). A **Celestial** pack showing **Black Hole**: it is taken. Both shown (only in a Spectral pack): The Soul is
   taken; Black Hole in a Spectral pack is the agent's. Every other choice (Immolate, Trance, Medium, Black Hole in a
   Spectral pack, ...) is the agent's. A rule fires only when its pick is legal (The Soul needs a free joker slot); when
   it is not, the agent chooses among the legal picks, and the case is logged (`soul_illegal`, `black_hole_illegal`).
   Pack kind is the open pack's engine metadata (`snapshot["pack"]["kind"]`, set from the booster opened), never read
   from the cards. One pure selector (`spectral_layer.pack_rule`, rules version 1) serves training and evaluation;
   both routes give the same choice on a shared fixture set (`tests/test_spectral_layer.py`).
3. **Rollout contract** (plan R1, section 10 item 1). Scripts run only after an executed policy action and before its
   resulting observation goes back to PPO: the layer drains every mandatory scripted step for that env with `step_one`,
   then returns the state where the agent next decides. No scripted action or log-probability is stored; the scripted
   steps' rewards are summed into the same policy transition (one macro transition per policy decision; discounting
   per policy decision). A scripted step that ends the game sets done, `terminal_observation` (the final scripted
   state), `TimeLimit.truncated = truncated and not terminated`, the episode info, and resets that env with
   `reset_one(i, None)` (the vector's own autoreset); no reward crosses into the next episode. Tested at rollout level
   against MaskablePPO's buffer (stored action, mask, log-probability, summed reward, next observation, returns) for a
   normal script, a true termination (no bootstrap) and a cap truncation (one bootstrap from the final scripted state).
4. **Disclosed differences from the old Python-stack shop wrapper:** each scripted step is an engine step: it carries
   the native per-step reward (−0.02, `obscompat.rs:78`; about −0.02 to −0.06 per nudged decision, kept as is, not a
   strategy reward) and counts toward the engine's 600-step cap (`env.rs:241`; the longest lane-smoke game used 208
   steps). The native RunWrapper counts scripted steps as agent steps (`run/agent_steps`, action shares, stop rule S2
   reads it from the run's own reference window, which already includes nudges); the layer reports policy steps and
   simulator steps per episode separately (`spectral/policy_steps`, `spectral/sim_steps`).
5. **Nudge stream across a crash recovery** (R4, section 10 item 4): the draw for episode n of env i is
   `Generator(PCG64(SeedSequence([0x53504543, K, i, n]))).random() < 0.25`, independent of the game, table/menu and
   policy generators. The layer's per-env episode counters (Python-owned) are saved beside every checkpoint
   (`ppo_<milestone>_steps.layer.json`, written after the zip and before the `.json` that marks a finished save, and
   `final.layer.json`). A recovery restores them before the first resumed draw; episodes in flight at the crash are
   abandoned; a missing sidecar or one with another configuration (layer version, rules, p, training seed, env count)
   refuses the resume. Native game counters restart at 0 on a recovery (`env.rs:156`, inherited from shop03); the
   nudge counters do not (tested: a recovery does not replay the initial nudge sequence).

**Limitation (plan R2, Sol r1 finding 2).** The shop04s arm is the owner-approved *recipe bundle*: training nudge +
training pack rules + test pack rules. The attribution replays below separate test-time help from training, but cannot
separate the training nudge from the training pack rules. HELPS is never described as proof of the nudge alone.

## Machine, lanes and launch

- **MacBook only** (Linux stays off the native route until G6, port backlog item 6). Three lanes, K = 1, 2, 3; lane K
  trains shop04c_sK, then shop04s_sK (each shop04s copy follows its own lane's control; nothing waits for other lanes).
- **Launch checkout:** `~/jru/wt_launch`, reset to the frozen commit by a bundle fetch (clean before the launch;
  cleaned 10 Nov, campaign log 11:09Z).
- **Launch command:** `bash notes/decisions/rust_port/shop04/build/launch_mac.sh <frozen sha>` from `~/jru/wt_launch`;
  crash recovery of lane K: `RECOVER=1 bash .../launch_mac.sh <frozen sha> K` after the amendment row. The only
  supported launch. It is shop03's launcher with these changes: lane K = `shop04_mac_lanes.sh shop04c K &&
  shop04_mac_lanes.sh shop04s K`; start models and drift states checked with `shasum -a 256 -c
  notes/decisions/rust_port/shop04/start_models.sha256`; locks `shop04c_sK` / `shop04s_sK`; files under `logs/shop04/`.
  Preflight as shop03 (HEAD = frozen commit, clean checkout, module c25bdbf6, registered run folder, no lock, one
  launcher at a time); one attempt file per lane per launch `logs/shop04/lane_K_<attempt>.out`, `launch.txt` lines,
  `LANE_EXIT <status>`; the environment is set by `env` (NATIVE=1, PY = the campaign interpreter, K, RECOVER only on a
  recovery; LANE_TOTAL, GATE_EVERY, NENVS, TORCH_THREADS, NATIVE_THREADS, ALLOW_RESTART, DRY removed).
- **Lane script** `scripts/shop04_mac_lanes.sh`: shop03's lane with START 2,002,432, TOTAL 3,002,432, start models the
  shop03 finals, shop03's gates for both arms, `--spectral-nudge 0.25 --pack-rules` for shop04s, logs in `logs/shop04/`.
- **After launch** the launch thread reads each shop04c manifest (module, repo commit, native tree, not dirty,
  `init_from` sha256 = the shop03_sK hash); the runs thread checks each shop04s manifest the same way plus
  `spectral_layer` (p 0.25, rules on, training seed K). A mismatch stops the lanes (TERM to the lane PIDs in the locks),
  an amendment row, the advisor and the owner.
- **Watching:** the runs thread arms a watcher per lane attempt bound to its output file and pid (`notes/decisions/rust_port/shop04/build/watch_lane.sh K [ATTEMPT]`, shop03's watcher
  reading `logs/shop04/launch.txt`) and a T3 heartbeat; `LANE_EXIT 0` does not mean the copies trained (outcome from
  `RUN_sK.gates/lane_done`, `RUN_gate_*.fired`, `RUN_sK_stopped_*`).
- **Measured speed** (lane smoke, 10 Nov 20:30-20:44 SGT, three lanes side by side, 153,600 steps per copy; campaign
  log 12:42:10Z): shop04c 567-572 steps/s per copy, shop04s 541-549 (the layer costs about 4%). About 30 min per 1M-step
  copy; about 1 h per lane (two arms) plus gates and drift readouts. All six smoke copies passed every gate (lane_done
  6/6); manifests as required above; a layer sidecar at every milestone.
- **Crash capture** (plan R5): on an engine error in a vector step or a scripted `step_one`, `scripts/crash_capture.py`
  writes the candidate envs' snapshot, action table entry, mask bit and wrapper state to
  `logs/crash_capture/crash_*.json`, then the original exception continues unchanged (shop03's crash rule applies: the
  copy stops, recovery per the rules below). Candidates are envs whose (episode counter, step counter) did not move; not
  proven culprits.

## Primary verdict

Per training seed K, **shop04s_sK minus shop04c_sK**, both played greedy with their own shop on jackdaw 0.2.3's official
wheel, paired per panel deal (300 deals, 100000-100299); copies-mean with 95% CI, shop03's rule and tool:
`~/jru/venvs/py-rust023/bin/python logs/shop01c_primary.py --arm shop04s --suffix +shopAS --base shop04c --data data/jackdaw_0.2.3/per_seed.csv`
(the tool pairs `shop04s_sK+shopAS` with `shop04c_sK`, `logs/shop01c_primary.py:40`; the suffix path and the
stopped-copy rule with a suffix are tested in `tests/test_rs_first_campaign.py`, and a dry run on existing rows paired
and reported). **HELPS:** all three pairs present and the CI above 0. **HURTS:** CI below 0.
Otherwise **NO MEASURED READING**, reported as its interval. Same stopped-copy rule as shop03 (a stopped copy's pair is
left out and named; HELPS needs all three pairs; a partial or mismatched panel is an error, never a verdict). The CI is
over the paired panel games of these trained copies, not over future training copies; per-copy results stay in the report.

- **Evaluation route, both arms through the same code path** (`scripts/rust_shop_panel.py` on `~/jru/venvs/py-rust023`):
  shop04s with the pack rules on (arm AS: the model plays its own shop, `spectral_layer.pack_rule` takes The Soul /
  Celestial Black Hole when legal; rows `shop04s_sK+shopAS`), shop04c with them off (arm A; its replay must reproduce
  its plain `reevaluate.py` rows on all 900 games, as shop03's did). Scripted pack picks count as steps on this route
  too. The panel cache identity holds the rules' version and configuration for arm AS.
- **Prediction (low confidence):** −0.2 to +0.4 blinds.

## Secondary readouts (all played; none used to choose a model)

1. **shop04c minus shop03** (does 1M more help): same rule and tool, reported as its interval.
2. **Attribution replays (no training; plan R2).** Four cells per copy, paired over the same 300 deals: S_on (shop04s,
   rules on: the primary's treatment), S_off (shop04s, rules off), C_on (shop04c, rules on), C_off (shop04c, rules
   off: the primary's control). Report the primary S_on − C_off split as (C_on − C_off), the rules' test-time effect on
   the control agent, plus (S_on − C_on), the training bundle at fixed rules; also S_off − C_off and the interaction
   (S_on − S_off) − (C_on − C_off). Each with the copies-mean CI. Rows: S_on `shop04s_sK+shopAS`, S_off `shop04s_sK`
   (plain greedy row), C_on `shop04c_sK+shopAS`, C_off `shop04c_sK`, all in `data/jackdaw_0.2.3/per_seed.csv`; the
   contrasts whose base carries a suffix are computed by the run thread with the same copies-mean rule (the tool's
   `--base` takes no suffix). Limitation as stated under "Recipe".
3. **Spectral use per arm.** Headline: Spectral packs opened by the agent itself in test games (events.csv OpenBooster
   rows with a `p_spectral` key, per game; near zero means the hypothesis failed whatever the primary says). Also cards
   taken by name, cards used by name, rule fires (Soul, Black Hole) and illegal cases (counted per agent decision in such a pack, on both routes); in training (shop04s): nudged
   games, nudge opens per nudged game, the agent's picks in Spectral packs, Spectral packs it opened itself
   (`spectral_layer.jsonl`).
4. **Spectral guard** (round 4 Q5, unchanged): Ectoplasm used twice or more in a game, Ankh used at full joker slots,
   an Ankh copy that keeps Negative. Review triggers, never stop rules.
5. **Win panel** (round 5 Q5 = A): 3,000 deals 400000-402999, final models of shop03, shop04c (arm A) and shop04s (arm
   AS); win rate with a **Wilson 95% interval per copy**, blinds per game; pooled counts across copies are descriptive
   only (repeated deals are not independent trials). Never used to choose between models. Interim milestone (Q6): 5%
   wins on this panel. Played with `~/jru/venvs/py-rust023/bin/python scripts/rust_shop_panel.py --agents <copies>
   --arms A|AS --seeds 3000 --seed-offset 400000 --out <new folder>` (never `--record`: no plain rows exist for these
   deals and `record()` would merge into the 300-deal CSVs), then exported with `scripts/export_win_panel.py <folder>`
   to `data/jackdaw_0.2.3/win_panel.csv` (agent, arm, seed, blinds, won; exactly deals 400000-402999 per agent and arm;
   it prints the per-copy Wilson intervals). shop03's rows were played during the build (campaign log 12:29:29Z;
   `~/jru/shop04_work/win_panel/shop03/`) and are in that CSV: 16, 18 and 33 wins in 3,000 (0.53%, 0.60%, 1.10%).
6. Per-ante pass rates, money at shop entry by ante, board dumps, hand-play drift against shop02 (monitoring),
   checkpoint rows, training diagnostics, as in shop03.

## Stop rules (per seed; run by the lane)

Both arms train hand play unfrozen, so both get **shop03's gates** (plan R6; shop02x's frozen-trunk gate does not apply):
- **S1-S3**, binding at the checkpoints 2,252,432 / 2,502,432 / 2,752,432, from the run's own reference window
  (START + 20k-50k): training blinds 1.5 below the reference; agent steps per episode above 1.5x; truncations above 1%
  of episodes since the previous check. On the final model S1-S3 run as a readout only (monitoring; its exit status is
  ignored and it is not needed for `lane_done`, `shop04_mac_lanes.sh` as in shop03).
- **Update health**, binding at the checkpoints within the first 500k (2,252,432 and 2,502,432): mean approx_kl of the
  last 12 updates finished by the checkpoint above 0.02, or mean clip fraction above 0.15 (from the checkpoint's
  sidecar `.json`; fewer than 12 recorded updates is a broken check, never a pass).
- **Inverse trunk gate**, binding at each checkpoint and on the final model: fires if no hand-play tensor differs from
  the start model's (a silent freeze).
- A fired rule stops that seed (`<RUN>_gate_<name>.fired`, folder `<RUN>_sK_stopped_<step>`); then diagnosis, an
  advisor round and the owner. The seed is reported and counts against robustness; never replaced quietly. The lane
  exits 0 after a fired gate, so lane K's shop04s still starts after a fired shop04c gate (as shop03, accepted).
- **A fired file is per RUN, not per seed** (as shop03): while `<RUN>_gate_<name>.fired` exists without a `.waived`
  file, every later start or `RECOVER=1` of any seed of that arm refuses to run (seeds already training continue).
  Unblocking the other seeds takes an amendment row and the `.waived` file; the fired seed itself stays stopped unless
  `ALLOW_RESTART=1` with its own amendment.
- **Crash recovery:** after a log row, `RECOVER=1` for that lane resumes the last milestone checkpoint into the same run
  (for shop04s with its layer sidecar, refused without it) and runs every gate not yet passed.
- **Spectral exposure** (monitoring, not a stop rule; it carries plan section 4 step 5's stop-and-ask bar into the run):
  if at the 250k checkpoint a shop04s copy shows fewer than 0.1 Spectral packs opened per nudged game
  (`<run>/spectral_layer.jsonl`), the runs thread reports it to the owner.

## Work before the freeze (plan section 4) and what it found

- **Housekeeping** (Q10): done (campaign log 11:09Z).
- **Crash capture and hunt** (step 1): hook on both routes; 55 min on 2 cores, 34,074 model-played games (sampled
  actions; shop02x_s2 and shop03 finals; 924 on the official wheel, seeds 601000-601923, 33,150 on the native route),
  0 refusals: the refused-consumable state was not reproduced, so there is no repro and no jackdaw issue draft
  (campaign log 12:22:04Z). The hook stays armed in training and every panel.
- **Shop-offers check** (step 2; `offers_check/report.txt`, `c_vs_own.txt`, `proofs.json`; campaign log 12:57:48Z):
  proofs pass (900/900 games identical to the recorded arm-A rows and events; 30 games traced identical with logging
  on and off; the isolation asserts never fired). At Antes 4-7, in visits with more than $25 held, shop C would have
  bought or swapped in an affordable joker in 25-27% of visits, and the agent bought that same joker in 86-92% of them;
  missed opportunities according to C: 2.1-3.7% of rich visits. The plan's branch rule for the scored shop (good
  affordable jokers left unbought) is not met. Limitation: the shadow values only what the agent's own choices put on
  display; shop C itself rerolls in 96-97% of these visits (the agent 28-66%) and arrives with about $18 (the agent
  $62-67). The result and a recommendation go to the owner and decide the following pass, not this one.
- **Spectral layer** (step 3): blast radius `blast_radius_layer.md`; tests first (`tests/test_spectral_layer.py`,
  `test_crash_capture.py`, `test_shop_offers.py`: Linux and Mac against c25bdbf6); review-diff (standards and spec
  sub-agents; fixes in 02223ca).
- **Seed ranges** (step 4): 400000-402999 (win panel) and 600000-604999 (hunt) used by nothing else on either machine
  (campaign log 11:24:04Z for 400000-402999 and 600000-600999). The widened hunt range 600000-604999 was checked with
  the same commands before the hunt started (11:25Z) with empty output, but that output was not recorded; the check was
  re-run and recorded at 13:03Z (`hunt_range_check.txt`: no hit on either machine outside this pass's own folders).
- **Smoke** (step 5): see "Measured speed". Spectral exposure in training: 0.95-1.05 Spectral packs opened per nudged
  game (369-416 nudged games per copy), far above the stop-and-ask bar of about 0.1; Soul fires 3-4 per copy, Celestial
  Black Hole 0-5; the longest game 208 engine steps; 1.002-1.003 engine steps per policy step.
- **Sol code review** (step 6): r1 OBJECT (one blocking: the native pre-step read could block the step; fixed in
  d8f28cf with two non-blocking fixes), r2 AGREE (`notes/decisions/advisor/rust_port/shop04_code_sol_r{1,2}.md`).

## Not in this experiment

A money feature; the scored shop (candidate for the following pass, decided by the offers check); late-game starts; the
Ghost Deck; any Rust change or module rebuild; the parked port backlog; a change to the advisor cadence.

## Disclosures

- Panel deals 100000-100299 were played by shop03's finals during the build for the shop-offers check (arm A with a
  shadow valuation, proven identical to the recorded rows); no shop04 model existed then.
- Deals 400000-402999 were first played by shop03's finals (win panel) during the build.
- Hunt deals: evaluation route 600990-600999 (trial) and 601000+ within the reserved 600000-604999; native route deal
  names `HUNTTRIALx*`, `HUNT6x*`. Probes and tests used `PROBE*`, `CCAP*`, `SPLY*` prefixes and seeds 796601-796940.
- Build training runs (none supplies weights to a production copy, none was played on the panel or the win panel,
  none was used to choose anything; folders under `~/jru/shop04_work/`): (a) the functional smoke `fn_s1`
  (shop04s-like, `TRAIN1x*` deals, 51,200 steps plus an 11,440-step resume); (b) the lane smoke: six copies, shop04c_sK and
  shop04s_sK for K = 1, 2, 3, 153,600 steps each from the shop03 finals on the production deal names `TRAIN1x*`,
  `TRAIN2x*`, `TRAIN3x*` (the production copies will replay those deals from counter 0). The lane smoke ran the lane's
  gates and its hand-play drift readouts, which play fixed non-panel states (seeds 796301-796320); no other games.
