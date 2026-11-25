# Round 32 Phase 2 stage 1 code review, Sol round 1

The gate should wait for fixes. At `efc5b695d`, a malformed control action can pass reconstruction, the scoring adapter exposes a private-history override, and the gate can return equality on a stale record. It can also select an unaccepted capture file and execute a substituted replay list. [Review brief](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32/p2_stage1_review_brief.md)

## Map and checker

**M1. Verify the entire required action at import.** A3 item 6 requires legality and preserved references. The map checks that all referenced IDs occur somewhere and that some action of the named class is legal. It imports a `SellCard` referencing a deck card, a `SellCard` with no entity, and a `SellCard` with a spurious target. Resolve the action by its rebound entity, area, and target tuple. Require its exact engine legality. For an action with multiple possible legal target tuples, use the engine's selection-specific legality. Keep The Fool refusal before a check that needs its private state. Treatment legality after its candidate changes the state remains the arm's responsibility. Probe `import_action`. [Map](/home/lostcase/.t3/worktrees/balatro_rl/round32/scripts/round32_p2_map.py:417)

**M2. Require complete and consistent RR78 visit facts.** A3 items 1 and 5 and plan 6.2 require the recorded facts where RR78 applies. `scorable` accepts a kind (b) descriptor with null `rr78`. It also accepts a reroll or stop with exactly one stray trade ID, and accepts `stop:swap` with no purchase. Require an integer reroll count in range and a valid decision where the plan calls for replay, including kind (b) and in-scope kind (a) exits. Require both correct-area IDs for a trade and neither for a reroll or stop. A swap is the trade branch. Bind the visit to its archive row in the dispatcher or replay checker. Give Check 2 a checker-only route for its validated visit and count, with the archived action reserved for comparison. Probe `descriptor_facts`. [Descriptor checks](/home/lostcase/.t3/worktrees/balatro_rl/round32/scripts/round32_p2_map.py:148)

## Adapter and AO

**R1. Surface the Fortune Teller refusal before scoring the forbidden trial.** The preflight hook records the private board, returns it to R, then lets R compute replacement scores and a choice before the adapter discards the result. A5 requires the scoring guard before the decision can depend on fabricated usage. After preflight identifies a forbidden trial, block that trial from the estimator and retain the refusal outside the callback's exception path. Keep Check 2 trials on merit and scoring's permitted Satellite trials. Probe `trial_guard_before_scoring`. [Adapter loop](/home/lostcase/.t3/worktrees/balatro_rl/round32/scripts/round32_rr_bare.py:194)

**R2. Keep the history exception at the replay boundary.** The documented `fire` rejects `exact_history=True` on a modeled game. The same module exposes `run(policy=None)`, which commits the private-history trade on that same state without importing the replay gate. The gate's seed test also accepts the scoring draw A:0 by construction. The scoring-facing API must run only scoring guards on a modeled game. Confine relaxed modes to replay entry points and keep that code out of the scoring worker's callable interface and file access at stage 2. Use trusted replay context for the exception. Probe `scoring_capability`. [Adapter entry points](/home/lostcase/.t3/worktrees/balatro_rl/round32/scripts/round32_rr_bare.py:63) [Check 2 entry point](/home/lostcase/.t3/worktrees/balatro_rl/round32/scripts/round32_replay_gate.py:72)

**R3. Fail closed on invalid replay decisions and counts.** `fire` accepts negative, boolean, and above-cap counts, plus invented stops and `stop:swap` without a trade. An understated count can bypass the reroll cap. Validate the recorded action and count before any step. Require the frozen decision variants, leg presence, and integer count in `0..5`. Keep the frozen refusal reasons for valid but inadmissible decisions. Probe `recorded_input`. [Recorded decision](/home/lostcase/.t3/worktrees/balatro_rl/round32/scripts/round32_rr_bare.py:114)

AO v1 uses the pinned classification, target permutation, and swap plan. Its order check passed on the focused development test. The saved fix C fixtures passed the Check 1 adapter mechanism.

## Replay gate

**G1. Validate archived comparisons before calling them equal.** Missing `pairs_legal` becomes zero. A dictionary over the helper types hides a duplicate sell and loses action order. The comparator can also ignore a missing reroll helper, a wrong `rerolls_before`, or an extra evaluation. Validate the archived firing as one consistent record. Require the complete evaluation domain and counts, unique identities in the full eligible set, and the ordered legal helper sequence with one reroll per reroll decision and one sell followed by one buy for a trade. Join choices and helpers through the explicit canonical identity map. Treat missing or ambiguous evidence as incomplete. Probe `archive_completeness`. [Comparator](/home/lostcase/.t3/worktrees/balatro_rl/round32/scripts/round32_replay_gate.py:83)

