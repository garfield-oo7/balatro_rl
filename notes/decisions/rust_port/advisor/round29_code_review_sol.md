VERDICT: FIX REQUIRED

Independent GPT-6.2-Sol review of build 487a87596 against freeze 13d428923. Checkout 51096b9b1 changes only the build report after the build head. The frozen plan's SHA-256 is e7e6a8366a5eb80230fd1530f5975476ce3a8a6c6b6081dea9fbca8ff115d82a.

## Must fix

### 1. Remove private round targets from the scoring snapshot

**Defect and failure.** scripts/lhf_rule.py:279–284,456,646 copies the non-playing snapshot into both paths. The engine always exports current_round.idol_card, mail_card and castle_card, even when the corresponding joker is absent. The engine picks those values from actual playing cards in sort-ID order. A hidden sort ID can select a different face-down card without changing the Remaining multiset or visible slots. The unexposed target then survives into the boards. In an in-memory probe with no Idol, changing only the private Idol target left the pool and slots equal and changed the projected public JSON. The Idol scorer reads the target directly if the joker is present. Existing H1 cases keep the private fields fixed. This violates the public-input restriction in sections 3.2, 3.3 and 3.6.

**Fix and regression.** Define the non-playing fields permitted by the scoring model and canonicalize private and unused values to schema-valid constants. At minimum scrub unheld jokers' targets. If a held joker's visible tooltip target is needed, explicitly define and test the permitted public source and distinguish it from prohibited side channels. Audit the other copied state. Add H1 pairs with identical permitted inputs and different private targets. Compare public JSON and the real dict scorer's boards, choices and seed counts on both paths.

Engine evidence is in crates/jackdaw-core/src/round.rs:226–272,281–319, snapshot.rs:919–934 and joker/batch_c.rs:206–213.

### 2. Require live H2 evidence on both smoke machines

**Defect and failure.** scripts/rust_shop_panel.py:1317,1415–1427 permits smoke with H2 disabled and does not bind the mode in the manifest. scripts/lhf_rule.py:742–749,797–810 increments a debug counter that never reaches the checker. The plain hook at :654–656 checks the canonical root before the scorer's swap and never checks a plain descendant. scripts/round29_check.py:937–996 can issue a smoke receipt when both machines run with default H2 off. The lhf_live_checks counter only covers facing and M. I reproduced that the default is off and that the coverage function reports covered with no live-H2 evidence.

**Fix and regression.** Require and pin the smoke H2 mode, carry successful check counts through checkpoint and merge, and reconcile them for each machine. Check provenance before board copies and verify the final scorer areas, IDs and counter, including the plain swap descendants. Keep the check off in production. Test that otherwise matching covered outs with no live H2 cannot issue a receipt. Inject a bad descendant while leaving the root valid.

### 3. Reject missing hand-event steps before comparing a prefix

**Defect and failure.** scripts/round29_check.py:293–303 substitutes S* for missing event steps and silently drops the affected rows. scripts/rust_shop_panel.py:350–360,398–405 can reuse cached hand events without checking the new schema. In the fresh path both sides' missing-step events can disappear. In the archival path the treatment's divergence Boss prefix becomes shorter and the reference is shortened to match. I changed a Boss consumable record before the cut, removed step evidence and got no error on either comparison path.

**Fix and regression.** Validate integer pre-action steps on every new hand event, in order and within the recorded game and blind, including on resume. Permit the absent field on archived rows only. Test a pre-cut mismatch with missing or malformed steps on either fresh side and on the archival comparison's treatment side. Keep the existing valid post-cut mismatch test.

### 4. Bind the divergence and exposure rows to executed actions

**Defect and failure.** scripts/round29_check.py:239–271,378–408 identifies the divergence blind by claimed key and ante without checking its step interval. The row check accepts impossible targets, accepts a scored and an aside row at one step, and supplies defaults for some omitted fields. The live mask assertion at scripts/rust_scripted_shop.py:1654–1667 is correct. The persisted evidence has weaker guarantees. Moving an F change beyond the recorded game's end returned an exposed pair with no prefix or honesty errors. Replacing its target with slot 99 passed the row check too. These errors can set S*, change exposure and bypass a prefix mismatch.

**Fix and regression.** Validate the complete F and aside schemas, slot ranges, action type, step/k order and membership in exactly one actual F Boss step interval. Preserve the live exact-mask assertion and carry public evidence that binds it to the logged action entry. Reconcile the F rows with an independent routed-F count so a dropped row cannot reconcile by construction. Test an impossible slot, a step at or after blind end, scored/aside collisions and a missing routed row.

### 5. Bind smoke and Stage A admission to the frozen lists

**Defect and failure.** scripts/rust_shop_panel.py:1327–1347 checks a file against a SHA supplied with it, then checks range and arm. It has no independent binding to the committed expected smoke list, Stage A treatment list or rerun list. An operator can launch the wrong in-range list by giving its correct SHA. scripts/round29_check.py:955–971 accepts an arbitrary proper subset of the ranked extension alongside the initial set, even if the initial set already covered the gate. The union also hides duplicate pairs across files. scripts/finalize_panel.py:56–71 leaves the raw list-file hash unverified unless the optional list is supplied.

