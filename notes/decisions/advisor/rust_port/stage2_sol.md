Stage 2 council, round 1 — GPT-6.1-Sol

Verdict: **OBJECT (blocking)** on commit `87c0b73`.

The implementation and evidence cover most of the stage very well. Two coordinator decisions weaken explicit frozen requirements. Neither is an unexplained engine-rule difference, and neither is authorised by the owner's decision to include `saved`. A green suite currently encodes these exceptions rather than resolving them.

Review scope: `git diff 5066526 87c0b73 -- scripts tests`, the brief, frozen plan sections 3/5, stage report, facts/plan draft, supporting build notes and follow-ups, campaign log, converter/exporter, scoring and observation code, and relevant parity/control tests. The checkout advanced to `bd04de4` during the review; `git diff 87c0b73 HEAD -- scripts tests` is empty, so the reviewed implementation remains the requested commit's. No sub-agents, commits, training, panels or forbidden game seeds. Diagnostics use CPU 6 and one thread; pytest cache and Python bytecode writes are disabled. The supplied clean-suite result (398 passed, zero skipped, plus seven Python converter checks) is accepted as evidence, not claimed as my own rerun.

**Blocking objection 1 — the agreed full-result contract still refuses a known supported Python case.**

`scripts/rust_score.py:575-578` adds a hand to a saved play to suppress Rust's round end; `:599-603` refuses when that changes scoring. The concrete, already recorded counterexample is `sv11_bones_acrobat`: the old engine returns a full result, including `saved=True`, whereas the port raises. `tests/test_rs_score_saved.py:150` (`test_acrobat_saved_play_fails_closed`) makes this refusal the expected passing behaviour. `notes_saved.md`, “Open issues”, item 1 also identifies Dusk, and `stage2.md` decision 15 explicitly defers the gap to Stage 3.

Failing closed is the right safety behaviour while building, but is not parity. The frozen plan at `jackdaw_rust_upgrade_plan.md:209-225` requires every agreed result field, regardless of callers, and says a combination without an exact route blocks Stage 2 and goes to the owner. Decision 1 explicitly adds `saved`; it does not exempt Acrobat/Dusk or permit a refusal because production currently uses `full=False`.

Required resolution: implement an exact route preserving last-hand scoring and all agreed effects, and compare all 11 fields on saved Acrobat and saved Dusk fixtures (including round-end effect controls). Alternatively obtain an explicit owner amendment naming the excluded cases and the altered Stage 2 acceptance contract. Do not substitute `None`, omit those fixtures, or turn the parity assertion into an expected exception. I accept the extra-clone technique on the cases where it is demonstrated exact, but cannot ratify decision 15's deferral.

**Blocking objection 2 — transferred observation parity is replaced by a column exclusion.**

`tests/test_rs_feat_support.py:315-324` classifies any out-of-round `global` difference confined to `REBUILT_COLS` as `obs_compat_installed`. `tests/test_rs_honest_gate.py::test_honest_A_gate_on_every_21_record` consequently accepts 860 unequal golden observations. Separately, `tests/test_rs_obs_compat.py:110-146` changes the transferred-state expectation from 2,251 equal to 1,388 equal. Its attribution at `:140-142` proves only that *some* B/C/D/H path differs in the same snapshot. It does not derive each observed field's expected difference or reject arbitrary values in those columns on those already unequal cases. The nominal control `tests/test_rs_honest_gate.py::test_obs_compat_class_control` asserts two set-membership facts; it never corrupts an observation and exercises the classifier.

The mechanism is understood: the final converter writes Rust's transition state, but `ObsCompat.installed()` lacks the Python timing history. Understanding why the layer lacks that context does not restore the observations. The plan at `:327-337` allows named rule fixes/Aura or reconstruction of Python's feature values; other retained feature corrections need an explicit owner amendment. The build plan's step 7 likewise requires all six golden keys and says to rebuild or ask the owner per field. Coordinator decisions 10/14 cannot replace that requirement with a broad class. Native T's equal observations are valuable evidence for native play, but do not make the stated transferred A gate pass.

