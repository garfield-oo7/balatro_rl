VERDICT: FIX REQUIRED

Independent GPT-6.2-Sol review of Round 29 build `8646ea922`. The last behavior change is `8437cba42`. The checkout at `ff710d30d` adds only the build report. The frozen plan hashes to `e7e6a8366a5eb80230fd1530f5975476ce3a8a6c6b6081dea9fbca8ff115d82a`. I applied the requested blocking standard to admission, honesty, and evidence used by the stop rules and verdict.

## Round 1 findings

| Item | Status | Code and regression |
|---|---|---|
| 1. Private round targets | **RESOLVED** | `public_round` at `scripts/lhf_rule.py:269` feeds both scoring paths via `project`. The two H1 cases at `tests/test_round29.py:576` change all four targets and compare public input, real scorer snapshots, choice, decision row, and seeds. The held-joker case at :597 checks the projected target values. The engine scoring source establishes which values affect a preview. |
| 2. Live H2 on both machines | **NOT RESOLVED** | The CLI requires H2 for smoke and refuses it elsewhere. The manifest and per-row counters are checked on both machines. The tests at `tests/test_round29.py:845,860,2001` cover mode, counted builds, missing receipts, and injection of a foreign raw card into a plain descendant. The hook still certifies an incomplete or rearranged board. See A. |
| 3. Hand-event steps | **RESOLVED** | `scripts/rust_shop_panel.py:1222` checks integer, increasing pre-action steps within a blind. Resume invokes it at :361. The prefix checker at `scripts/round29_check.py:353` validates fresh treatment and control and exempts archived control steps. The cases at `tests/test_round29.py:2015,2051` check missing and malformed steps on the prefix and resume paths. |
| 4. Executed F actions | **NOT RESOLVED** | `scripts/round29_check.py:257,287,325` checks slot ranges, blind intervals, row order, hand scores, and aggregate play and discard counts. The test at `tests/test_round29.py:2074` rejects late, impossible, collided, and dropped rows. A discard claim can still occupy an independently recorded sale step, and equivalent actions can be scored as a change. See B. |
| 5. Frozen smoke and Stage A lists | **NOT RESOLVED** | `scripts/rust_shop_panel.py:1373` independently pins the raw list by route and Stage A arm. The finalizer requires the raw list and the smoke checker rejects partial, repeated, and unsolicited extensions at readout. The CLI test at `tests/test_round29.py:1088` and list regressions at :2109 and :2129 cover these changes. Launch still accepts an unsolicited extension and the smoke checker can certify missing checkpoints. See C and D. |
| 6. Stage B provenance | **NOT RESOLVED** | `scripts/round29_check.py:1329,1349,1447` now verifies treatment list bytes and receipt bindings against the actual control, checks both manifests' sizing and schedule inputs, checks empty chunks, and seals the artifacts in the HELPS readout and receipt. The cases at `tests/test_round29.py:1228,1890,2152` exercise substitution, stale receipts and schedules, invalid admission digests, and final bindings. The parsed-list digest is still self-reported at readout, and a new manifest can claim preexisting checkpoints. See E and F. |
| 7. S5 pricing | **RESOLVED** | `scripts/round29_check.py:699,1227,1234` requires Mac results and one positive finite checkpoint time per priced game, matches the row and identity to the checked game, and seals the timing files and formula inputs. `tests/test_round29.py:2213` covers platform wiring, duplicate and missing times, zero, and NaN. The test at :1854 validates the archived reference pricing source. The remaining launch-side Mac check is G. |

## Source audit for item 1

I read Jackdaw at `cb107f4` in `~/personal_projects/jackdaw-wt/score-api-023` and unpacked the installed vanilla Lua into a private scratch directory. The Balatro executable hashes to `0d75fe164accf3312734d4b37ac98788dd15f0b8e4f9bb8b7f90c4e59de93f47`.

