AGREE

Fresh GPT-6.1-Sol plan review, one round, of `shop13_plan.md` at commit
`8d576e86f65464f1b3863600cb85871b51aec4cf`, 14 Nov 2026 (SGT). No blocking finding under the requested
numerical-validity standard. This approves the design, not an implementation or an already-passed replay gate.
Only this review file was written; no Python, pytest, cargo, build, training, panel or commit was run.
The pre-existing untracked `shop10/build/regression_run.sh` and the concurrently appearing
`scripts/late_starts.py` were not changed; the latter is outside this plan review.

1. **[note] The obs v2 table-RNG claim is correct, and replay reconstructs the game-local carried state.**
   `native/crates/balatro_native/src/native.rs:149-172` calls `obs_compat.new_episode`, resets the base,
   replaces its table RNG with `NpRng::default_rng(public::S9_SEED)` for v2, enumerates the table, resets
   RunWrapper, clears the score-check counters and memo, builds the observation and resets the shop over-cap
   counters. This happens on seeded and unseeded resets. `env.rs:200-220` uses the numeric seed's decimal
   string as the game seed and clears the step, blind, ante, win and previous-action state; `engine.rs:16-19`
   passes that seed to a new game. ObsCompat clears all its carried fields (`obscompat.rs:237-245`),
   RunWrapper resets its fields (`obscompat.rs:455-466`), and each replayed step follows the normal full stack
   (`native.rs:177-215`). Thus the same flags, numeric deal and action prefix reproduce the decision's
   game, action table, observation, reward history and game-local counters independently of earlier games.
   `py_vec.rs:213-229` confirms `reset_one` and `step_one` invoke those very reset/step methods without a
   second wrapper path or autoreset. No native setter is needed for this design.

   The phrase "base counters ... exactly those the recorder saw" (`shop13_plan.md:39-41`) should mean
   **game-local** counters: `episode_count` counts every reset and `not_ported_count` is cumulative
   (`env.rs:208,252-253`; both are serialized by `state.rs:11-36`). Those process counters and possibly the
   prefix differ from the recorder. They do not drive the current numeric game's observations or rewards;
   the episode counter drives the next unseeded deal, which the plan explicitly discloses at lines 49-50.
   Do not require literal equality of the entire wrapper-state JSON including process identity/counters.

2. **[note] The spike supports rejecting snapshot-only restoration; it has not yet validated prefix replay.**
   The spike injects a snapshot and sets the table RNG afterward (`shop13/build/restore_spike.py:69-89`);
   it does not replay the Ante 1-to-boundary prefix on the training vector. Its first result has equal
   engine hashes but unequal observations and rewards -0.02 versus +2.98
   (`shop13/build/spike_out.json:9-47`), demonstrating why engine equality alone is insufficient.
   `py_vec.rs:261-264` and `engine.rs:22-24` confirm `state_hash` hashes only the engine snapshot, not
   `WrapperState` or the table RNG. The plan already provides the necessary additional acceptance gate:
   ten non-panel replay round trips comparing observation, reward, mask and termination/truncation as well
   as hashes at every continuation step (`shop13_plan.md:73-75,85`). Exercise that gate on a previously
   used vector slot, as section 4's same-env restore requires. Keep the planned per-restore engine-hash
   assertion too; do not describe it alone as proof of wrapper equality. No extra regression suite is requested.

3. **[note] The bank has no specified panel-deal leak or outcome-based success filter; reconcile its size.**
   The three numeric ranges in `shop13_plan.md:28-33` are disjoint from 100000-100299 and from one another;
   they also differ from the older numeric label ranges and the TRAIN-prefixed deals. Seed strings are
   passed through unchanged (`env.rs:204-212`; `engine.rs:13-19`). Each copy uses its own start model,
   greedy with no AO, on the trainer's env/flags, and contributes at most one uniformly selected Ante 4+
   boundary per qualifying game. Conditioning on reaching Ante 4 is the declared training treatment;
   selecting only games that later win would be a different, unapproved filter, and is not in this plan.

   Lines 28 and 34 specify 10,000 source games per copy, but build step 5 says 6,000 (`:80`), while
   Round 14 Q3 still estimates about 5,000 entries (`owner_questions.md:613`). Source games are not bank
   entries: games ending early contribute none (`shop13_plan.md:32-35`). Choose one source-game count and
   report the actual usable entries. This is a feasibility/documentation note, not a numerical blocker,
   because exhaustion must stop the lane rather than wrap around or silently reuse states (`:35,86`).

4. **[note] The VecEnv transition contract and equal policy-step budget are sound as specified.**
   Native vector stepping preserves the old episode's terminal result and autoresets separately
   (`native/crates/balatro_native/src/vector.rs:97-104`; `py_vec.rs:172-193`);
   `scripts/native_vec_env.py:165-177` exposes the terminal observation/info and the reset observation
   separately. Replacing only the reset row and reset info after a done step, while retaining its reward,
   done and terminal info (`shop13_plan.md:44-48`), is the correct boundary for PPO. Masks queried next
   come from the actual restored native slot (`native_vec_env.py:207-211`). Unlike SpectralLayer's scripts
   within one episode (`scripts/spectral_layer.py:278-280`), prefix-replay rewards must be discarded,
   not added to the preceding policy transition. The plan's "replayed steps are not policy steps" specifies
   the right budget: direct `step_one` calls do not invoke the learner or its callbacks. Trainer milestones
   and remaining budget use `model.num_timesteps` (`train_ppo_baseline.py:253-261,612-621,667-672`).
   Preserve the existing loaded-rollout check and per-copy start-counter anchoring from
   `shop12_mac_lanes.sh:178-193,235-237`; report actual added steps including the same whole-rollout rounding
   used in shop12 (`advisor/shop12_eval_sol_r1.md:115-119`). Both arms start from the matching shop12c final
   and use the same ordinary recipe; neither adds the old teacher or AO during PPO (`shop13_plan.md:22-25,30`).
   The disclosed fresh-deal-stream divergence after extra seeded resets (`:49-50`) does not break panel
   pairing or introduce an undisclosed second intervention; "same deal streams" at line 25 should say
   "same training-deal naming scheme" to avoid contradicting that disclosure.

