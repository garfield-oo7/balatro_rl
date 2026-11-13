# shop09 pre-registration freeze review — Sol round 1

Fresh independent static freeze review by GPT-6.1-Sol of `notes/decisions/rust_port/shop09/preregistration.md` at HEAD `1af6aad54e37801bd2d9417c232a7148cc8083ca`, branch `jackdaw-rust-upgrade`. Read the approved plan at `fc65ff9`, owner round 10/6a/6b and plan approval, plan-review round 3, both code reviews, pins, panel/readout implementations, relevant tests, campaign protocol, shop09 campaign rows and build reports.

Only git inspection, text searches, file reads and SHA256 checks were performed. No Python, pytest, cargo, builds, games or remote commands were run. Mac results below are supplied evidence checked against the test/code paths, not independently executed measurements. This report is the only file written; nothing was committed or otherwise changed.

## Findings

1. **BLOCKING — the record command invalidates the results-file hash that the verdict requires.**

   **Location:** pre-registration C steps 3–5 (`:215–224`); `scripts/rust_shop_panel.py:206–238,463–478`; `scripts/shop09_check.py:436–442,690–691`.

   Step 3 hashes `$R/panel/results.json` into validity. Step 4 invokes the panel driver again with the same `--out`. Even when every game is cached, `run_job()` recomputes each job's `seconds` from cached per-game times plus a new elapsed time. `main()` unconditionally rewrites `results.json` before recording. Thus the second invocation does not preserve the validated file bytes. Step 5 refuses with `validity was computed on other results files than --results (sha256 differ)`, even though blinds, identities and recorded rows are correct. Recording has already happened by then.

   The six-cell non-panel smoke does not establish that this command chain succeeds on panel inputs: `load_validity()` rejects its non-panel range before verdict reaches the results-file hash comparison. Synthetic positive verdict tests do not execute this panel/validity/second-panel/record sequence.

   **Fix:** preserve one immutable results artifact and use it for both validity and verdict. Prefer an export-only invocation of the existing `record()` function on exactly the validated JSON, after PASS, rather than invoking `run_job()` again. Another command-only solution is to snapshot results before validity, use that snapshot for both checks, retain it unchanged, and keep the recorded-row/provenance cross-check. Do not remove the hash binding or record first and validate afterwards. Demonstrate that the revised sequence preserves the bound bytes and reaches both verdict outcomes with suitable synthetic inputs; production panel games are not needed for that check.

2. **BLOCKING — the required Stone preview sweep has no identified completion evidence.**

   **Location:** approved plan section 7 step 4 (`shop09_plan.md:213`), section 2 L5; pre-registration A L5 and D; `stone_audit.md:203–219`; campaign shop09 rows.

   The approved build step explicitly includes “the Stone preview sweep and its frozen set.” The static audit says it ran nothing and leaves the single-joker sweeps and H1/H2 fixtures as runtime evidence. The campaign and build reports identify the static audit, the targeted Vampire/Midas fixtures and route parity, but I found no sweep command, joker coverage, results artifact or completion row. D does not account for this required item. A finite static argument plus targeted fixtures is valuable, but is not evidence that the separately promised sweep was performed.

   **Fix:** identify and commit the existing sweep evidence if it exists, with command, source revision, coverage and results, then cite it in D. Otherwise complete the planned non-panel sweep on the Mac before freezing, or obtain a reviewed amendment explicitly removing that requirement. A sweep remains regression evidence rather than certification; it must not replace the static dependency argument. This is an evidence gap, not a claim that an additional leaking joker has been found.