**G2. Bind Check 2 to its own decision row.** The evaluation supplies a numeric row ID and that row supplies an index. The loader compares the artifact keys to one another only. Changing the selected row's kind, step, visit, or firing link can still give equality. Changing both artifact keys to the wrong step can also give equality. Validate the firing identity, visit and count, the kind (a) exit or kind (b) post-reroll point, and both artifact keys against the full decision-row key. Verify the row's public digest and the acceptance-bound part hashes. Apply the join checks to fresh members too. Keep the original deal in the replay checker and estimator path. Probe `decision_row_binding`. [Check 2 join](/home/lostcase/.t3/worktrees/balatro_rl/round32/scripts/round32_replay_gate.py:252) [Artifact expansion](/home/lostcase/.t3/worktrees/balatro_rl/round32/scripts/round32_capture.py:988)

**G3. Source the fresh population from verified acceptance records.** The dispatcher moves capture parts before it appends acceptance to the ledger. A crash can leave a records file for an unaccepted game. The gate currently selects it. A5 defines the population by accepted games outside both exclusion sets. Use the production OUT and the accepted-game reader, or an equivalently verified acceptance receipt. Use its bound paths and bytes for both replay and fresh inputs. An operator's confirmation of folder contents cannot establish acceptance or freshness. Probe `unaccepted_fresh_file`. [Publish](/home/lostcase/.t3/worktrees/balatro_rl/round32/scripts/round32_dispatch.py:283) [Ledger append](/home/lostcase/.t3/worktrees/balatro_rl/round32/scripts/round32_dispatch.py:882) [Accepted games](/home/lostcase/.t3/worktrees/balatro_rl/round32/scripts/round32_check.py:1029)

**G4. Account for the full fresh population and every selected member.** A missing row is skipped and a duplicate row silently replaces the original before selection. Both can shrink the population and hide an evaluation. Validate the eligible population joins before ranking. Where the required selection facts are missing or ambiguous, record the population as incomplete. Bind the unique member list to the derived population and verify its size is `min(population_size, 20)` and nonzero. Today the verdict accepts one matching result with a population of twenty. Record a non-pass verdict for incomplete inputs and keep the other comparisons. Probes `unknown_fresh_population` and `fresh_verdict_membership`. [Fresh selection and verdict](/home/lostcase/.t3/worktrees/balatro_rl/round32/scripts/round32_replay_gate.py:144)

**G5. Pin execution to the frozen inputs and implementation.** `--replay-list` accepts a different list with the same firing and evaluation counts. A tracked script with a local edit also passes the SHA check, which checks the Git reference and map file only. Verify the exact list bytes against the plan's pinned digest before starting. Verify that the code the production entry point loads is the frozen implementation with its dependencies. A clean checkout of the identified commit, checked by the launcher, is one route. Probes `wrong_replay_list` and `dirty_gate_checkout`. [Freeze and run](/home/lostcase/.t3/worktrees/balatro_rl/round32/scripts/round32_replay_gate.py:201) [Pinned Round 32 lists](/home/lostcase/.t3/worktrees/balatro_rl/round32/scripts/rust_scripted_shop.py:632)

**G6. Enforce one binding execution per freeze.** The start marker belongs to the caller's verdict filename. Two output paths can launch the same frozen gate. Even for one path, the existence check and marker creation are separate operations, and the final rename can overwrite. Claim a single run identity scoped to the freeze and its bound inputs using an exclusive operation. Publish the first complete or incomplete verdict once. Preserve the pre-declared one retry at the same head and inputs only after a logged attempt with no verdict. Probe `run_once`. [Marker and publication](/home/lostcase/.t3/worktrees/balatro_rl/round32/scripts/round32_replay_gate.py:211)

## Rulings on the 25 build calls

