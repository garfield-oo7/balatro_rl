# Keep each v3.0 move selectable in one decision

I recommend option (a) with **2,304 actions and 2,304 logical shop slots, stored as references**. Score only populated rows.
Keep the 93 inputs per scored row, describe all three targets and keep float32. Defer two-step targeting.
This changes the proposed observation format and needs owner approval before S1. No cap alone fixes the missing third target.

I reviewed `f25c27512`, P0's saved outputs and the installed SB3 and sb3-contrib 2.9.0 sources.
Rust filenames below are under `native/crates/balatro_native/src/`, project Python filenames under `scripts/`,
and plan and P0 paths under `notes/decisions/v3/`. The memory and operation counts are arithmetic estimates.
I ran only in-memory checks on saved counts and synthetic arrays. No Mac timing, training or evaluation.

## What would block launch

- **The shop can hide whole cards.** P0 forced Charm, then let the engine deal each pack. With eight cards and nothing held,
  101/399 packs exceeded 192 rows, median 139, maximum 341. This measures that pack setup, not the frequency per game
  (`p0/probe.py:67-75`, `p0/natural.py:21-33`, `p0/natural_out.txt:1`). Late picks lose to earlier entries in table order.
  The head fills every later logit with -1e8 even if the legal mask allows it (`shop_head.py:144-157`).
- **The hand head can score the wrong cards.** Two suit Tarots and two jokers need 642 entries. At five jokers, two,
  three and four such Tarots need 651, 744 and 837. At 640 the 651 case kept 215 plays and 212 discards.
  Slot 215 now discards while the head treats it as a play (`p0/checks_out.txt:10`, `p0/probe_out.txt:38-42,100`,
  `slot_head.py:41-68,112-126`). Counting shop overflow after table sampling misses both this error and earlier pack losses
  (`table.rs:75-83,209`, `native.rs:463-475`).
- **Two target fields tie distinct moves.** For a suit Tarot, (0,1,2) and (0,1,7) have identical first two targets and count.
  A shared row scorer cannot learn different logits for them. On eight distinct synthetic cards, grouping all 56 triples
  by the first two left only 21 distinct rows. Put the third public target in CARD[43:58] only on three-target consumables.
  Those rows never describe a Standard pack playing card. This distinguished all 56 in the same check. Keep Death ordered.
  See `build_plan.md:79-88,179`, `shop_view.py:17-24,48-54`, `rust_shop_view.py:355-371`, `shop_head.py:128-142`.

## Choices and learning

| Option | What the network can choose and learn | Main risk |
|---|---|---|
| (a) Raise both limits | Each represented card and target combination gets one joint choice and one learning signal. Shared weights let related targets learn together. | 384 misses 410, 512 misses 521, 768 covers 652 and 745 but misses 931. Even 1,024 actions miss 1,057 at hand ten. Dense padding costs grow with the limit. |
| (b) Count only at 640/192 | The remaining moves still get direct credit. The absent moves get no practice. A later pack card may lose every target. | Earlier rows get preferential exposure. Random deletions change which cards receive the slot score and add noise across similar hands. Fails N3 even with perfect counters. |
| (c) Choose item, then targets | Separate the item's value from the conditional target choice. One item no longer gets 92 chances against a single skip. Can cover all eight-card targets if both masks are exact. | With two environment steps the first choice gets delayed credit, fewer game moves fit the same budget and the pending choice must survive resume. Both routes must agree on forced cards, visit and episode caps, rewards and discounting. Estimated 2 to 3 extra build days per brief. |

The shop output starts at zero (`shop_head.py:91-96`). With equal logits, 92 legal rows for one Tarot get 92 times
the sampling probability of a one-row item. Similar outcomes can reinforce the item while conflicting outcomes give noisy
evidence about individual targets. Padding adds no exploration. The critic's sum also weights an item by its number of rows.
Track item probabilities separately from conditional target probabilities. A high row entropy can hide choosing one item every time.
Two-step targeting must cover held uses in hand play too. A flat second-stage list still needs room for up to 218 combinations.

## How to preserve indices and fit the Mac

1. Keep the actual play and discard blocks in enumeration order, with no gap for absent blocks. In v3 reject excess length
   **before** the whole-table draw in both `table.rs:179-209` and `compat_env.py:325-354`. A prefix-only repair at 640
   could reserve those blocks and sample only the suffix, but would still discard other moves. Keep AO's shop swap entries.
   Retain separate counts before the 218-per-source draw (`table.rs:108-116`). The larger table cannot restore those losses.
2. At eight jokers, four held cards and five pack cards, the pack bound after that draw is
   `1 + 8 + 4 + 9 × 218 = 1,975`, or 841 on eight cards with duplicates. The hand bound at 14 cards is
   `436 + 28 + 8 + 14 + 4 × 219 = 1,362`. I checked all 86 saved type totals. The largest P0 case has 2,191 rows
   with five held cards, beyond the four visible slots (`p0/report.md:21-45,75-103`, `v3_shapes.py:12-23`).
   2,304 covers those cases with margin. It is no engine-wide bound. Hand uses still score by index, and hand sizes above
   eight still lack full slot support (`build_plan.md:231-238`). Check actual hand length before enabling the slot head.