| Snapshot fields | Source and disposition |
|---|---|
| `current_round.idol_card`, `mail_card`, `castle_card` | `round.rs:228–272,281–319` selects a non-Stone card by sort-ID order. Vanilla `functions/common_events.lua:2271–2324` implements the same target rules. At `card.lua:840,880,894`, the held jokers' tooltips show the Idol rank and suit, Mail-In Rebate rank, and Castle suit. The exported Idol `id` is the displayed rank's fixed numeric encoding. The projection keeps the Idol target only while held and uses schema-valid start constants for Mail and Castle everywhere. `joker/batch_c.rs:207–211` reads the Idol target for scoring. `joker/batch_d.rs:588–601,625–645` reads the other two targets on discard. Castle's stored chips are used during scoring and shown in its tooltip. |
| `current_round.ancient_card` | `round.rs:298–312` uses RNG and the previous suit. Vanilla `card.lua:891` shows the held joker's target. `joker/batch_c.rs:324–327` reads it for scoring. The projection uses a constant while unheld. Vanilla `card.lua:725–732` hides these tooltips for debuffed jokers. In the frozen White Stake F scope, the four bosses do not debuff held jokers. Crimson Heart's joker-debuff branch is outside the scope. |
| `pack.dealt`, `sim.pending_deck_bottom`, `sim.next_sort_id` | `snapshot.rs:752–767,958–960` exports hand sort IDs in an open pack and full card records in the pending deck-bottom list. The projection refuses either case. Section 3.6 expressly permits the live allocation counter as the synthetic-ID start. Each preview advances its own counter over the synthetic range. |
| Remaining copied state | I traced `snapshot.rs:647–688,771–782,803–969`, the exported card ability and area fields at :306–362 and :457–495, and the joker writes. The remaining card-derived historical values are public scores, hand statistics, money, or displayed held-joker accumulators. The relevant examples include Castle chips and Hit the Road's multiplier. Held and shown items retain their own IDs. Those IDs do not cross-reference a hidden playing card. The RNG stream and run seed are replaced, and I found no other hidden playing-card or sort-ID reference in the copied non-playing fields for this scope. |

## Blocking findings

### A. Live H2 can certify a missing card on a scorer board

**Code and reproduction.** `scripts/lhf_rule.py:493,682,842–869` supplies a registry and a counter. The final check tests membership and uniqueness over the cards that happen to be present. It does not compare the expected IDs in each area in order. I removed one canonical deck card from the second `Scorer._edited_dict` result of the real plain-path fixture. The dict scorer accepted the board and the row reported all builds checked (514 of 514). A misplaced or reordered registered card also satisfies the membership test. Sections 3.6 and 4 require the correct assignments and counts on those boards.

**Fix and test.** Supply expected ordered card IDs and provenance per area for the node, based on the sampled hidden node or the plain node's frozen swap convention. Check its final scorer layout and counter against those expectations. Extend the real scorer descendant test to omit a canonical card and to move or reorder registered cards while keeping IDs unique. Keep the existing raw-card and H2 on/off tests.

### B. Persisted F evidence still permits a false divergence

**Code and reproduction.** At `scripts/round29_check.py:304–319` every F row with no score at the following step can claim a discard, including a step independently logged as a joker sale. In a fixture with one play and one discard, I placed the claimed changed discard at the sale step. Both `prefix_failures` and `honesty_failures` returned no failures and the pair counted as exposed. At :249–254 and :331–336 the schema parses slot tuples but change detection compares the original string. Replacing one of two equal target strings with the same slots plus a trailing space also passed both gates as exposed. These false passes can alter S*, the prefix cut, and exposure.

**Fix and test.** Reconcile F and aside records with independent executed action entries at the same step, including chosen slot targets. A Round 29 recorder hook can capture the final public type and slots after all overrides. Preserve the live exact-mask assertion and canonicalize or reject noncanonical target strings before comparing action identity. Verify blind intervals against game steps and reject collisions with hand events. Add the sale/claimed-discard collision, equivalent target strings, and changed valid-in-range targets that disagree with the recorded play or discard.

