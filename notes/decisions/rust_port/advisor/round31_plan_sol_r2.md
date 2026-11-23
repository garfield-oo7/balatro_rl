DISAGREE

## Blocking items

### 1. The Linux fallback has no accepted timing or repeat contract

F6 runs on one host, so it cannot supply the same-work Linux-to-Mac ratio §4 requires. F5 and F8 explicitly run on the Mac. Even a valid worker-second ratio must account for the different worker count to convert an elapsed cap. Gate (a) also takes pilot worker-seconds as Mac inputs, so a Linux pilot would change the fresh-test verdict through the wrong cost units. On the Mac route, the power pause also affects sizing. The panel's per-game timer uses `perf_counter()`, which includes time while the process is stopped. Round 30 needed a correction for this exact case. [Plan and cost gates](/home/lostcase/.t3/worktrees/balatro_rl/round31-notes/notes/decisions/rust_port/round31_plan.md:212) · [Panel timer](/home/lostcase/.t3/worktrees/balatro_rl/round31-notes/scripts/rust_shop_panel.py:478) · [Round 30 correction](/home/lostcase/.t3/worktrees/balatro_rl/round31-notes/scripts/round30_check.py:1285)

Replace §4's Machine paragraph and add the timing rule to F5, F8 and §5(a).

> Stage P runs on the Mac at W = 12. Record the Mac claim, machine sizing and power check before launch. If the project power gate routes the work to Linux before the first pilot game, require a frozen Linux launch amendment before dispatch. Bind the Linux wheel and worker count, the final-head smoke on that host, the repeat check, the host's start estimate and hard elapsed cap, and how measured pilot times become Mac inputs to gate (a). Keep the 7.0 h start rule and 8.0 h cap in Mac-equivalent units. A Mac pilot already in progress stays on that host and pauses when the power gate requires it.
>
> Record each power pause as an interval on the same monotonic clock as the measured work. Subtract only the overlap with each timed invocation or game from its wall duration. Use those active worker-seconds for F5, F8's r, the pilot's elapsed-factor readout, and §5(a)'s Mac timing inputs. Require complete timing records for the gates.

### 2. Job grouping must preserve the frozen cell order and validity stop

§4 specifies one job per cell and four grouped jobs. The current driver shards each copy's list into contiguous chunks and dispatches those chunks independently. A hash-ordered list within a group can therefore start lower-priority cells while earlier cells are still pending. That changes which diagnostics the cap buys, including whether the Ante 8 Boss sample finishes first. The current worker also proceeds from appending a checkpoint to its next game without waiting for the checker's verdict. [Frozen lever order](/home/lostcase/.t3/worktrees/balatro_rl/round31-notes/notes/decisions/rust_port/round31/lever_brief_r3.md:40) · [Chunk construction](/home/lostcase/.t3/worktrees/balatro_rl/round31-notes/scripts/rust_shop_panel.py:491) · [Pool dispatch](/home/lostcase/.t3/worktrees/balatro_rl/round31-notes/scripts/rust_shop_panel.py:941)

Replace the job and dispatch sentences in §4 and use the same dispatcher for F8.

> The screen checks finish and pass first. Dispatch the listed trigger cells in order, with hash order for submissions within a cell. Open the next cell only after every pair in the current cell has finished and passed. The four groups are staging and storage units. Workers can persist across cells.
>
> Release a worker for its next game only after its prior record passes the checker. A failure closes dispatch for all workers, and the hard deadline closes dispatch and terminates in-flight work. Test a failure at a game boundary and an expiry during a game. Before applying the start estimate, validate all 36 smoke records against the archive, using the applicable pilot stops other than smoke-to-pilot repeat.

### 3. The archive cut needs an explicit rule for shop records without steps

Round 29 shop and pack records carry an ante and no step. In the archive, copy 3, deal 980107 dies at the Ante 6 Small Blind after a cut at step 106. Its shop stream already has four Ante 6 rows. A successful dig can add another Ante 6 shop after the cut. Comparing by ante, as the old Boss comparator does, would include those later rows and reject a valid save. The archive's terminal game makes an exact ordered comparison possible. [Event schema](/home/lostcase/.t3/worktrees/balatro_rl/round31-notes/scripts/rust_scripted_shop.py:1479) · [Round 29 Boss cut](/home/lostcase/.t3/worktrees/balatro_rl/round31-notes/scripts/round29_check.py:466)

Add after the cut-row fields in §4.

> Verify that the archived cut is the terminal losing PlayHand at the end of its blind. Attach the live pre-action step to each replay shop or pack event and track the boundary for each completed shop visit. Compare the full ordered archived shop and pack stream to replay rows strictly before the cut, dropping the replay-only step. Compare the archived visit summaries to the completed replay visits before the cut. Require exact lengths and contents. Test a successful Small or Big Blind dig that adds a same-ante shop after the cut, and a missing or extra shop event before the cut.

## Should-fix items

- Pin both new arms in `ARM_THRESHOLDS` at the baseline's value. The panel CLI indexes that map directly. Make the admission fixtures refuse an LD arm outside its named (copy, deal) list, including outside all existing reserved ranges. [Panel threshold lookup](/home/lostcase/.t3/worktrees/balatro_rl/round31-notes/scripts/rust_shop_panel.py:917) · [Existing admission chain](/home/lostcase/.t3/worktrees/balatro_rl/round31-notes/scripts/rust_scripted_shop.py:531)
- Give the hidden Mr. Bones clear an audit-only decline row for the promised control-clear report. Check the archived action and outcome there. Apply F3's score comparison to supported plain rows.

## Premises verified

- Round 1 items 1, 3, 4 and 6 are resolved by the revised logging and fill proof, F3 acceptance and exclusion budget, public ranker projection, and fresh-test routes. Item 2's cut and two comparison modes are in place, with the step-less shop case above still open. Item 5's F5 sample rule, platform pins and panel-wide AO check are in place, with launch and timing corrections still open.
- Accept `structural_combos_v2`. It generates the same candidate set LH v2's continuation evaluates, including Stone fillers. Use adapted cards as LH v2 does. The root uses the actual mask and requires Bell's forced slot in both play and discard targets. The keep-set adjustment correctly makes qualifying discards contain that slot. [Structural candidates](/home/lostcase/.t3/worktrees/balatro_rl/round31-notes/scripts/public_view.py:189) · [Continuation and Bell filter](/home/lostcase/.t3/worktrees/balatro_rl/round31-notes/scripts/lookahead_hand_rule.py:302)
- Accept the screen quotas. I recomputed the hash lists from the recorded candidate rows. They give 138 hidden-only and 1,617 no-candidate games, and all 30 shadow screens appear among the 60 pilot screens. The same read-only diagnostic confirmed the archived Small Blind cut above. [Candidate rows](/home/lostcase/.t3/worktrees/balatro_rl/round31-notes/notes/decisions/rust_port/round31/facts/candidate_rows.json)

RECOMMENDATION: Keep LD, the ranker and the screen quotas. Fix the host and pause timing, ordered dispatch, and shop prefix before freezing. Keep the 7 h start rule, 8 h cap and 9-net-win gate.
