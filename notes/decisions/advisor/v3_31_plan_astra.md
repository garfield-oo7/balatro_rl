# v3.1 build plan review, GPT-6.3 Astra (council step 1, 15 Dec 2026)

Saved by the v3.1 thread from the delegate's final message; links shortened to repository-relative paths (`~` for the
home). Coordinator's notes on each finding: `notes/decisions/v3/v31/council.md`.

## Verdicts

1. **Scope.** Yes. Build the entity actor-critic and dynamic hand scorer. Defer two-step Tarot targeting.
2. **Observation.** The 436 × 6 reference layout is correct. The 12-card cap needs an explicit treatment of real overflow before launch.
3. **Policy.** Plausible at 30M steps with A2's settings. The menu bias survives. Losing ordered consumable information and direct shop context are the main learning risks.
4. **Ablation B.** A2 is the right twin. The comparison measures the combined architecture and hand-support change. Record the remaining differences and freeze the interpretation before training.
5. **Checks.** Add an independent check of sampled combinations above eight cards, a real overflow case and an end-to-end check of which logits the policy uses.

## Blocker

### 1. A fresh Turtle Bean exceeds the planned cap in ordinary play

`notes/decisions/v3/v31/build_plan.md:34-36`, `:85`

**Failure.** H5 requires zero overflow, yet the plan explicitly includes Turtle Bean among the hands it supports. Red Deck starts at eight cards. A fresh Turtle Bean adds five. Jackdaw applies the full increase and draws to that limit. The Serpent can also produce hands above 12 through repeated small plays or discards.

I checked the pinned Jackdaw source in the A2 job copy, including the +5 configuration (`~/personal_projects/balatro_rl/jobs/v3a2/run/native/third_party/jackdaw/crates/jackdaw-data/src/generated.rs:2880`), the size change (`.../jackdaw-core/src/cards.rs:120`) and the draw rule (`.../jackdaw-core/src/flow.rs:162`).

This is a real exposure. A2's saved games include 16 blind entries with a fresh Turtle Bean. For example, training copy 2, game deal 1100541 (`jobs/v3a2/run/eval/v3_0_short_30M_dev/ckpt/v3_0_short_s2_V3AO1_part6of12.jsonl:40`) entered The Window with Turtle Bean at +5 and Reserved Parking, with no hand-size reduction from either joker.

Under the proposed encoding, selecting card 13 alone gives a play row with zero selected cards. Selecting cards 2 and 13 looks like selecting card 2 in the reference fields. The hand head consequently receives incorrect card counts and selected-card features. A zero count on a small sample would miss this.

**Fix.** Keep the owner's 12-card cap for the first experiment if desired. Distinguish an omitted selected card from padding, preserve the true number selected, and count affected decisions and games in training and evaluation. Make H5 require zero missing references for positions 1-12 and correct, explicitly tested overflow handling beyond 12. Inject a fresh Turtle Bean and a Serpent hand above 12 on both routes. If the intended contract instead requires every selected card to be visible, increase the cap before freezing the recipe.

This blocks the launch contract as written. It does not justify changing the action budget or adding another training arm.

## Other findings, ranked

### 1. Test the sampled action against its actual cards above eight

`build_plan.md:81-87`

Both table builders enumerate action types in increasing order. Play and discard each contribute at most 218 entries. The v3 whole-table subsample preserves their prefix. I found no path to a play or discard at index 436 or above. See `native/crates/balatro_native/src/table.rs:169-244` and `scripts/compat_env.py:295-361`.

H1 and P2 stop where the important new behavior begins. At nine cards, each action type retains 218 of 381 combinations. At twelve, it retains 218 of 1,585. Two routes can agree on a wrong mapping, and H5 only checks that a mapping exists.

For injected 9-12-card hands, compare every reference directly with the corresponding action table entry, including its kind and exact ordered card positions. Repeat with a different table random seed. Check selected and kept counts against the raw rows for a few sampled entries, including the last card. Include a face-down and a Stone card beyond position eight in H4, with the table random seed held fixed across hidden-state changes.

I found no new hidden-information channel in the proposed positions themselves. Preserve the existing public-card processing over the entire enlarged hand.

### 2. The new actor loses some information A2 could use

`build_plan.md:44-64`, `scripts/shop_head.py:134-141`

