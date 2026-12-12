# BLOCKERS FOUND 2

Both round-one blockers are fixed. Two A6 checks need correction before the three Mac launches.
I reviewed `1497a5d02..32dc5a51` in `scripts/`, `native/` and `tests/`, plus the night plan through
`82a730eb`. The two later commits changed only notes.

## B3. A6 can report zero after a real overflow

`notes/decisions/v3/night1_plan.md:30-31` requires zero overflows and zero subsampled tables.
`native/crates/balatro_native/src/native.rs:369-372` emits both counts at episode end.
`scripts/train_ppo_baseline.py:83,130,146,168-175,208-210` puts them in 200-episode queues and prints
their means only at rollout end. With 8,192 steps, more than 200 episodes fit whenever games average
under about 41 steps. Earlier events can disappear before the first log entry. The AO episode log
also omits both fields (`scripts/joker_order_layer.py:226-231`).

I fed the real `stats_callback()` 201 synthetic episode endings before one rollout ended. Episode 1
had one of each event. The logger recorded 201 episodes and 0.0 for both checks, identical to a clean
rollout. Moving the events to episode 201 produced 0.005 for each. A missing reference can leave
a legal shop action without a score (`scripts/v3_policy.py:212-216`). The log cannot certify A6.

**Smallest fix.** Count these two fields cumulatively per process, like `balatro/dead_ends`, and
gate on those totals. Keep `run/forced_exits` as a mean. Test an event followed by 200 clean episodes
before one dump. `tests/test_v3_integration.py:81-84` currently checks only the key names.

## B4. The disk projection can stop all three healthy copies

`notes/decisions/v3/night1_plan.md:32,39-43` projects bytes written per 100k steps against a 5 GB
directory size cap. The trainer saves every 6 updates, or 49,152 steps, and prunes older saves.
The 1M interval governs retention (`scripts/train_ppo_baseline.py:269,352-373,1040-1042,1169-1177`,
`scripts/v3_train.py:340-349`).

I serialized the 2,304-action V3Policy in memory with a short empty rollout buffer. The fresh zip
was 9.0 MB. With zero-filled Adam moment tensors for all parameters it was 26.3 MB and loaded back.
This is a size check with synthetic optimizer state, not a Mac measurement. The policy alone has
2,157,188 float32 parameters. The plan's 9.4 MB estimate misses the cost of the two moment tensors.

For example, four hours at the gate floor of 450 steps/s gives 6,480,000 steps per copy. Each writes
131 periodic zips. Running `ckpt_to_prune` with the recipe leaves 9 per copy after pruning. Across three
copies that is about 10.3 GB written but only 0.71 GB of periodic zips retained before the stop save.
Projecting gross writes would fail A6 on checkpoints alone even when the directory fits.

**Smallest fix.** Measure `du -sk` on the absolute job directory after the build and tests. Count that
baseline once. Project only growing logs by step rate. Add the measured zip and bundle size times
the retained count, with room for a save in progress and the stop save. Keep the absolute 5 GB cap.
Both AO and deal logs grow per episode, including games with no shop exits
(`scripts/joker_order_layer.py:226-239`, `scripts/v3_train.py:113-134`).

## Verified fixes and launch paths

- B1 passes. Both encoders expose the public card count before padding at index 184 (`native/crates/balatro_native/src/public.rs:858`, `scripts/public_view.py:581`). The slot term excludes hands above eight (`scripts/slot_head.py:71-74,122-127`). The Serpent fixture and active-slot comparisons passed.
- B2 passes. Both saved kwargs and the loaded policy are checked before a game or cached result contributes (`scripts/v3_eval.py:167-177,211-212`, `scripts/rust_shop_panel.py:407-416,532-533,553-561`). Both `mass` and `ln3` were refused at both checks.
- All three recipe variants parsed with distinct names and deal prefixes. The first retained trial zip is `ppo_540672_steps.zip`. The evaluator resolves its parent run, accepts the environment flags and admits all ten requested V3_DEV deal IDs.
- The windowed rate starts at rollout two. SB3 dumps the preceding update's losses then. The amended `TZ=Asia/Singapore` gives 07:40 SGT. The boundary callback saves before exiting. Mid-shop replay passed with the v3 reward and visit cap.

## Non-blockers

- Use `--out eval/trial_500k` from the job root. The path at `night1_plan.md:20` repeats `jobs/v3/run`.
- Wait for the zip's `artifacts.jsonl` hash before loading it. The bundle precedes the zip, which SB3 writes in place (`scripts/v3_train.py:252-259`, `scripts/train_ppo_baseline.py:1157-1165`).
- Sample RSS during updates. Observations and masks alone use 932,937,728 bytes per copy, before minibatches and gradients. The Mac peak and throughput remain unmeasured here.

I ran 41 targeted unit tests at reduced priority on two cores. All passed. I ran no training, evaluation or Mac jobs.