3. Store 64 × 63 base rows, one per (action type, entity), 32 × 15 scrubbed public target cards, and 2,304 × 4 indices
   (base and three ordered targets, one-based with zero absent). These proposed storage limits also need overflow checks.
   Set NCARDS from the references. Gather only populated entries, score them and scatter to the original action indices.
   Pool the same entries for the critic, with zero for an empty set. Keep all three keys out of both flattened trunks
   (`shop_head.py:67-72,99-105`, `v3_policy.py:44-59`). Never interpret the 63-column storage as the legacy swap head.
   Synthetic reconstruction matched direct rows for 841 and 2,191 entries. This still needs real route and gradient tests.

## Cost per training copy

`native_env.py:49-68` gives 235 + 120 + 120 + 28 + 90 + 75 + 5 + 61 + 184 = 918 fixed floats plus five menus of length A.
For 8,192 steps, dense observations use `(918 + 5A + 93R × b/4) / 32` MiB, with R rows and b bytes per shop value.
Add `A/32` MiB of float32 masks and 0.25 MiB for an int64 action and six float32 scalars per step
(`stable_baselines3/common/buffers.py:746-758`, `sb3_contrib/common/maskable/buffers.py:166-183`).

| A / R | Observations MiB, float32 / shop float16 | Full buffer MiB, same order | Critic / actor row work, billion multiply-adds per minibatch |
|---|---:|---:|---:|
| (b) 640 / 192 | 686.7 / 407.7 | 706.9 / 427.9 | 2.52 / 4.15 × p |
| (a) 1,024 / 384 | 1,304.7 / 746.7 | 1,336.9 / 778.9 | 5.03 / 8.30 × p |
| (a) 1,024 / 768 | 2,420.7 / 1,304.7 | 2,452.9 / 1,336.9 | 10.07 / 16.61 × p |
| (c) 640 / 64, first stage only | 314.7 / 221.7 | 334.9 / 241.9 | 0.84 / 1.38 × p |
| Proposed references, 2,304 slots | 817.7 float32 | 889.9 float32 | 6,400 / 10,560 multiply-adds per populated row |

The proposal adds `64×63 + 32×15 + 2,304×4` floats per step to the fixed inputs and menus. Three buffers total 2.61 GiB.
Relative to 640 actions, wider menus and outputs add about 2.62 billion multiply-adds per minibatch at width 128.
Option (c) assumes a separate target scorer. Its pending state, scorer and extra decisions cost more than the table shows.

For 2,048 decisions, p is the fraction in shop or pack. The actor runs `100×64 + 64×64 + 64` per row there.
The critic runs `100×64` on **every** row before masking (`shop_head.py:59,128-157`, `v3_policy.py:49-59`).
Five epochs mean 20 such minibatches plus rollout inference. At 768 rows one float32 critic input takes 600 MiB and
each 64-wide activation 384 MiB. Flattening can temporarily duplicate the shop array, and minibatch selection copies it
again in slices (`stable_baselines3/common/buffers.py:62-75,128-140`, `sb3_contrib/common/maskable/buffers.py:194-225`).
Buffer totals exclude these peaks, gradients and the runtime. No measured steps/s follows from this arithmetic.

## Float16 is viable for storage with matching inputs

Binary16 represents flags and integer IDs through 2,048 exactly. A NumPy round trip of those IDs was exact. Fractions
and log costs round. Check finiteness, including raw joker x_mult (`rust_shop_view.py:136-154`). Keep computation float32.
SB3 casts Box values to float32 for both extractors, even the actor that ignores shop rows. The head also casts explicitly
(`stable_baselines3/common/preprocessing.py:107-120`, `sb3_contrib/common/maskable/policies.py:165-166`, `shop_head.py:130`).
Changing just the space would round stored observations after action selection, perturbing PPO's probability ratio
(`sb3_contrib/ppo_mask/ppo_mask.py:352`). Native readers decode float32 bytes (`native_vec_env.py:156-158,179-184`,
`native/python/balatro_native/__init__.py:56-58`). Cast after decoding on every path and match Python evaluation.
Never reinterpret the bytes. Keep normalization off for observations. Half storage alone leaves dense compute unchanged.

## Proposed first approved Mac night gates

- Require zero whole-table drops, storage overflows, slot mismatches, legal shop moves without a scored row, nonfinite values
  or Rust versus official-wheel differences in ordered actions, targets, masks and execution. Include the P0 extremes,
  absent discard, forced cards, third-target-only changes and AO exit. Count larger-hand combo sampling separately.
- Before the first weight update, require maximum absolute stored versus recomputed log-probability difference ≤ 1e-5
  on matching inputs and masks. Check the actor and critic both update. Repeat the route check after reload.
- Run three copies together for five minutes through complete updates. Require each ≥ 450 steps/s by elapsed step
  differences, peak RSS ≤ 4 GB per copy and no sustained swap growth. Record collection and update times, populated rows,
  peak memory during flatten and backward, and official-wheel games/min. Confirm through the 500k smoke before production
  (`build_plan.md:188-191`, `ADVICE.md:234,247`). At 450, 30M needs 18.5 hours, hence three 8.5-hour windows.
  If a gate fails, hold production. Profile the failing stage before changing the recipe or accepting fewer choices.
