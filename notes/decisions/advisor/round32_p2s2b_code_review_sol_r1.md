# Round 32 Phase 2 stage 2b code review

GPT-6.2-Sol reviewed the estimator, table, and loader for freeze at `6bba67463`. The shared checkout was at `156acf688`. The reviewed code, dispatcher, and both test files matched the requested commit. All 136 focused tests passed, including the frozen Phase 1 digest and real conversion check. Every named probe below failed on the review code. The probes use synthetic evidence. I opened neither Phase 1 nor Phase 2 run output and computed no production Phase 2 score.

A rule can pass when its tenth pooled loss has no eligible clear opponent. A separate synthetic rule moves from unresolved to passing when a refused clear drops a harmful cell from validated reach. The first case has a code fix. The second needs a frozen decision. The loader also accepts several incomplete artifacts and can use Phase 1 sample rows whose provenance it never checks. [Named probes](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32/facts/p2s2b_cr_sol1/probes.py) · [A7](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32/amendment_A7.md) · [Plan](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32_plan.md)

Run a named probe from the worktree with the command below. Each probe asserts the required behavior. The loader probes use unique synthetic directories beneath `jobs/p2s2b_cr_sol1/`.

```bash
env PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  taskset -c 0,1 ~/.cache/jdvenvs/py-rust023/bin/python \
  notes/decisions/rust_port/round32/facts/p2s2b_cr_sol1/probes.py unpaired_support
```

## Estimator and statuses

| Finding | Failing probe and required behavior |
|---|---|
| E1. Pooled support counts units that cannot enter any comparison. Plan 6.4 requires support from contributing frames. | `unpaired_support` gives K1 ten clears and nine losses at the Ante 8 Boss. K2 has a loss and no eligible clear at all. K2 contributes zero pairs, but the code counts its loss and K1 passes. Exclude frames that cannot contribute a clear-loss comparison from pooled support and the pooled bootstrap union. Keep the frozen membership divisor and the positive-weight comparisons supplied by zero-allocation frames. |
| E2. The coverage reason loses the contributing rule's unknown evidence. It can claim an open check with both masses zero. Fixed validation checks lose their masses too. A7 items 1 and 2. | `pooled_reason` gives K1 nine observed clears and K2 one refused clear. K1 reports incomplete coverage and zero mass instead of one unit of reconstruction-gap mass. `pooled_e_floor` carries the same error into the joint E-floor explanation. `fixed_auc_mass` checks that the missing mass is still visible when K1 has enough support to validate. Include the unknown evidence from the pooled check as well as the own-rule check. Deduplicate draw entries shared with the loss check or the own-rule check. Identify the cell and whether pooled support, own-label support, pooled AUC, or own AUC leaves it open. |
| E3. The pure estimator reads the worker descriptor's token. A7 item 5 and S1 say the descriptor is ignored. | `ignores_descriptor` changes the descriptor token while holding the unit identity, paired evidence, and checked inputs fixed. The estimate raises. Verify the stored token against the bound descriptor in the loader. The pure estimator can check a supplied pair token against its unit document or a separate checked identity without reading the descriptor. |
| E4. The net readout lacks its scored-only point. A4 item 10 calls for the harm subtraction from E minus W. A7 item 18 and the council preserve the frozen W charge for the point and bounds. | `net_point` has a scored net of 0.415. The result carries two bounds and omits the point. Report E's scored-only point minus frozen W minus scored-only harm when those points are available. Keep the current opposite-endpoint bounds. |
| E5. K11 drops the explicit unknown voucher row and attaches the cash caveat to unrelated reasons. A7 item 5. | `voucher_unknown` supplies only identified vouchers and gets no unknown row. Emit the unknown key with zero allocated and scored counts and masses when appropriate. Keep zero-allocation mass in the unknown population share. `cash_caveat_scope` gets a cash caveat on a fixed direction mismatch. Attach it to K11's below-floor effect reason when that reason applies. Keep the voucher readout available regardless of status. |
| E6. The pilot timing subtotal can quote the launch host while using another host's measurements. A7 item 11 needs a usable timing source. | `wrong_worker_host` supplies successful worker rows marked with a different host. The estimate prices them and reports the launch host. Use successful run-mode timings from the bound host for completed work units. With no usable timings, report the subtotal unavailable. |