**Fix and regression.** Bind the checked list artifacts and expected hashes to the logged commit and route, and verify the exact parsed pairs before worker admission. Require either the initial list alone or, after the valid initial run lacks coverage, the entire ranked extension with no repeated pairs. Require raw-list evidence and verified finalization and compressed read-back for the smoke outputs. Test a same-range wrong file with a correct self-hash, an unsolicited or partial extension, a duplicate across smoke list files, and missing or changed raw-list evidence during finalization. Keep the existing parsed-list/checkpoint multiplicity checks and the contiguous-range path.

### 6. Verify Stage B receipt provenance against the actual artifacts

**Defect and failure.** scripts/rust_shop_panel.py:1368–1371 only checks that the control receipt has a nonempty control_results_sha256. scripts/round29_check.py:1064–1067,1100–1122,1159–1204 never matches that receipt against the control used by the checker. It checks the manifest's treatment pair set and a TSV hash string without reading the committed list bytes. It checks scheduled machine labels without validating the jobs' schedule/approval hashes. An empty chunk returns without verifying its committed empty list or receipt. The final HELPS readout omits the actual chunk artifact hashes, and the receipt receives an empty outs list. At :453 even an arbitrary nonempty admission SHA satisfies that field.

**Failure scenario.** Controls A and B can produce the same list for a chunk. Treatment admitted against A can be counted against B. A job run under an earlier differently hashed schedule with the same machine assignment for that chunk can also count. The final receipt cannot establish the evidence chain.

**Fix and regression.** Verify the committed list bytes and control receipt against the exact control results, scope, build, wheel, sizing and applicable schedule/approval inputs. Check both arms' manifest bindings and recompute the list and admission digests. Verify the independently derived empty list and its receipt with no treatment job. Bind the checked chunk and input hashes in the final readout and its HELPS receipt. Test a substituted control yielding the same list, stale schedule/approval or receipt hashes, an incorrect admission digest and an unbound empty list.

### 7. Price S5 from complete Mac checkpoint evidence

**Defect and failure.** scripts/round29_check.py:559–573,1021–1024,1038–1046 uses the frozen formula but does not require the Stage A outputs to be on the Mac. The checkpoint reader takes the first timing per pair, turns missing seconds into zero and does not validate identities or exact coverage and multiplicity. A complete Linux Stage A can pass its platform checks and price Linux seconds as Mac seconds. Stale, duplicate or zero times can admit or stop Stage B incorrectly.

**Fix and regression.** Gate Stage A on the scheduled Mac platform unless it is formally amended with an explicit pricing rule. Require one positive finite checkpoint timing per expected game with the matching identity, tied to the checked merged outputs. Seal the timing input hashes and carry the measured c/t/u and all formula inputs into sizing. Test an otherwise valid Linux Stage A, a duplicate checkpoint pair, and missing, zero and non-finite seconds.

## Should fix

- Smoke timing and decision measures currently cover the first machine only, and decision timings cover hidden rows only. Report both machines, both paths, and checkpoint-based per-game cost, builds and candidates. Stage A also omits plain timing from lhf_measures. Stage B omits the declared seconds, boss-list agreement and Obelisk measures. The no-play list stays diagnostic. See scripts/round29_check.py:750–773,983–990,1183–1196,1232–1236.
- Apply the cross-round flag check to panel export as well as launch. The record branch returns before the check in scripts/rust_shop_panel.py:1291–1305. Require PASS on the HELPS readout at launch and export, matching the panel validity command. Verify the export receipt against the authorized artifact representation. Compression changes the current physical-file hash, so seal the version you will export. See :1373–1376,1392–1405.
- Check model, thresholds and exact platform wheel before workers start, in addition to the readout pins, to avoid spending fresh deals with inadmissible inputs. Record the authorized notes/list commit separately from the gameplay head if necessary.
- Round 29 control preflight imports lhf_rule at scripts/rust_shop_panel.py:1288. The gameplay path remains inert. The build report's claim that the module is never imported for controls overstates the tested contract.
- Improve accounting diagnostics for inconsistent loss rows, blind end steps and blind indices. When an expected archived treatment row is missing, scripts/round29_check.py:622–624 records the error and then indexes that key before it can print the gate result.
- Reject an existing output folder with checkpoints but no matching manifest. Currently the manifest can be newly written at scripts/rust_shop_panel.py:1001–1009 while legacy checkpoint reuse at :342–360 trusts gameplay identity alone. Preserve logged sizing/readout artifacts after they authorize a launch.

## Build report choices

