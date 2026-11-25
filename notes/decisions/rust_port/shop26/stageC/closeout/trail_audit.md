# shop26 Stage C close-out: trail audit (show-me-your-work, 25 Nov 2026, about 23:50 SGT)

Scope: this close-out thread's rows in `notes/decisions/jackdaw_rust_upgrade_campaign.tsv`, from 15:27:43Z 25 Nov
(the first row after the run thread's hand-off row of 15:26:48Z), checked against this thread's transcript
(`~/.claude/projects/-home-lostcase--t3-worktrees-balatro-rl-shop26c-run/d394bc33-d374-4928-9b24-6510649f058a.jsonl`)
and against the files each row points to. Rows are never edited; corrections are new rows.

| Row (UTC) | Claim | Check | Finding |
|---|---|---|---|
| 15:27:43Z process | close-out picked up; entry 72 for Stage C, 73 for Round 32 | the two t3_thread_send messages and the Round 32 coordinator's reply in the transcript | True. Two defects: the skill asks for phase `start` on a run's first row (it says `process`), and its evidence gives the reply time as about 16:10Z; the reply came at about 15:27Z. The time was already superseded in the 15:39:01Z row; the phase gets a new row. |
| 15:34:36Z result | failure facts (teacher agreement, probe factors, C2-O shop and economy) | reran `closeout/failure_facts.py` output against the row: every number matches `failure_facts.txt` | One wording defect: "interest stays capped at $5 a round in 87-88% of games" is looser than the data. The data say the largest one-round interest equals the $5 cap in 87.3% (P) and 88.3% (O) of games (`games_by_largest_round_interest`). Superseding row added. |
| 15:39:01Z closeout | entry 72, card, README row, proposal on the branch; publishing waits on the merge hold | commit 0dd9a2d21; `site/lab_notebook.html` has one entry numbered 72, tags balanced; the card renders from the two JSON files | True. |

Gaps (decisions or actions with no row), added as rows:
- The brief said Linux holds "the C1 models"; it holds only `shop26co_s1` (final.zip and manifest). The other eight C1
  copies, every `.gates` folder and the C1 milestone checkpoints are Mac-only (`ls` on both machines). This changed
  the retention plan.
- The retention draft (`stageC/retention.md`, commit 1d6bb34e9) and the notices to the ops-audit thread and the
  Round 32 coordinator (merge-conflict blocks) were not logged.
- The notebook numbers were checked against `failure_facts.txt` and corrected before commit (Brainstorm "about 25
  times" Blueprint was wrong, 14-15 times is right; sales and buys per visit ranges); the wrong figure never reached a
  commit, so it needs no correction row.

Not checked here: rows before 15:27:43Z (the run thread's; they were reviewed by Sol in the C1 and C2-O result
reviews).

## Addendum after the Sol trail review (26 Nov 2026, about 00:30 SGT)

Review `advisor/shop26_stageC_closeout_trail_sol.md`: NEEDS FIXES, 6 blocking. Each claim was checked against the data
before acting (Tarot shop buys 2,435 P / 1,675 O and zero RedeemVoucher actions in the event streams; 30 C2-O `.gates`
folders with 510 files on Linux; games with a one-round interest above $5: 109 P, 112 O). All six were applied:
1. The proposal, entry 72, README and handoff no longer treat Stage B's +0.049 as a ceiling or say R/RR act exactly
   where the learned shop is idle; the recommendation is a hypothesis with a no-training same-state check first.
2. `failure_facts.py` now counts shop Tarot buys and RedeemVoucher actions, and labels the idle-visit share as "no
   joker or planet and no pack"; interest is described as base interest (at most $5, reached at $25). Outputs rebuilt.
3. The teacher text says the probe probabilities fell after the switch-off (cause not isolated), that the saved-state
   check covered probe labels only, that sale/buy agreement pools both copiers, and gives the batch cross-entropy
   change from update 175 to 195 instead of "still falling".
4. Retention: a source-relative inventory gate before any removal; Stage B logs, fixtures and smokes verified and
   second-copied; single copies (refused first C1 run, the Linux shard) archived with verified copies; parent hashes
   checked.
5. Retention: a post-compression reconciliation gate against the original sha256 before any job source goes; the
   Stage B raw-out exception recorded.
6. Inventory corrected (C2-O `.gates` are on Linux); handoff says verdicts final, storage pending.
Superseding log rows were added for the rows of 15:34:36Z (failure facts) and 15:42:41Z (storage).