Required resolution: export/install the observation context needed by the compatibility layer (or provide another exact transfer observation route), restore full-key equality except individually evidenced rule-fix/Aura effects, and add mutation controls on the formerly excluded columns. If intentionally dropping transfer-observation parity instead, obtain an explicit owner amendment with the affected fields and gate scope. At minimum an interim exclusion would need exact per-field expected values and corruption controls; presence of a mapping path and a pinned unequal count are insufficient.

**Gate assessment.**

Golden walks are regenerated on permitted game seeds, with 2,147 legacy and 2,151 honest observations. Decision 6 reasonably preserves the original protocol and frozen minimums rather than panel-specific counts: the recorded 1,158 scored, 305 differing-bound and four hidden cases clear 800/50/4. The per-combo comparisons use the common 11-field constant; saved fixtures contain both true and false answers, including the engine-debuffed Mr. Bones case. Objections 1/2 prevent treating the entire A gate as complete.

Discard evidence is substantive: native lockstep for both table sizes compares draws, seed inputs, drawn cards, combo lows and best lows, not just final menus (`test_rs_discard_gate.py` and `test_rs_feat_support.py`). The stale memo is deliberately preserved, resets per episode, and is written before PlayHand; its limitation to steps through the wrapper is documented for Stage 3. Converter audit, no-drift, round-trip, history controls and the 20 independently built Part B boards are present (`test_rs_convert*.py`, `tests/parity/check_convert.py`). Missing-history behaviour remains a Stage 3 caller obligation, not evidence of a failure in the fully tracked exports.

C meets its literal sample requirement: four environments each have 300 games, plus two checkpoint-driven sets. The report honestly states that the four B trajectories are the same games, mostly Ante 1, rather than 1,200 independent deals. The checkpoint drivers add depth to Ante 6. The unreached rule-fix situations have dedicated fixtures. I do not require another C batch solely to salt the B policies; these are integration checks, not a performance estimate for the learned recipes. Their passing counters cannot waive objection 1's full-field requirement.

**Coordinator decisions, individually.**

| Decision | Review |
|---|---|
| 2 | Confirm with decision 18's correction: identity where demonstrated, scatter where necessary. |
| 3 | Confirm deck order convention and native/drawn-card checks; named trajectory divergences remain visible. |
| 4 | Confirm B plus checkpoint D as integration drivers, without claims about model quality. |
| 5 | Confirm seed blocks and exported seed checks. |
| 6 | Confirm regenerated protocol/minimums rather than identical panel counts. |
| 7 | Confirm Q5–Q10: explicit Python converter checks, deterministic controls, BoardSequence in Stage 3, T here, Part B here, regenerated Python records. |
| 8 | Confirm native G40 reproducer and next-action refusal; require every future transfer-and-play caller to supply the action. This is a narrow documented substitution for an impossible transferred pre-roll. |
| 9 | Confirm council admission route for G23/G27/debuffed targets: they meet the named Lua rule-fix criterion. |
| 10 | Confirm action-table subsampling/Aura comparison on Python's slots, with native table tests retained. Object to the out-of-round observation blanket class (objection 2). |
| 11 | Confirm completed repointing to the final converter. The pinned prototype remains only as an intentional negative/no-drift oracle. |
| 12 | Confirm deferred deletion of dead timing windows, with the real G182 case and replay counts preserved. |
| 13 | Confirm frozen-checkout byte comparison and fail-if-missing dependency. |
| 14 | Object: attribution is required now, but does not establish exact observation equality or constrain each excluded value. |
| 15 | Confirm tested extra-clone cases and debuffed-Bones control; object to deferring known full-result refusals. |
| 16 | Confirm measurement/reporting and separate optimisation amendment. Speed is not a parity gate. |
| 17 | Confirm disclosed C coverage limits; fixture supplementation is appropriate. |
| 18 | Confirm every-phase hidden fraction and `global[232]` reconstruction. This restores Python rather than retaining an encoder correction. |

**Rule-fix admission.**

I support the proposed admissions themselves; neither blocking objection disputes these rules. The full evidence rows are in `notes_9_10.md` and its follow-up 1. The corresponding tests exercise the difference and the switched-off behaviour:

