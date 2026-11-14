# Independent review: jackdaw player-view observation, round 1

Reviewer: fresh GPT-6.1-Sol code reviewer. Reviewed 14 November 2026, SGT.

Reviewed checkout `/home/lostcase/personal_projects/jackdaw-upstream-pr`, branch `player-view-observation`, HEAD `1e585949a4b33431c054816e819f523898adf6bf`, against `upstream/dev` at `7e8dd902bb1014f24ba1a7cc2fc19f691739b9fc`. Code paths below are relative to that checkout; the PR-body path is relative to `balatro_rl`.

This is a source review, not an executed reproduction. I read the complete diff, relevant encoder/engine/binding/wrapper paths, the new tests, the supplied audit and issue draft, and merged PR #30 through `gh pr view --json`. No cargo, Python, pytest, uv, pip or maturin was run. The macOS check results are supplied evidence, not independently rerun results. The only file written is this requested review.

## Findings

### B1 — BLOCKING: Stone bases still escape through `is_best_hand_card`, column 13

**Locations:** `crates/jackdaw-env/src/observation.rs:990` (the player-view redaction immediately below it leaves column 13 intact); `crates/jackdaw-env/src/observation/analysis.rs:221`–245. Both full and padded encoders call this analysis without a visibility mode (`observation.rs:397`, `435`); pack rows use it too (`413`, `451`).

Giving a Stone `id = 0` only removes it from rank groups and straights. The High Card branch separately calls `c.get_nominal(false)` on every face-up playing card. `crates/jackdaw-core/src/card.rs:247`–256 and `932`–935 show that this still reads a Stone's base rank, suit, original suit and face nominal. The winning position sets `self.scoring`, which becomes row column 13. Zeroing columns 0, 1, 2 and 8 does not remove that path.

**Concrete counterexample, derived from the code:** make two otherwise identical face-up Stones the only face-up cards, in fixed slots. In state A their hidden bases are Diamonds 2 and Diamonds 10; in state B change only the first Stone's base/front to Diamonds Ace. Preserve all public fields, card positions and sort IDs. Other hand cards can be face down under The House, or the hand can simply contain these two Stones. Both analyses return High Card, since Stones have no group/straight rank and no flush suit. However, their nominal values are approximately:

- State A: `2 - 10 - 0.0001` versus `10 - 10 - 0.0001`: the second Stone is marked.
- State B: `11 + 0.4 - 10 - 0.0001` versus the same second Stone: the first Stone is marked.

The tiny unique-value term cannot change these inequalities. Thus column 13 changes from `[0, 1]` to `[1, 0]`, although the two visible Stones look the same. The same counterexample applies to an all-Stone Standard pack. No sort action is needed; the comparison holds positions fixed, and the game permits manual hand rearrangement.

**Concrete fix:** make the public best-card flags independent of Stone bases in player view. For example, suppress column 13 on Stone rows in this mode, or give Stones a public, deterministic treatment in the analyzer's High Card selection. Apply the rule to both hand and pack rows, and leave the default analyzer/output untouched. Add full-observation paired tests with at least two Stones and no face-up non-Stone, for both hand and pack, and a padded-output check. Update the documented changed-feature list if column 13 changes.

The existing Stone-hand test (`tests/env/test_player_view.py:216`–225) makes only one card a Stone and leaves the other seven ordinary cards visible. It therefore does not exercise this all-Stone High Card path. The deck/discard variants do not exercise it either. The current claim that best-hand analysis already handles Stone bases safely is incomplete (`notes/decisions/upstream/jackdaw_player_view_pr_body.md:9`); the unqualified indistinguishability promise in `docs/rl-guide.md:83` and `observation.rs:26`–28 is currently false for this in-scope leak.

### B2 — BLOCKING (claim accuracy): universal trained-policy breakage is not established

**Locations:** `notes/decisions/upstream/jackdaw_player_view_pr_body.md:32`; `docs/rl-guide.md:90`; corresponding API text at `jackdaw/env/balatro_env.py:102`–103 and `jackdaw/env/gymnasium_wrapper.py:208`–209.

The PR justifies opt-in by saying column 11 changes “almost every hand row” and would “break every trained policy”; the guide says a policy trained on either view “doesn't fit” the other. The code establishes a semantic observation change, not universal policy incompatibility. The array shapes and action space are identical, so the same policy interface still accepts both. A policy that ignores the changed inputs need not change its actions at all. Also, new cards have `times_played = 0` (`card.rs:242`), and it increments on play (`flow.rs:425`–428); zeroing column 11 changes nothing in a fresh ordinary first hand. No measurement of the fraction of affected rows or policies is supplied.

**Concrete fix:** keep the opt-in choice, but describe the supported risk: “This changes observation semantics and can change the behaviour/performance of existing policies; the default preserves their original inputs. Record the observation mode with a trained policy.” Replace the near-universal row/fixture/policy justification with “would change affected fixtures and policy inputs.” This is a text correction, not a request for another benchmark or a different compatibility policy.