### C. The smoke extension has no launch-side coverage gate

**Code and reproduction.** `scripts/rust_shop_panel.py:1362,1377–1383` rejects smoke receipts and accepts either committed list independently. With the real extension bytes and H2 enabled, the CLI fixture reached the worker-pool boundary without any initial smoke evidence. `scripts/round29_check.py:1185–1186` rejects an unnecessary extension only after it was played. The CLI regression at `tests/test_round29.py:1118` currently expects this unauthorized launch to succeed.

**Fix and test.** Issue a distinct extension admission after both initial outs pass the validity gates and lack coverage. Bind the build and the initial and extension list hashes. Require it on the extension launch and reject it on the initial launch. A pre-pool test should reject the committed extension without qualifying evidence and accept it with the matching admission.

### D. Smoke finalization can pass with missing checkpoints

**Code and reproduction.** `scripts/round29_check.py:1110–1131` only iterates files returned by `read_out`. I finalized a fixture with the real finalizer, kept the manifest, finalization record, and compressed results, and supplied the checkpoint list that a copy missing its checkpoint files would give. The finalized gate returned no failures. The smoke harness at `tests/test_round29.py:1969–1981` also permits an empty checkpoint list with a nonempty manifest. A lost or incomplete transfer can therefore produce a receipt without the required read-back evidence.

**Fix and test.** Reconcile the physical checkpoint files with the finalized record and require their parsed pair multiplicities to match the pinned manifest. Keep the result hash check. Test a real finalized fixture with one checkpoint missing and with all checkpoints missing. The smoke receipt should fail in both cases.

### E. The Stage B parsed-list digest is not recomputed

**Code and reproduction.** `scripts/round29_check.py:548–587,1359–1382` checks the admission digest and validates treatment file bytes and their parsed set. The inherited check at `scripts/round27_check.py:370–387` only compares the two declarations of the parsed-list digest. I supplied the matching manifest and result pairs, changed both declared digests to the same incorrect value, and got no errors from completeness. The Stage B provenance test replaces `arm_checks` and its manifests omit the parsed digest.

**Fix and test.** Recompute `rust_shop_panel.deal_list_sha` from the manifest lists and require it to equal both declarations. Require the treatment manifest's lists to match the parsed file, including multiplicity. Test matching wrong declarations and a manifest list with a duplicate pair, through the real Stage B validation path.

### F. A new manifest can claim old checkpoint rows

**Code and reproduction.** `scripts/rust_shop_panel.py:1005–1013` writes a new manifest into an output with existing checkpoints when its manifest is absent. I reached the worker-pool boundary on this path and observed the new manifest. Resume at :343–364 then trusts gameplay identity and thresholds, which do not bind a checkpoint to the schedule or admission. A copied Stage B control checkpoint with otherwise valid gameplay can be counted under the current schedule, even though it ran under an earlier schedule. The same issue can bypass the per-job admission on cached rows.

**Fix and test.** Refuse a Round 29 output with existing checkpoint evidence and no matching manifest. Retain valid matching-manifest resume. Add CLI tests with a preexisting checkpoint and no manifest, a stale manifest, and a matching manifest. Stop at the worker-pool boundary.

### G. Preflight admits forbidden machines and gameplay inputs

**Code and reproduction.** `scripts/rust_shop_panel.py:1395–1396,1409–1421,849–866,991–1004` checks a smoke receipt for Stage A and the scheduled host for Stage B. It records the observed model, threshold configuration, and wheel without comparing them to the experiment pins before workers can start. I reached the pool boundary on Linux Stage A with the pinned list and a smoke receipt fixture. I also reached it on a Stage B control with substituted model and unofficial wheel hashes. Sections 2, 7, and 8 fix those inputs, and Section 7 schedules Stage A on the Mac. A later readout refusal would occur after playing the games.