| Candidate | Assessment |
|---|---|
| G26 | Admit: real consumable uses, edition values and repricing, with separate value/cost controls. |
| crimson_stencil | Admit the corrected scope: all sell values, but Stencil difference specifically when a Stencil is debuffed; real Crimson Heart and both switch controls. |
| dna_held_copy / G30 | Admit: 22 vs 33 Steel result, switched-off scoring, and separately recorded hand order. |
| red_seal_held and Mime / G20 | Admit: miss-then-hit reproducer, stream count and money evidence, deterministic/manual-repeat switch. |
| ox_matador / G09 | Admit: money timing, both joker orders, total/dollars and switched-off after-state residual constrained. |
| G12 rule part | Admit demonstrated Manacle/Luchador case; do not expand this fixture's coverage to all possible stale-blind effects. |
| G23 | Admit: Wheel probability with Oops, probability-one control. |
| G27 | Admit: second use demonstrates growing penalty and reset-to-one control restores Python. |
| Debuffed targets | Admit: engine-chosen Crimson Heart victim; editionless-pool refusal and live-debuff-cleared control. |
| G40 | Admit on the explicitly substituted native evidence: 13 matched pre-states, differing selected hands, exact old hand levels when Rust's choice is overwritten. Two previously diverged rows are excluded transparently. |

I directly read Lua `card.lua:1467-1497` (Wheel probability, set_edition and growing Ectoplasm penalty), `:4203-4247` (Stencil, eligible editionless pools and Swashbuckler), and `functions/UI_definitions.lua:1506-1516` (visible-hand Orbital pre-roll). These support the cited rules. I also checked upstream v0.2.3 `consumables/run.rs:150-188` against the Ectoplasm row, and Python `engine/scoring.py:1000-1020` against the save requirement. Other source paths and reproducer assertions were inspected through the evidence rows and tests; I did not independently rerun every Lua/Rust source citation.

**Soundness and harness refinements.**

Board routes correctly distinguish unchanged-phase replace_state from from_dict and use live clones for trials. Independent RNG sections are built from the named seed, and the real-caller NOPEEK tests include the discard arms, extra-consumption controls and reset bases. The low-plan stream search is bounded, checks stream advances, and fails closed; its chosen constant odds preserve certain effects while suppressing uncertain Lucky money. The deterministic-class and compatibility fixtures are present. These are substantial safeguards, but fail-closed exceptions remain failures to meet an exact supported-case contract, as in objection 1.

There is one active conversion implementation in `tests/parity/convert.py`; the prototype is intentionally loaded by `check_convert.py` as a historical oracle. There is one shared semantic state comparison in `test_rs_support.py`; `t11_rs.state_diff` is now only a wrapper delegating to it and the common classifier, not a competing definition. ID normalisation and owned coupon classification have controls. Conditional skips still exist throughout the data-backed suite, so the zero-skip gate run and manifests must remain required. The supplied zero-skip run closes the immediate availability issue; it does not strengthen the broad exclusions described in objection 2.

Nonblocking refinements: make `History.complete` meaningful before accepting arbitrary history-dependent transfers; keep the caller requirement for G40 explicit; replace the Crimson classifier's condition-only acceptance with a per-board switched-off equality when expanding beyond the pinned fixtures (`test_rs_score_support.py::classify`). None requires a new experiment or another C batch for this review.

**Speed.**

The interleaved three-repeat measurements compare identical trajectory hashes, step counts, seeds, slots/budget and machines. The report labels ranges and the Linux outlier, and correctly limits random-play figures to that workload. The 0.19–0.25x result is a real forecast miss, not an acceptance failure. The corrected call-site probe distinguishes views sharing the decoder from actual to_dict calls. Sharing unchanged reads is within the board design if exactness is rechecked. An upstream score-with-edits API changes the implementation route and requires the separately planned amendment and parity proofs. No speed fix must precede this gate; objections 1/2 must.

Validation performed in this review: **58 passed, zero skipped**, using `taskset -c 6 env OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 JRU_P1_STRICT=1 /home/lostcase/.cache/jdvenvs/py-rust023/bin/python -m pytest -q -p no:cacheprovider tests/test_rs_score_saved.py tests/test_rs_score_bounds.py tests/test_rs_rulefix_g40_native.py tests/test_rs_rulefix_g27.py tests/test_rs_rulefix_debuffed_targets.py`. This includes the passing test that expects the Acrobat refusal, so green does not refute objection 1. No full-suite rerun or new benchmark was attempted under the observed high load; another process was also using CPU 6, so these diagnostic runtimes are not benchmark evidence.