A2's shop context includes the raw global features, ordered joker and consumable rows, held-key embeddings and pooled offers alongside the latent. The proposed latent-only projection removes those direct inputs. The new entity pools recover much of the information, but consumable rows have no position feature. Swapping two consumables leaves their pooled representation unchanged, while the residual action indices used for in-hand consumables can change meaning.

Add a normalized slot position to the consumable encoder, or explicitly accept this limitation and record in-hand use. I would keep the latent-only shop projection for this run and avoid adding a second copy of every pooled feature.

The separate encoders, 64-wide entity blocks, 256-wide trunks, input LayerNorm and sum/max/attention pooling are reasonable starting choices. I would leave A2's optimizer settings intact. Removing the hand index term is defensible because sampled slots change meaning. It also removes a shortcut A2 could exploit on ordinary eight-card hands. Compare the early learning curves before attributing any slowdown to the optimizer.

### 3. Test the final logits through all policy entry points

`build_plan.md:54-64`, `scripts/scored_menu.py:56-82`

The planned initial weights correctly preserve A2's five-channel menu bias. A parameter update alone cannot establish that training and greedy evaluation use the same logits.

On one mixed batch, check that:

- A newly initialized hand scorer gives exactly the menu bias on play and discard rows. Perturbing the index output leaves those rows unchanged.
- A legal in-hand consumable retains its index output, including when its index is below 436.
- Shop and pack rows use their own scores and suppress unpopulated positions.
- `forward`, `evaluate_actions` and `get_distribution` agree on masked action probabilities for the same observations after an update. An empty entity set produces finite values and gradients.

Keep the existing official-wheel and AO1 checks. Fold these assertions into P1 and the existing smoke.

### 4. Freeze the comparison and distinguish recipe flags from launch settings

`build_plan.md:10-11`, `tests/test_v3_trainer.py:249-258`

The `ABLATION_A2` fixture includes `--stop-at 07:40` and the three-lane thread settings. The owner's launch decision (`notes/decisions/v3/decisions.md:33`) removes the baked stop time. S1 can also select different thread counts. Keep the recipe equality test and separately record the actual launch and recovery settings.

Freeze the 30M greedy V3AO1 comparison on the same 1,000 V3_DEV game deals per training copy. Report paired wins by training-copy twin, a deal-clustered interval for these models, and the spread across the three twins. Keep the 5M and 15M curves diagnostic. Record skips by ante, Boss clears, actual hand lengths above eight and twelve, and overflow.

The same training seed does not produce matched initial weights across different architectures. Different episode lengths also move the shared training deal streams through the schedules at different times. Record native build and observation digests, model hashes, restart points and deal counts. Use A2's saved results under its original provenance. Keep the recipe claim exploratory.

### 5. Defer two-step Tarot targeting and correct the evidence used to justify it

`build_plan.md:6-8,20`, `scripts/v3_eval.py:121-135`

I independently counted 528 Arcana openings, 254 `UseConsumable` Tarot actions, 3,006 Tarot `BuyAndUse` actions and 734 Tarot `PickPackCard` events across the 3,000 A2 games. These count different actions. The 0.08 figure describes one action type. It understates Tarot interaction if read as total Tarot use. The hand-event stream contains 78 in-hand Tarot uses, about 0.026 per game. I could not reproduce the plan's 0.07 in-hand figure from that stream.

The existing reference layout already carries three ordered targets. Changing targeting now would also change the number of decisions and the reward horizon per game. Leave it out. Revisit it if the speed smoke fails because of targeting work or the later readout shows poor use despite available opportunities.

## Checks and limits

I reviewed plan commit `3b928da6`, the accepted advice and owner decisions, the v3 contracts, the existing actor and critic, both table routes, the public-card processing, the trainer recipe and the parity fixtures. I read all three A2 launch manifests and all 3,000 saved V3_DEV game records. The records reproduce 408 wins, 131,577 hand decisions and 719 decisions with the hand-size setting or actual length above eight across 155 games.

I did not inspect the builders' new implementation, edit files, run tests, build native modules, train or evaluate. Learning speed, peak memory, runtime parity and win-rate improvement remain unverified.

**Build as written: 7/10.** Resolving the reachable overflow case and adding the sampled-card and final-logit checks would raise this to **9/10**. I would proceed with the planned architecture after those changes, without another ablation or a Tarot redesign.