5. **[note] The exposure gate measures the declared treatment, provided its denominator is policy steps.**
   The gate is explicitly the fraction of training steps taken **in late-started games**, not the fraction
   of resets that start late (`shop13_plan.md:53,60-61`; `owner_questions.md:617`). These suffix decisions
   are policy experience; their replayed prefixes are not. A 50% draw per reset does not guarantee 50%
   of policy steps, so retaining this separate gate is appropriate. Compute late policy steps divided by
   all added policy steps for each copy; do not use native `run/agent_steps`, which includes replayed
   prefixes (`obscompat.rs:472-487`), nor the lifetime checkpoint counter including pre-shop13 training.
   When implementing the promised hook log, include unfinished suffixes at the final boundary and
   distinguish abandoned post-checkpoint experience after recovery from the retained training lineage.
   The current plan describes the right quantity; the episode-end logging precedent alone
   (`spectral_layer.py:180-190,228-233`) is not an exact all-steps exposure calculation. This is an
   implementation/accounting note, not evidence of an existing wrong gate. It establishes exposure
   to late-start suffixes, not a measured increase in Ante 5+ step share over the control.

6. **[note] Replayed prefixes do not duplicate reward, and whole-game stop counters are internally consistent.**
   RunWrapper pays for a newly beaten blind via its previous phase, and for a newly reached ante via
   its maximum ante (`obscompat.rs:495-507`). Replay reconstructs those fields before the first learning
   action, avoiding the spike's spurious initial ante bonus. The base increments the step cap for every
   replayed action (`env.rs:239-241`), as the plan explicitly requires (`shop13_plan.md:51-52`). Terminal
   `run/blinds_beaten`, `run/agent_steps` and action counts include the fixed prefix and learned suffix
   (`obscompat.rs:482-489`). The trainer consumes only episode-end infos and averages completed episodes
   (`train_ppo_baseline.py:152-177,185-206`), so silent replay calls do not add fake completed episodes.
   S1/S2 compare each lane's own mixed-game reference and later windows; S3 uses completed-episode and
   truncation increments (`shop02_checks.py:127-139,170-186`). Using whole-game counts in both windows is
   a coherent declared stop rule. Label these as replay-inclusive training diagnostics, not full games
   independently played by the current policy, and keep exposure's separate policy-only counters.

7. **[note] The recovery high-water mark prevents bank reuse; it must remain independent of checkpoint rollback.**
   `shop13_plan.md:53-54` says every late start is logged and recovery continues after the highest used
   bank index. Reading the complete append-only consumption log, including entries after the resumed
   checkpoint, skips those entries rather than reusing them. That is the correct choice for the stated
   no-reuse rule; restoring only a checkpoint-era bank cursor would not be. Keep the bank immutable and
   bind the log/manifest to its identity and ordered entries, training copy and configuration. Record a
   consumption before returning a restored state for policy use, so a crash cannot leave an exercised
   entry unrecorded. Preserve the lane's existing explicit recovery-attempt record and reconciliation
   (`shop12_mac_lanes.sh:275-313`). Consumption accounting and retained-learning exposure accounting
   are different: skip all consumed entries, but do not count discarded rollout attempts twice toward
   the final exposure fraction. These are implementation notes for the already-specified log-based rule;
   there is no stated instruction to truncate that log or recycle entries.

8. **[note] Pairing, panel origin and the primary statistic are valid; retain their interpretation limits.**
   `shop13_plan.md:56-68` evaluates all twelve cells from Ante 1 on the fixed 300 deals. For each deal s,
   form `D_s = mean_K(blinds(shop13l_sK+AO, s) - blinds(shop13c_sK+AO, s))` over the three matching
   copies; report `mean_s(D_s) +/- 1.96 * sample_sd_s(D_s) / sqrt(300)`. This is exactly the specified
   copies-mean pairing, not 900 independent deals (`logs/shop01c_primary.py:28-29,57-79`). The interval
   is over deals conditional on these three trained copies, as the precedent correctly explains
   (`advisor/shop12_eval_sol_r1.md:20-27`); wins remain a separate descriptive result. The plan's validity,
   stop and gate rules (`shop13_plan.md:60-65,84-88`) must precede the verdict: do not let the generic
   helper's available-pair HURTS branch (`logs/shop01c_primary.py:59-62,80-85`) silently turn an incomplete
   three-copy experiment into the registered primary result. Conditional Ante 5+ summaries (`:66-67`)
   compare different sets of surviving games and are descriptive, not a paired causal late-game gain.
