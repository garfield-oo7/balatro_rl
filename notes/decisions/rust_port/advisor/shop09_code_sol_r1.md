# shop09 obs v2 code review — Sol round 1

Fresh independent static review by GPT-6.1-Sol, xhigh. Reviewed code at `5fb1154` against `4217981`; the live HEAD was `2e7eca1`, whose only additional change is the campaign-log row announcing this review. Read the plan, blast reports and decisions, earlier plan-r3/honesty reviews (actually located under `notes/decisions/advisor/rust_port/`), runtime facts, build reports, campaign evidence, implementation and acceptance tests. No Python, pytest, cargo, builds, games or remote commands were run. Reported Mac results are supplied evidence, not tests independently rerun here. This report is the only file written; no commit or other worktree mutation.

The main public-view implementation follows the agreed gates and Stone policy on both routes. I found no new confirmed hidden-state output in those gate/scrub paths, and no default-v1 output regression in the diff. The freeze objections below concern fail-closed provenance and readout enforcement. The CI calculation and strict unrounded lower-end comparison themselves match the specified 6b rule.

1. **BLOCKING — validity and verdict do not enforce the frozen evaluation implementation/configuration.**

   **Sites:** `scripts/shop09_check.py:346` (`provenance_failures`), `:387` (cross-cell checks), `:568` (verdict provenance checks); related `scripts/obs_version.py:110`.

   `v2_digest` is checked only for truthiness. No check requires the six cells to share a digest, or requires any digest to equal the frozen implementation. Likewise, provenance checking only tests presence of the AO key, not the frozen AO configuration; it does not validate the engine, recipe flags or consistency between `flags.obs_version` and `obs.eval_obs_version`. `check_pair` compares version labels, not digests/configuration. The build worker explicitly disclosed the missing six-cell digest check in `build/shop09_check_notes.md` under “Could not determine”; it remains unimplemented.

   **Failure scenario:** supply complete, individually valid A/AO results from different v2 builds in separate results files (the CLI supports that). Every model hash and deal can be correct, but each cell can carry a different nonempty digest. Validity returns PASS and verdict computes KEEP_BASE/ESCALATE_TO_OWNER for a mixture of implementations. Even six cells consistently carrying an obsolete digest are accepted. An AO identity with an altered rule configuration is also accepted. Per-job cache equality and `merge_chunks` protect chunks of one job, not this cross-job/readout boundary.

   **Suggested fix:** make validity/verdict consume the frozen expected evaluation identity/configuration (an explicit pinned manifest or equivalent). Require the exact v2 digest across all six cells and against that pin; require the approved flags, engine evidence, recorder/bell configuration and frozen AO config, with only declared arm/copy differences. Refuse contradictory version labels/flags. Add refusal tests changing one cell's digest, all cells to an obsolete digest, `flags.obs_version` to v1, engine evidence and AO config; each must produce no decision. A new digest/cache after an amendment must not silently satisfy the old freeze.

2. **BLOCKING — the per-seed verdict route is bound to validated blinds, but not to validated provenance.**

   **Sites:** `scripts/shop09_check.py:396`, `:539`, `:573`.

   Validity stores model/version fields and per-deal blinds, but not the canonical full cell identity. With `--results`, verdict binds the whole input by SHA256. With `--per-seed` alone, that file-hash check is bypassed; verdict compares only the blinds against validity and separately checks the newly supplied identity against broad provenance requirements/the historical model pin. It never compares that identity with the identity validity examined, nor verifies the original results hashes on this route. The stored validity model/version fields are not used in that comparison.

   **Failure scenario:** generate a passing validity file, then use a recorded folder from another run/build with the same final blinds and a different nonempty digest or other changed provenance. The per-seed-only verdict accepts it as the validated cell. Similarly, validity can have examined a different model (validity only requires the arms of a copy to agree), while the recorded source supplies the pinned model hash; matching blinds are sufficient to bridge the unrelated evidence. Equal final blinds do not establish equal trajectories or validity evidence.

   **Suggested fix:** store each cell's canonical full provenance hash in validity and compare it with every verdict source after the same narrowly defined record-key normalization. Bind the recorded rows and validity evidence to the same run as well: verify/reload the hash-pinned original results, or provide an export manifest tying recorded inputs to those results. Add a test that changes only a recorded identity's nonempty digest/config/model association while preserving all blinds, and require refusal. Retain the whole-results SHA256 binding already present on the results route.