3. **SHOULD-FIX — G omits a material gate change and incompletely describes retained public information and known limits.**

   **Location:** pre-registration B Stone-set row and G; `blast/README.md:27–40,47–51`; `scripts/public_view.py:156–176`; `build/native_report.md:196–201`; `tests/test_shop09_aura_boundary.py`; `stone_audit.md:203–217`.

   - Build decision 1 expands Stone suppression from the plan's hand/draw-pile predicate to **all owned playing cards: deck, hand, discard and play**. It also changes LH's step-aside predicate. G never states this override to the verbatim A contract or its cost: previews can remain off when the only Stone is discarded. The relevant H1 fixture is named in D, but its behavioral implication is not disclosed.
   - G3 says editions are public on a face-up card. The actual accepted Aura boundary also retains information about a **face-down** card's editionlessness through target availability, mask and sometimes the usable bit. The justification recorded in the blast report is that a player can select the card and inspect whether Use lights up without spending Aura. State that boundary and cite its tests rather than implying the retained information concerns only face-up cards.
   - The native report explicitly leaves cross-route `info["score/*"]` after a score-suppressed observation untested. Its v1 golden covers the shop03 flags; run07/500-action and shop-swaps coverage rests on existing suites. G7's parity statement should retain those limits. The Stone audit is a single-PlayHand argument, not an audit of arbitrary multi-step search. B's “no other joker reads a Stone's base” is broader than that argument; use “no additional suppression-set member required within the audited preview scope.”

   **Fix:** add these precise qualifications to G/B. They do not require changing the observation contract or rerunning the panel.

4. **SHOULD-FIX — the operational freeze/run gates are absent from the command handoff.**

   **Location:** pre-registration opening status and C/F; approved plan section 7 steps 7–8; campaign protocol sections 2–3 and 6.

   C gives foreground panel commands with redirected output. It does not specify a durable Mac launch, a completion wake, the run thread's heartbeat, or a reference to a concrete launcher that supplies them. A durable checkpoint alone does not keep a process alive or wake its owner. The protocol's systemd prescription needs an explicit Mac equivalent. The document also does not state the remaining ordered release gates: successful freeze review, clean-clone regression at the freeze candidate, then a SHA256-and-commit freeze row, then the separate run thread. D's earlier clean pass is evidence, but does not itself specify how plan step 7's post-review gate will be discharged. The post-evaluation Sol round is likewise only in the plan, not the run handoff.

   **Fix:** add a short mandatory handoff checklist or an exact referenced run brief covering these steps, including the durable launcher, completion wake and heartbeat. Replace the angle-bracket bundle placeholder with a documented handoff variable and require HEAD to equal the supplied frozen commit. Keep validity failure as a hard stop before export and handle verdict exit 2 as escalation, not an ordinary launch failure. No additional experiment decision or new owner approval is implied by this finding.

5. **SHOULD-FIX — complete the explicit freeze-artifact references.**

   **Location:** pre-registration A L5 (`:64–65`), B manifest row (`:186`), D frozen-Stone row (`:244`); approved plan section 2 and plan-review r3 finding 3.

   The required exact Stone outputs exist as hand-derived literals in `tests/test_shop09_stone_frozen.py` and are reproduced in `build/test_gaps_report.md`, but the pre-registration only says they passed. The plan says the build freezes the expected outputs in the pre-registration. Make their incorporation explicit, either by including the compact hands/plays/keep sets/discard cardinalities or by explicitly declaring those committed literals a frozen appendix with revision and hash. The manifest pin is also abbreviated to `b40e4fc6…` despite being a freeze input.

   **Fix:** explicitly incorporate the literal artifact at `718fa86` (current SHA256 `33e271714f428b61dc8bcbb242107326e8310d4df9b81da4f770304dc37e460f`) and give the full manifest SHA256 `b40e4fc65e129a5f4e057f998f00add2e88e231abc71c9751b0553315ad9289c`. The committed expected-identities pin already has a full, correct hash.