| # | Review | Reason |
|---|---|---|
| 1 | ACCEPT | Engine templates and overrides reconstruct cards from the public key. The stand-in test exercises real dict scoring. |
| 2 | ACCEPT | Section 3.7 calls for one top-level lhf block and an unchanged lh block. |
| 3 | ACCEPT | Root scorer counters follow the inherited scoring approximation. Simulated counters and need are passed to search, and hidden-path descendant areas are reconstructed from the node. |
| 4 | REJECT | Bulk non-playing snapshot copying admits nonpublic card-derived targets. See item 1. |
| 5 | ACCEPT | A non-shortcut search is a conservative pre-launch reading of scored hidden-path coverage. |
| 6 | ACCEPT | The archive yields the 30 played Round 27 skip pairs. The code ranks the LHF-ineligible subset with the specified tag. |
| 7 | REJECT | One combined readout is reasonable. Its current receipt can pass without live H2, an exact authorized extension or verified finalization. |
| 8 | REJECT | Two documents are a reasonable interface. The readout must bind the schedule, actual list bytes, receipt and control results together. |
| 9 | REJECT | The live mask check is correct. The checker still needs to bind that evidence to real logged entries and reject impossible targets and steps. |
| 10 | ACCEPT | The adaptation counts face-down scored rows only and reconciles them to lh_face_down. Item 4 strengthens scope and completeness. |
| 11 | ACCEPT | The source arm's identity pins structural fills. Round 27 equality applies to their shared row and streams. |
| 12 | ACCEPT | The proposed c/t/u sources and e/q arithmetic are correct. Item 7 makes the checker enforce their provenance and completeness. |
| 13 | ACCEPT | Keep lh_changed, score_checks and score_matches. Normalize only the named counters and archive schema differences. |
| 14 | ACCEPT | The frozen plan requires checked, logged artifact bindings. It does not require porting the entire Round 28 official-readout mechanism. |
| 15 | ACCEPT | DNA and consumable hooks cover the identified unsorted insertions, and the public visible-order check runs before decisions. |
| 16 | ACCEPT | Reference games receive the intended accounting, progression and termination checks, with the source RR scope for fills. |
| 17 | ACCEPT | Strip the treatment-only row counters after checking that they reconcile. They are zero on skip games. |

## Build report questions

| # | Review | Resolution |
|---|---|---|
| 1 | ACCEPT | Keep the frozen plain-path procedure and reprice it from both smoke machines. Include plain decisions and all eligible game runtimes. A search limit requires an amendment before Stage A. |
| 2 | REJECT | The launch log cannot substitute for the checked live H2 gate. Require the manifest and checkpoint evidence in item 2. |
| 3 | ACCEPT | Fixture evidence is sufficient before the prescribed smoke. Record whether a real no-change F game occurs and passes whole-game equality. Keep the gate even if the original smoke has no such case. |

## What I verified

- The freeze-to-build diff leaves lookahead_hand_rule.py, rust_baselines.py, all V2_SOURCES files and native/ byte-identical. The baseline identity fixture passed, including obs v2 7d6e2895…, RR c0a5989a…, RR78 8c0bc928… and the unchanged LH block. Ordinary control gameplay and non-F LH use the existing path. The new hand-event step is a Round 29 output schema addition.
- Traced M from the final action and pre-step facing to post-step discard membership, including network discards, blind reset and disable. The two public history guards are independent. The reconstructed playing areas remove raw hidden IDs and pile order. Item 1 concerns metadata copied separately.
- Traced exact legal hidden candidates, shortcut ties, eight shared worlds and root batch prefixes, fresh continuation streams, the one-draw continuation, empty-hand terminal, the plain LH swap model and the seed span. Both paths reserve synthetic IDs above the live range and advance the preview counter. Real dict-scorer fixture tests passed on both paths.
- A separate read-only archive rebuild reproduced 1,800 Stage A references, 697 eligible pairs with 310 played and 387 fills, and 1,178 smoke references including the 30 Round 27 skip games. The eligible TSV matched byte for byte and both reference worlds reported zero gate failures. The diagnostic used the archive checksum index and hashes of committed reference files in memory.
- The paired blinds and clustered first-F loss formulas, S1–S5 predicates and S5 arithmetic, N and exposure floor, and verdict precedence agree with the plan given valid inputs. Items 3 through 7 address invalid inputs and stage admission.
- Ran the allowed pytest command restricted to CPUs 0 and 1 at nice 19, with bytecode disabled and BLAS/OpenMP threads capped. The selection was the full file except whole_lhf_games and checker_reference_worlds. **50 passed, 2 deselected.** The boss-list test inspects no-play selector state. The archive case was checked separately without writing files.
- The pstack Prove It Works principle led me to verify the checker and projection findings with in-memory inputs. Reproduced missing-step false passes, impossible F step and slot acceptance, smoke coverage without H2 and private Idol metadata in the projection. The first diagnostic ended in a fixture setup error after printing the prefix/H2 results. A corrected follow-up established the Idol and archive results.
- I launched no smoke, panel or systemd unit, played no reserved deal, edited only this worktree note, and made no commit.
