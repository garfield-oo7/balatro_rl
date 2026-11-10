# Strategy review of 8 Nov 2026: proposals kept for the questions round after shop03 (NOT approved)

Source: strategy-review thread (mcp:07c6c983, settled 10 Nov), branch `analysis/strategy-review-2026-11-09` (local
commits up to 8c3e3cd; report, Sol and Opus reviews and facts in `notes/decisions/strategy_review_2026-11-09/` on that
branch). The owner never answered these 8 questions. Settling the thread approves none of them. The questions thread
after shop03's pass reconciles them with later owner answers before asking one round. Status as of 10 Nov
(GPT-6.1-Sol thread audit, `thread_audit_2026-11-10.md`):

| # | Proposal (recommendation) | Status on 10 Nov |
|---|---|---|
| 1 | Change direction after shop03: a bigger win panel, a "scored shop" trained on the late game, a search over shop decisions (rec A, yes) | Open: ask after shop03's verdict |
| 2 | The Rust port carries on at its own pace; strategy work gets the machines first (rec A) | Largely overtaken by A9-A12; revisit when port work resumes |
| 3 | Free the MacBook for a speed test of shop02's recipe, then train on it | Done in effect (step-4 and native speed measurements) |
| 4 | Add a 3,000-seed panel only for the win rates of final candidates; report Ante 5-8 pass rates | Open |
| 5 | shop03 round 4 as recommended, with the control arm | Covered (owner Q3 and Q7 of the first campaign) |
| 6 | Approve work as "if this, then that" sequences; advisor after each seed only when something unexpected happens | Open; conflicts with the current campaign protocol (advisor round after every run), so unapproved |
| 7 | Interim target: 5% wins on the 3,000-seed panel, keeping the 50% Blue Deck bar | Open |
| 8 | Fix stale lines in AGENTS.md and the campaign protocol (Fable sub-agents, "project at L1", own-shop wins on one deal) | Partly done (reviewer rules updated to Sol); the L1 and wins lines are still stale |

Key findings behind them (from the report): wins come from a handful of deals (68 of 82 winning games on four deals on
42404f6); with the strongest hand player, 67% of deaths are on boards no player could clear; shop02 ends 530 of 900
games in Ante 5 or 6 with $80-88 unspent; a 300-game win count has a 95% interval of about 0.3-2.9% at 1%.
