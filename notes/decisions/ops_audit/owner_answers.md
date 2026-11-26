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
