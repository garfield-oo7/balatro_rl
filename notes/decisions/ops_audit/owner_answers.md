# Owner answers to the ops-audit questions (26 Nov 2026, about 10:48 SGT)

| # | Question | Answer | Rule or action taken from it |
|---|---|---|---|
| 1 | What did "zipping everything on Linux" mean? | The `data-csv-gz` branch. "Merge this branch into main and make it the default." | Land `data-csv-gz` on `main` (and `jackdaw-rust-upgrade`) now that Round 33 has started, by its README recipe. Gzipped per-game CSVs become the default for all new work; its AGENTS.md rules come with the merge. Thread: "data-csv-gz landing". |
| 2 | Who approves in-scope plans and amendments? | The Sol + Opus council, with the owner's reserved decisions listed. | Reconcile `notes/campaign_protocol.md` steps 2 and 6 with AGENTS.md "Autonomy". Owner keeps: file removal, Blue Deck, Mac battery permission, joker-reorder waivers, explicit holds. Thread: "ops rules build". |
| 3 | Machine policy | Mac first; Linux games only where the plan allows it in advance. | AGENTS.md machine section and campaign step 3. Thread: "ops rules build". |
| 4 | For the next two passes: 3-round code-review cap, one final smoke per changed launch path, a pre-launch check, one ready Mac job | Yes, and measure it. | `notes/minimum_tests.md`, AGENTS.md "Tests", campaign steps 2, 3, 6 and 8; a read-only pre-launch check script; a Mac job queue rule; time logging for two passes. Thread: "ops rules build". Round 33 Step 1 told now. |
| 5 | Mac storage | Compress each finished panel at its close-out; leave old files for later. | Campaign step 7: finalize panels at the source before any transfer between machines. Thread: "ops rules build". |
| 6 | Clean-up approvals | One round with exact path lists. | The ops-rules thread prepares one path-list round for the items no close-out owns (`~/balatro_backup/from_mac/jru`, older plain panels, `.cache/jru_score_api`) after second-copy checks. shop26 paths stay with the shop26 close-out; Round 32 worktrees with Round 32's owner. Nothing is removed without the owner's approval of the list. |
| 7 | When to land `data-csv-gz` | At the start of Round 33, as planned. | Round 32 closed at 02:02 SGT on 26 Nov, and Round 33 has started, so it lands now (see 1). |

## Round 2 (26 Nov 2026, 12:46 SGT, in the Ops rules build thread)

| # | Question | Answer | Rule or action taken from it |
|---|---|---|---|
| 8 | Remove Round 33's 14 finished agent worktrees (about 60 GB under `~/personal_projects/balatro_rl/.claude/worktrees/`)? | Yes, now. | Sent to the Round 33 Step 1 thread at 12:46 SGT with the 14 paths and checks (head in origin/round33, clean, unused; `git worktree remove` without force). |
| 9 | (owner's own instruction) | Pause everything after Round 33's current work, until the owner sits down to go through the whole project (tomorrow at the earliest, or later when they say). | Steered at 12:46 SGT: Round 33 Step 1 (after the removal), the data-csv-gz landing (finish the current test step, stop before merging unless already merged) and the shop26 Stage C close-out (finish the current step). This thread holds the ops-rules merge and the housekeeping units. |

Still open for the sit-down: whether a sub-agent's worktree counts toward the scratch-worktree cap; merging the ops rules
(an accept-on-probes vote, or one short Sol check of the round-3 fixes); who signs off a fix after round 3; housekeeping H1, H6, H8, H9.

## Round 3 (26 Nov 2026, about 23:35 SGT, in the Ops rules build thread)

| # | Question | Answer | Rule or action taken from it |
|---|---|---|---|
| 10 | Go ahead with the data-csv-gz landing (its Sol code review, then the merge)? | "Can you merge it for me." The owner also said Round 33 has been fixed and its runs have started. | The pause is lifted for this landing only. The data-csv-gz landing thread was steered at about 23:35 SGT to run the Sol review (at most 3 rounds), merge origin/main and origin/jackdaw-rust-upgrade, retest, push to both with plain merges, add the log row and tell Round 33. It runs nothing on the Mac while Round 33 plays. |

Still open: whether a sub-agent's worktree counts toward the scratch-worktree cap; merging the ops rules; who signs off
a fix after round 3; housekeeping H1, H6, H8, H9.