The stratum mean keeps the original allocated denominator for both banks and both bounds. E uses the fixed cell masses and all three conversions. The signed bounds, partly scored AUC endpoints, and full-census W charge for unusable winners follow A7. With the validated cell set and eligible comparison weights fixed, removing a draw widens its bounds and cannot improve their decisive endpoints. Observed support can only fall. Own-AUC activation uses allocated support and stays fixed. The allowed sign sets include zero. A missing draw cannot make an open sign fixed in that same set. Changing the validated cell set can improve the status, as the probe below shows. The bootstrap uses sorted numeric deal unions, fresh seeded draws, shared multiplicities, and fixed E denominators. The focused determinism and file-access tests passed.

## Rule table

**T1. The Markdown omits required evidence and labels.** `markdown_data` verifies that the test world has distinct conversion sensitivities and shows the omissions in the owner-facing rendering. Markdown publishes the main E but drops undiscounted and heavier E with their intervals and bounds. It drops the scored-only label. Its AUC rows show the points and undefined counts but omit support and the bounds behind validation. It drops the clear and winner unknown mass the estimator already returns. Render the Section 8 values in the Markdown table or its per-rule sections. Include the Phase 1 exposure and ceiling fields, all three E readouts, and the A7 item 9 evidence beside the loss unknown weight. Label the continuation subtotal in worker-seconds. Distinguish counted refusal flags from weighted unknown evidence. Make unavailable values read as unavailable. The TSV already has the Section 8 field set and the Phase 1 status and reason carryover. [Markdown renderer](/home/lostcase/.t3/worktrees/balatro_rl/round32/scripts/round32_p2_table.py:124)

## Loader

| Finding | Failing probe and required behavior |
|---|---|
| L1. The exit check substitutes empty lists for missing or false-valued fields. A7 item 14 requires actual lists. | `missing_exit_list` and `wrong_exit_list_type` both load. Require present, duplicate-free string lists before checking the set partition. Preserve the exact refused map, the complete-status missing check, and the finished-file match. |
| L2. The shortfall path trusts a truthiness-like test before checking any scoring or timing evidence. | `bogus_shortfall` changes the flag to the string "false". `inconsistent_shortfall` flips the flag to true on a D = 32 scoring log. Both return a shortfall verdict. Require a genuine boolean and the corresponding documented no-scoring log form. Validate the standalone shortfall evidence that remains available, including its frozen allocation and the applicable no-prepared-unit or no-fitting-allocation disposition. A genuine shortfall needs no scored OUT. |
| L3. Internal agreement accepts an absent source identity and a bad receipt digest. A7 item 14 and A6 items 18 and 20. | `absent_implementation` sets every implementation field to null. `wrong_receipt_digest` changes the receipt wall time after hashing it and carries the changed receipt in both copies of the D log. Both load. Require a real launch identity and check the receipt digest and recorded launch settings. Use the accepted launch identity when supplied. Reuse portable validation from stage 2a for the receipt and D log. Avoid current-tree, current-host, and live-ledger comparisons during offline scoring. |
| L4. The loader accepts malformed finished documents or pairs. A7 item 14 requires the loader to reject discrepancies before handing the data to the estimator. | `foreign_pair_token`, `incomplete_cell_records`, `incomplete_arm_flags`, and `wrong_document_cells` load a foreign explicit pair token, empty cell maps, missing treatment flags, and a wrong document cell list respectively. Require the bound unit and document token, exact scheduled bank and draw positions, and complete requested cell records and flags. If a pair carries a token, check it. Apply the stage 2a D6 validator once corrected. Check the document's cell identity too. An explicitly unsupported pair with all required missing records remains missing at full weight. |
| L5. The loader treats optional selected keys as mandatory in the bound units file. A7 item 19. | `optional_keys` supplies a manifest without redundantly stored keys, plus a binding to that manifest. The loader rejects it. Verify the original prepared-row hash. Compare any supplied keys to the reproduced keys. After validation, attach the reproduced keys to the estimator's input. Apply the storage contract if a finished document independently supplies selected keys. |
| L6. The sample supplying labels and weights is independent of the pinned Phase 1 result. A7 item 14 requires the frozen frames and weights. | `sample_unbound` changes a possible winner's census weight from 1 to 20 while leaving every reproduced allocation field and launch binding unchanged. Both weights load from the same pinned result. Bind the sample bytes to `inputs.lists.sample` before parsing in production. Ensure the production loader consumes that verified parse for frames, winner weights, and qualifying weights. Preserve an explicit synthetic input path for tests without a production sample pin. |