| Call | Ruling |
|---|---|
| 1 | ACCEPT. The exact list matches the map and covers A3 item 1's named fields and private `round_resets` paths. The four added fixed parameters are supported on the voucher-free domain. `sets/used_jokers` follows the plan's public reconstruction. `sim/last_blind_was_boss` defaults at a shop. |
| 2 | ACCEPT. Fail closed on an anchor with an owned voucher. The current map models a voucher-free anchor. |
| 3 | ACCEPT. Guard both first and candidate actions for the three Fool use types. Stage 2 still owns later live legality and uses. |
| 4 | ACCEPT. The derived value outside post-Boss shops is an approximation. Require the active Ox refusal in stage 2 until a simulated Boss end provides an exact value. |
| 5 | CHANGE. Check the full action and references at import. M1. |
| 6 | ACCEPT. The map pins the stream, permutation, deck base order, and matching fresh run and RNG seed. |
| 7 | ACCEPT. The preview deck order and preview seed are specified. Per-decision preview construction and invariance belong to stage 2. |
| 8 | ACCEPT. The target source, order, independent selection with replacement, and Ancient Joker approximation follow A3. An empty pool reaches the fixed fallbacks and only Ancient Joker consumes randomness there. State the last detail in the map, which currently says each absent target advances the stream. The fallback targets have no possible choice. |
| 9 | ACCEPT. The ID origin and tie order match the map. Refusing a duplicated identity everywhere is consistent with engine import and the one-to-one rebinding. |
| 10 | CHANGE. Require the visit facts and exclude malformed decision payloads. M2. |
| 11 | ACCEPT. Map malformed input and engine refusal to reconstruction gap. Keep unsupported shape and private history distinct. |
| 12 | CHANGE. Guard the forbidden trial before the estimator scores it and close the scoring bypass. R1 and R2. |
| 13 | CHANGE. Keep the named guard reasons for valid decisions and validate the decision before returning or stepping. R3. |
| 14 | ACCEPT. Keep the diagnostics and live debit assertion. A refused scoring trial must not supply a fabricated statistic to a scoring decision. |
| 15 | ACCEPT. The caller owns scope. A face-down board refuses AO and requires the existing downstream unsupported handling. |
| 16 | CHANGE. Keep the first-evaluation limit and allowed Check 2 trial and trade behavior. Restrict invocation to the gate. R2. |
| 17 | CHANGE. Keep archived next and trade data out of R's decision inputs. Validate the row, artifact keys, visit, and count before creating a Check 2 request. M2 and G2. |
| 18 | ACCEPT. The checker runs first and supplies only admissibility and its reason. |
| 19 | CHANGE. Derive the expected evaluations from the digest-pinned list and reconcile the archive to the full domain. G1 and G5. |
| 20 | ACCEPT. The statuses distinguish exceptions, missing or duplicate fixtures, ambiguous firings, and unexpected results. Apply them to the complete validation in G1 through G4. |
| 21 | CHANGE. A records-folder entry is not proof of acceptance. Use acceptance-bound bytes and the verified production membership. G3. |
| 22 | ACCEPT. Flag both private jokers for Check 2 diagnostics. Preserve the A5 trigger disclosure and report the fresh population and results separately. |
| 23 | ACCEPT. Stop and refusal comparisons complement the required Check 1 initial hash, helper sequence and post-step hashes. |
| 24 | CHANGE. Keep selection before any comparison. Produce an incomplete binding verdict for known input gaps and selection ambiguity, and account for both checks. G3, G4 and G6. |
| 25 | ACCEPT. Engine import refusal is a reconstruction gap. The checker gives a structured refusal for reconstruction failures. |

## Map completeness and open interpretation

The document accounts for the top-level snapshot groups in the pinned engine export. The exact-fields block is faithful to A3 items 1, 5 and 6. The target and preview sections cover A3 item 4 and A4 item 6. The required map changes are the identity and legality guarantees in M1 and M2. Clarify that empty-pool fixed targets consume no draws and that `round_bonus` stays at its fixed default on this domain. The engine reads those bonus fields at the start of the next blind before clearing them. The document's description of these defaults as inert should make the domain assumption explicit. [Map document](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32/phase2_map.md)

**AMENDMENT NEEDED if a coverage exception is proposed.** Phase 1 can accept a game whose receipt binds a capture part as absent. If that leaves the A5 population unknowable, the conservative gate result is incomplete. The frozen text defines no alternate fresh frame that drops those games. Any proposal to treat accepted games with unknown qualification as outside the frame goes to council. The code can close G3 and G4 under the frozen definition.

## Verification and limits

I compared the four modules and their acceptance tests against the pinned commit. No tracked changes to the reviewed modules or tests were present. Eleven focused acceptance tests passed. All thirteen review probes reproduced their named failures. The probes use synthetic inputs and a Round 24 development offer. The existing adapter acceptance test used only the permitted saved full snapshots. No Phase 1 production data was opened, and no Phase 1 snapshot, smoke state, or fixture ran through reconstruction or Check 2. No score or rule effect was computed.

I applied Build the Lever and Prove It Works by saving executable red cases and running each against the reviewed code. I applied Test Behavior, Not Implementation by checking reconstruction acceptance, engine steps, comparison status, and verdict publication. The worktree and data firewall stayed in scope. [Rerunnable probe](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32/facts/p2s1_cr_sol1/probe.py)

Map and checker — FIX  
Adapter and AO — FIX  
Gate script — FIX