6. **SHOULD-FIX — narrow or correct several evidence descriptions in B/D.**

   **Location:** pre-registration B native-module row; D H2/H6 and smoke rows; `tests/test_shop09_native.py:36,111–121,483–534`; `tests/test_shop09_h6_chunking.py:47–103,171–179`; campaign final clean-pass row.

   - H2's “44 fixture members” is the earlier 18-pair count plus eight extras. The current shared H1 list has 19 pairs, so it is **38 shared members plus eight extras = 46**, with the two all-face-down observations additional. If retaining 44 as an earlier measured count, label its revision rather than presenting it as the final fixture count.
   - H6's “both routes, with the exposure wrapper” can imply the wrapper was tested on native. The code tests Python with and without ExposureWrapper, and native separately without it. State those scopes.
   - B attributes three clean-build module hashes to the same Rust sources. `git diff 7b5c60c 5fb1154 -- native` is empty, but `git diff 5fb1154 718fa86 -- native` changes `honest.rs` for the empty-candidate guard. The final clean build therefore also has a source change. Build-path dependence may explain the earlier same-source difference; do not attribute the final difference solely to path.
   - Keep the smoke result as a successful panel/validity/export smoke with an **expected early non-panel refusal**, not evidence of a successful full verdict chain. Finding 1 explains the untested part.

   **Fix:** make these documentary corrections. The final suite totals and the 2,036/2,036 H3 model-driven count match the supplied campaign/build evidence; I found no reason here to reject those reported results.

7. **SHOULD-FIX — G9's process count omits the test-gap worker's Linux invocation.**

   **Location:** pre-registration G9 (`:291–292`); campaign disclosure/build/test rows at lines 516, 523, 524 and 527; `blast/python_route.md`, `build/native_report.md`, `build/test_gaps_report.md`.

   The primary evidence identifies four invocations: the Python-route blast reader's `python3 -c 1`, the build thread's failed heredoc, the native worker's empty-input invocation, and the separate test-gap worker's empty-input invocation. G9 repeats the later aggregate of three, which missed one. None is reported to have executed project code or changed a project file.

   **Fix:** reconcile the aggregate to four and name the four sources, or supply evidence that two reports describe the same invocation. Prefer “no project code ran and no project result/file changed” to the literal “none ran code.”

8. **NOTE — section A and the core pins/rule check out, with one whitespace-only exception.**

   **Location:** pre-registration A/B/C; approved plan at `fc65ff9`; committed pin files.

   `git diff fc65ff9 HEAD -- notes/decisions/shop09_plan.md` is empty. A matches plan sections 2–6 after changing `##` to `###`; an exact extracted-text diff finds only one extra blank separator after section 6. Remove it if “verbatim” includes boundary whitespace.

   `git diff 718fa86 HEAD -- scripts native tests logs` is empty. The expected-identities SHA256 is exactly `aa597138825dd71a6955d978fa7795779ed6028a9063f4c97cf53b48203ad333`, and all six embedded v2 digests equal B's `7d6e289596972040c4f5ca082a0321488bdee785b700c3f759ca685051e50357`. The manifest file hash has the stated prefix; all six historical identity file hashes and runs.csv hashes match its entries. The pinned historical input paths are unchanged from baseline `44acc66`; all three model hashes agree between the start-model list, manifest and expected identities. This review did not execute `public_view.digest()` or `verify-manifest`; their recorded clean-clone evidence is consistent with these static checks.

   Agent names/model paths/flags, default 300 deals starting at 100000, greedy play, recorder, A/AO configurations, S9/LH constants and suppression sets match the code and pins. With the default `+ownshop`, record writes A rows `shop04c_sK+ov2` into folders `shop04c_sK+ov2+ownshop`, and AO rows/folders `shop04c_sK+ov2+shopAO`; verdict's defaults match. I found no independent naming/path conflict on a fresh run. `--fresh` is correct only for the first launch; removing it resumes cached games. Validity and escalation prose match plan 6 and the owner's strict unrounded lower-end `< -0.3` rule, including equality keeping the base and no measurement while escalation is open. Preserve these properties when repairing C.

   **Fix:** optional whitespace cleanup; retain the verified pins and decision semantics. Recheck the empty implementation diff and hashes at the actual freeze candidate.

DISAGREE — blocking findings 1 and 2: the prescribed command chain refuses a correct run after recording, and required Stone preview-sweep completion is not evidenced. Resolve them before freezing; address the listed documentary and handoff corrections in the next draft.