The recomputed Phase 1 result digest matches the roster. The real conversion table matches `inputs.conversion_sha256`. The loader uses the frozen allocator and compares its log, probabilities, selected keys and weights, zero strata, and work-unit count. The full-cap roster check remains active for a shrunk run. I verified the allocation path with synthetic files. The production sample and OUT were outside this review's runtime inputs. The voucher join uses the bound public voucher center and candidate sort ID and falls back to unknown for an absent or ambiguous join. It reads no capture.

The loader depends on stage 2a's ordered prepared manifest, exact binding format, receipt and D-log fields, and gzip unit schema. Stage 2a D4 can change the receipt provenance and the validation that establishes accepted launch identity. Stage 2a D6 can change the unit validator and publication requirements. Keep a shared portable validator for the accepted artifacts and retest the integration after those changes. Check that the loader can validate artifacts produced by the accepted launch revision on a different machine. Keep the actual launch's frozen Phase 1 first-key join at the dispatcher boundary. [Stage 2a D4 and D6](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/advisor/round32_p2s2a_code_review_sol_r2.md:33)

## Judgment calls

| Call | Ruling |
|---|---|
| 1 | ACCEPT. Represent a straddling usable E with null plausibility, false eligibility, and the coverage note. |
| 2 | ACCEPT. With no validated cell, the within-reach ceiling is zero. Use the positive outside ceiling for plausibility and publish W and the uncleared risk check. |
| 3 | ACCEPT the rule-wide union and per-pooled-cell scope. Apply E1 to the definition of a contributing pooled frame. Keep refused and unfinished allocated deals in contributing frames. |
| 4 | ACCEPT. Report unknown loss mass within validated reach, unvalidated mass separately, and clear and winner unknown mass by bank and target. Publish the available values in T1. |
| 5 | ACCEPT. Use normalized fixed-stratum draw mass for voucher coverage. |
| 6 | ACCEPT. E and E_B are unavailable with no validated cell. Keep computed bank readouts when direction blocks their use. |
| 7 | ACCEPT. Item 1 controls the failed reason, as confirmed in the Sol r3 council record. Recurrence is last for an unresolved row when applicable. |
| 8 | CHANGE. Keep one parentheses pair, the literal separator, and the check order. Add the affected support or AUC clause and pooled evidence under E2. |
| 9 | ACCEPT as the literal A7 reading. The joint E-floor explanation adds neither credit nor a veto. This decision leaves the harmful-cell counterexample below. A remedy requires an amendment. |
| 10 | ACCEPT the conservative adequate-coverage reading for genuine open checks. The E3 six-refusal fixture requires it with a ceiling below the floor. See the amendment question below for coverage possible only under a different allocation. |
| 11 | CHANGE. Attach the K11 cash caveat to the below-floor effect reason. Keep the voucher readout for all statuses. E5. |
| 12 | ACCEPT. Item 1 describes the E minus W crossing test and includes W = 0. |
| 13 | ACCEPT. Equal fixed zero signs match. With no validated cell, direction is unavailable for the gate and supplies no separate direction reason. |
| 14 | ACCEPT. Zero-allocation units can enter the coverage-case counterfactual. Actual own-AUC activation uses allocated units only. Apply E1's contributing-frame rule to pooled support. |
| 15 | ACCEPT the joint sum and per-draw deduplication. Include unknown evidence from every contributing frame under E2. |
| 16 | ACCEPT the normalized masses for census-weight diagnostics. Preserve design weight divided by inclusion probability and D for the distinct item 9 refusal-flag mass. |
| 17 | ACCEPT. A partly scored unit contributes its missing draws to unknown mass. |
| 18 | ACCEPT. Count an overlapping winner once, charged at the possible winner's full census weight. |
| 19 | ACCEPT. For the frozen roster, the ledger and winner frame identify the archived winners to exclude from non-winner harm. |
| 20 | ACCEPT. Keep the unvalidated Boss note and name horizon winner charges when present. |
| 21 | ACCEPT. An unsupported target result is missing for the two-arm comparison. An unsupported pair keeps every requested target missing. |
| 22 | ACCEPT the format with no redundant pair token. CHANGE the loader check when a token is present. Keep the document token bound in all cases. E3 and L4. |
| 23 | ACCEPT. Count treatment refusal flags once per unit, bank, and draw, including a flagged pair that later stops unsupported. |
| 24 | CHANGE the timing source check under E6. Accept the continuation-only formula, distinct completed units, and unavailable full cost. |
| 25 | ACCEPT. Use scored bank A draws for the face-down share. Retain actual save flags by target, bank, and arm. |
| 26 | ACCEPT. Use usable scored cash differences with target-unit weights and report the loss-frame headline and its count. |
| 27 | ACCEPT. E and E_B intervals resample scored-only contributions using the original denominators. |
| 28 | ACCEPT the public center string as the join result and the engine IDs for the cash key test. Publish the explicit unknown key under E5. |
| 29 | CHANGE the identity validation under L3. Accept the portable approach. The current source tree and current host are not the accepted launch identity. |