### N1 — NON-BLOCKING: make individual leak paths test-sensitive

**Locations:** `tests/env/test_player_view.py:84`–92 and `228`–242.

The byte comparisons are real, cover all six arrays, and would reject observation differences in the enumerated pairs. But the single aggregate `told_apart` assertion for the combined deck-and-discard Stone test can be satisfied entirely by the discard histogram; it does not establish that the deck variants exercise the outs. Nor do the seed-derived hands explicitly guarantee a straight-gap target. The declared `DRAW_PROXIMITY` and `OUTS` slices are not used to establish this coverage.

**Concrete improvement:** separate deck and discard cases; construct an explicit public flush draw and an explicit public three-rank run; assert that the legacy output changes in the intended slice and that the player-view full output is invariant. Keep the broad snapshot sweeps as additional coverage. This would catch a future omission of the Stone filter from either outs numerator even if the histogram redaction still works.

### N2 — NON-BLOCKING: add a generic-adapter plumbing regression

**Locations:** `tests/env/test_player_view.py:326`–364; `jackdaw/env/gymnasium_wrapper.py:284`–295; `jackdaw/env/balatro_env.py:230`–244.

The added env tests exercise the Rust Gym fast path, VectorEnv, and BalatroEnvironment with exactly DirectAdapter. They do not exercise the Gym fallback or BalatroEnvironment's generic adapter and refusal branches. Static inspection shows `player_view` is passed on these branches, so this is a coverage suggestion, not a discovered flag-plumbing defect.

**Concrete improvement:** use a small delegating adapter that is not a DirectAdapter instance to check player-view reset/step through the Gym fallback; a DirectAdapter subclass suffices to exercise BalatroEnvironment's `type(adapter) is DirectAdapter` alternative. Assert the same Stone/discard feature contract. A refusal-path test can additionally check that the returned observation retains the requested mode.

## Other checks and conclusions

- **Discard and outs logic:** for the described deck/discard/face-down-hand exchanges, the unknown-pool union preserves both integer numerators and denominator, including when the deck is empty. Skipping Stone bases in the histogram, `analyze_draws` and outs is correctly gated on player view. Stone cards remain in the outs denominator as documented.
- **Face-down sources:** the four boss keys plus numeric `flipped_cards` cover normal playing-card face-down dealing in `blind.rs:439`–495. The new predicate deliberately ignores disabled status, which is necessary for previously unseen discards: `blind_disable` flips the hand, not the discard pile (`blind.rs:498`–515). Checking modifier presence rather than its numeric value is conservative for unusual snapshots.
- **Round boundary:** `round.rs:58`–75 moves the held cards to discard and queues `DiscardToDeck`; `event.rs:244`–253 returns them to the deck. Blind reset is handled at `event.rs:260`/`blind.rs:95`–105. I found no normal later-round discard leak caused by a previous boss identity. A temporarily retained key can over-redact an empty pile; it does not expose its identities.
- **Sorting:** visible positions are deliberately encoded and can reflect vanilla's sort. Comparing two different visible orders is not, by itself, a hidden-identity leak. B1 holds the visible order fixed.
- **Default parity:** no default-output regression found in the diff. `player_view` defaults false throughout. The outs refactor retains the same base tests, integer counts, deck-size denominator, division and float32 writes; `analyze_draws(..., false)` retains the old body. All redactions are guarded, and each encoding clears its buffer. No fixture paths appear in the diff, and `git diff --check` is clean. These static checks support the supplied parity/golden-test results without replacing them.
- **API plumbing:** snapshot dict/text encoding, `encode_observation` → `encode_game` → `Game.observation_buffer`, raw PyO3 observation/env_view/env_step, GymEnv including `*_into`, and VectorEnv all reach the configured encoder. Rust vector reset/step paths use `GymEnv::write_obs`. No omitted flag forwarding found. The new public Rust struct field is a source compatibility break for complete literals, accurately disclosed in the PR body. Python arguments are appended or keyword-only, preserving existing calls.
- **Tests and determinism:** the loops use fixed game-seed strings and locally seeded random play; the Wheel search is bounded at 50 fixed deals. These are not unseeded stochastic tests. They can become brittle if the engine's deterministic sequence changes, but no present flakiness is established by source review. The Rust 1,500-state test genuinely checks full/padded agreement and switching; because both encoders share the same analyzer, it cannot detect B1 on its own.
- **PR fairness and provenance:** the acknowledgement of #25/#30 is accurate: #30 filtered hand-derived targets, while the exact-deck calculation remained. The changelog, no-fixture-change statement, API list, disabled-boss treatment, and disclosed mask/`can_use` scope match the implementation. The real-game visibility statements are treated as the supplied Lua-based premises; no live-game validation was performed. Revise the Stone completeness claim under B1 and the compatibility claims under B2 before posting.

OBJECT (blocking: B1 — Stone bases leak through hand/pack column 13; B2 — replace unsupported universal policy/row compatibility claims).