**Fix and test.** Check the scheduled host, exact platform wheel, model hashes, and thresholds against the frozen inputs before starting workers. Reuse the pins the checker reads. Extend the pre-pool tests to vary one dimension at a time and keep matching-input positive cases. Keep the Linux Stage A readout refusal as a separate defense.

### H. A loss followed by more blinds can pass accounting

**Code and reproduction.** `scripts/round29_check.py:417–429,456–474,865–874` relies on the inherited termination gate at `scripts/round28_check.py:470–507`. That gate checks the count of beaten rows and the final outcome but allows an earlier loss. In memory, I took a recorded Round 27 reference that beat its first F Boss and lost the next blind. I changed that F Boss outcome to lost and adjusted the row's beaten count to match. The full Round 29 `game_failures` still returned no failures, and `first_f_lost` changed to 1. If present after the matched entry in treatment evidence, this can change both the blinds difference and Δ1.

**Fix and test.** Require every nonterminal blind to be beaten and make the final blind and run outcomes agree. Require blind indices and step intervals to support prefix accounting. Add the mutated two-loss case and a malformed interval case to the actual game validation tests.

## Deferred should-fix decisions

| Build report item | Judgment |
|---|---|
| 1. Smoke and Stage A/B descriptive measures | May wait for the respective readout. Both paths and machines still need smoke repricing, and the declared Stage A/B secondaries need reporting from the checked artifacts. They do not enter the current gates, S5 calculation, or Stage B verdict. Preserve the checkpoint evidence now. |
| 2. Panel export flags, HELPS PASS field, and physical artifact hash | May wait for the panel route. The real HELPS receipt is issued only for a passing Stage B readout. The panel checker requires that status, and export requires a panel receipt over its exact result bytes. Finalizing after issuing that receipt can make the export fail closed. Check the intended representation and cross-round flags before using the panel route. |
| 3. Launch input pins and separate notes commit | The model, thresholds, exact wheel, and Stage A host cannot wait. See G. Recording a separate notes/list commit may wait where the job binds exact list and receipt bytes and the campaign logs their origin. |
| 4. Accounting and missing archived row diagnostic | The accepted impossible loss and the blind bounds used for S* cannot wait. See B and H. A missing archived treatment key can crash after recording the gate failure at `scripts/round29_check.py:783–785`. It cannot issue sizing or a passing receipt, so the clearer diagnostic may wait. |
| 5. Unmanifested checkpoints and artifact retention | Reject unmanifested resume before launch. See F. Retaining logged sizing and readout files is operational work. Their hashes already prevent accidental substitution. Preserve both the file and its hash before relying on it. |

The earlier control import concern is resolved. The smoke-mode helper in `scripts/rust_shop_panel.py:1218` reads the flag directly. The control's precheck and identity path do not import LHF.

## Verification

- Ran `tests/test_round29.py -k 'not whole_lhf_games'` with `-q -p no:cacheprovider` in the prescribed Jackdaw environment, restricted to two cores at nice 19. Bytecode was disabled and BLAS and OpenMP threads were capped at one. **64 passed, one deselected.** The selection included the pinned archive rebuild and no-play boss-list check.
- Ran separate read-only fixture probes at nice 19 for A–H. The CLI probes stopped at the mocked pool constructor. The first H2 fault injection removed a card before swap resolution and caused a missing-ID error. The corrected probe injected after the swap and reproduced A with the real dict scorer.
- Checked the plan hash, checkout ancestry, engine source, vanilla Lua, and `git diff --check 51096b9b1 8646ea922`. Applied Prove It Works by testing the real scorer, finalizer, and CLI boundaries. Applied Test Behavior, Not Implementation by checking whether bad inputs could obtain a checked-board count, exposed status, or pool admission.
- Played no reserved deal. Started no smoke, panel, or systemd unit. The review note is the only change in the worktree.