3. **BLOCKING — the existing generic primary readout still silently pairs v1 and v2 rows.**

   **Sites:** `logs/shop01c_primary.py:54`, `:64`, `:90`; the new validator at `scripts/obs_version.py:95` is not called there.

   Section 5 requires refusal of cross-version pairs outside the pinned section-6 exception. The blast reader explicitly identified this existing reader (`blast/versioning_readers.md`, section 1.6), but it was left unchanged. Once the new rows are recorded, the following command passes its row/coverage checks and emits the old HELPS/HURTS-style verdict without provenance or the shop09 exception/validity checks:

   ```text
   .balatro/bin/python logs/shop01c_primary.py --arm shop04c --suffix +ov2+shopAO --base shop04c --base-suffix +shopAO --data data/jackdaw_0.2.3/per_seed.csv
   ```

   **Failure scenario:** a routine use of the established comparison CLI creates an unauthorized cross-version conclusion from the new rows. Merely adding an unused shared validator does not enforce the readout contract.

   **Suggested fix:** preserve the historical v1 behavior, but reject v2 inputs in this CLI until it can load/validate their provenance, or wire it to the shared validator with no historical exception. Direct the special v2-versus-v1 comparison to `shop09_check.py`. Add a CLI refusal test using the command's names and exact panel coverage. Audit the other generic identity readers too: `scripts/panel_compare.py:109` still ignores the new obs block/digest when comparing otherwise matching v2 identities.

4. **SHOULD-FIX — an all-face-down hand violates the declared v2 observation range, and the H7 fixtures miss it.**

   **Sites:** `scripts/honest_view.py:164`–`:176`; mirror `native/crates/balatro_native/src/honest.rs:225`–`:251`; `tests/test_shop09_h7_ranges.py:102`.

   **Failure scenario:** the initial House hand (or Mark with Pareidolia) has no visible cards, no tally-suppression joker, and scores are allowed. `score_bounds_v2` returns `(need, [])`. The summary initializes `best_score=-1` and writes `hand_summary[0] = -1 / need`, plus a High Card marker despite no scored candidate. This is below the declared Box lower bound of zero. Both routes reproduce it. This behavior is inherited from v1's `features_from`, so it is not a default-v1 regression or hidden-information leak, but it contradicts the v2 H7 range claim. The range suite's H1 House fixtures are after a discard (which introduces a face-up card); the transition tests reach the all-down initial state without range assertions.

   **Suggested fix:** on v2 only, fill score fields only when allowed AND candidates exist, while still computing the public gaps, counts and hidden menu. Add first-observation House and all-down Mark/Pareidolia fixtures to the range checks on both routes. Keep the historical v1 output unchanged and document the inherited behavior being corrected.

5. **SHOULD-FIX — H5's purported red evidence never measures a lookahead decision, and active option comparisons can be empty.**

   **Sites:** `tests/test_shop09_lh.py:59`, `:70`–`:93`.

   **Failure scenario:** `test_lh_v1_reads_the_pile_order_red_evidence` claims that v1 per-option values differ, but never calls `choose`, never compares a score or option value, and never asserts anything about its collected `outs`. Its sole assertion checks that the v1 canonical keys differ for the separate twin-metadata fixture. Meanwhile the active v2 tests compare `last_options` without asserting it is populated; a regression that bypasses search and always returns the best immediate play can leave both option lists empty and satisfy that part of H5.

   **Suggested fix:** name the existing red test for what it actually demonstrates (private metadata in the v1 canonical key; v1 already canonicalizes ordinary pile permutations). For required active v2 cases, explicitly require nonempty search values with both play and discard alternatives, including the harmless-Stone and Pillar cases, and compare those values plus the root score and semantic choice. Add a separate exercised deal-seed/private-key red control if claiming a changed v1 search value. The external report of populated options should become executable guards.

6. **SHOULD-FIX — the exposure-count assertion accepts any positive count.**

   **Site:** `tests/test_shop09_versioning.py:153`.

   **Failure scenario:** `expected_count == actual_count or actual_count > 0` passes for any positive, incorrect counter (for example, a constant 1 for a long game). The subsequent inequalities also pass if all difference counters are zero. Thus this test does not substantiate the descriptive exposure-count correctness it appears to check, though its observation-trajectory comparison remains useful.

   **Suggested fix:** have the trace helper retain termination/truncation and assert the exact number of decision observations, including reset and excluding the terminal observation. Add gated and non-gated positive controls with expected condition/difference counts, and snapshot the live RNG/table/memo/wrapper state around shadow reads in those cases. Define whether AO's intermediate rule-swap observations count as “decisions”: the wrapper currently counts them too, although its docstring calls every count an agent decision.

The implemented default-v1 branches, per-job cache identity equality, frozen Stone candidate literals, full-owned-card suppression predicate, fixed per-reset S9 reseed and strict 6b threshold are consistent with the supplied design on static inspection. This is not a blanket certification beyond the reviewed states and dependency argument. Resolve findings 1–3, rerun the affected acceptance checks on the authorized compute machine, and submit the fixes for round 2 before the separate freeze review.

DISAGREE — blocking findings 1, 2 and 3.