**AMENDMENT NEEDED. Missing coverage can manufacture a pass by removing a harmful cell.** In `validation_drop_pass`, both cells validate with full coverage. The Ante 8 Boss contributes 0.400. Ante 8 Small contributes -0.075. E is 0.325, so K1 is unresolved. Refusing a single Small clear drops pooled clear support from ten to nine. The Small cell becomes unvalidated and its negative contribution vanishes. Both banks now give 0.400 and K1 passes. The refusal adds no favorable outcome. This is compatible with the literal fixed validated set in A7 item 18 and call 9's reason-only counterfactual. It conflicts with the brief's no-favorable-flip property and the plan's direction to stay unresolved when coverage can change a gate. Freeze a pass rule that accounts for coverage cases that can restore a harmful contribution. The probe sets the required outcome for the example. The council needs to decide the general counterfactual before any code change.

**AMENDMENT NEEDED. Failure veto from zero allocation.** The frozen tests cover a genuine open validation check caused by refused allocated units. They do not settle whether a coverage case that needs units from a zero-allocation stratum can itself veto a below-ceiling failure when the joint E-floor explanation is closed. Item 2 includes those units in its counterfactual and says to leave status unchanged. Opus r3 reads that counterfactual as an explanation only. The build uses the same flag for the failure veto. Confirm this distinction before editing the failure condition. Keep the accepted case for refused allocated units. [Opus r3 on zero allocation](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/advisor/round32_A7_opus_r3.md:145)

Build the Lever, Prove It Works, and Test Behavior, Not Implementation led to named probes against the estimator, table, and loader entry points. The assertions cover visible values and rejected artifacts.

Estimator and statuses: FIX  
Table: FIX  
Loader: FIX
