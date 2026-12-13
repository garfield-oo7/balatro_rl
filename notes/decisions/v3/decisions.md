# v3 reset: the owner's decisions (12 Dec 2026)

Source documents in this folder:
- `ADVICE.md`: Gemini Neon's reset plan, accepted as written.
- `REPORT.md`: Neon's read of 468 strategy videos.
- `system_audit.md`: Neon's system audit.

Independent review: `notes/decisions/advisor/astra_v3_review_2026-12-12.md` (GPT-6.3 Astra).

| # | Decision | Owner's answer |
|---|---|---|
| Direction | Stop adding scripts that change what the agent does. New networks learn every decision themselves, joker buying included. shop13c is kept only as a benchmark. | Agreed, 12 Dec |
| D9 | Path (b): Neon's full v3 reset | (b) |
| Plan | Adopt `ADVICE.md` exactly as written, without the coordinator's amendments (later first launch, narrower 3 Jan bar, Christmas nights caveat) | Accepted as written, 12 Dec |
| D2, D3, D6, D7 | As in `ADVICE.md`. **D2:** two lanes (explore with 3 copies on V3_DEV; confirm with 6 copies on V3_CONF_2). **D3:** reward of +1 per blind slot, paid when a blind is beaten, skip-neutral; r_win 25; r_step 0; 30-move cap per shop visit. **D6:** swaps stay masked. **D7:** 6 copies to confirm. | Accepted |
| D4 | Network + joker reorder only | Accepted |
| D5 | Close Round 34: it is a script lever | Close |
| AO | The joker reorder stays in every arm | Keep |
| Reviews | No GPT-6.2-Sol reviews. Neon's process: automated invariant checks, then one blockers-only round by Opus 5.5 or Neon, plus the advisor tool. | Accepted |
| Compute | MacBook only, 23:00-08:00 SGT; the Linux box runs no training or evaluation | Accepted |
| Approval | One approval per night, covering that night's listed jobs | Accepted |

Note on dates: `ADVICE.md` was written on 6 Dec. It assumed a code freeze on 12 Dec and a first launch on 13 Dec, but no v3 code had been written by 12 Dec. Its calendar therefore starts later than written. The plan's content is unchanged.
| Build reviews | Code reviews of the v3 build by GPT-6.3 Astra (Codex, effort high, normal speed). Gemini 4 Neon only sparingly (limited usage). Most building by subagents. Start training as soon as the checks pass. The network makes every decision; no script dictates moves (AO1 is the owner's one exception). | 12 Dec, about 21:40 SGT |
| D-caps | Shop-row and action limits (P0 found 192 rows / 640 actions overflow). Independent reviews by Astra and Neon (`advisor/v3_caps_review_{astra,neon}.md`): both reject keeping 192/640 and defer two-step targeting to v3.1. Choice: (a2) Astra's version, 2,304 actions and shop rows stored as references (item row + up to three target cards), computed only for populated rows, play/discard slots never shifted by an overflow, three target cards shown. | (a2), 13 Dec |
| After night 1 | (1) Finish the 30M schedule, then evaluate the three copies on V3_DEV; start now, not at night (owner, 13 Dec ~11:00 SGT: "don't wait"). (2) Diagnose the s3 dead end (TRAIN3x1, episode 40,293) before more training passes. (3) Merge v3-build into main after the diagnosis. (4) Work continues from the Mac. After the merge, tell the move thread so it can finish the Linux cleanup. | 13 Dec, about 11:00 SGT |
| Stuck pack (s3 dead end) | The Linux thread asked whether an Arcana or Spectral pack that cannot be skipped and has no usable card (hand 0 of 7) should end as truncated with reward 0 (a) or as a loss with -1 (b). Owner chose neither: "can you instead check what is the bug that is causing this and how to fix it, rather than cutting it short or treating it as a lost game". So: find the root cause (why the deck was empty in an Ante 7 shop: jackdaw draws min(deck, hand space) when the pack opens, so hand 0 means deck 0) by the exact replay of TRAIN3x1_40292, then fix it. No reward or truncation change. Relayed from the Mac home thread. | 13 Dec, about 12:10 SGT |
| Dead end under v3 (13 Dec, after the root cause in `day1_dead_end.md`) | Option (4): keep the real-game rule (no mask on Immolate, no simulator change) and count the stuck game as a loss: "count this as a loss, since the agent made a mistake that caused the game to go into a soft lock". Built on v3-day1: under the v3 reward a dead end is terminated with step + r_loss (-1), both routes; `run/dead_end` record and counter kept; legacy reward and v1/v2 unchanged (golden_v12 identical). Applies from the next training pass; the v3.0 30M results stay as they are. Relayed by the build thread. Supersedes the premise of the "Stuck pack (s3 dead end)" row (7709292f) that the deck was empty: the sampler showed the deck held 45-50 cards and Immolate, picked at hand size 5, destroyed the dealt hand (`day1_dead_end.md`). | 13 Dec |
| Blind skipping (13 Dec, after the V3_DEV readout: 2.7 skips per game, s3 3.6) | "yes I agree with this": no reward change; the next pass logs the tag taken at each skip, and the next evaluation compares skip counts with results. Goes into the next-pass plan (the Mac home thread carries it). Relayed by the Mac home thread. | 13 Dec |
| Balatro game files (the skip rule's source) | "the balatro games exist in the linux dev box, but for now we can just rely on the jackdaw's copy": no check against the real game's code for now; the skip rule stays as jackdaw ports it (Balatro 1.0.1o). The game files are on the Linux box, for later; note this before the box retires. Relayed by the Mac home thread. | 13 Dec |
| Model backups after the Linux retirement (13 Dec, 16:45 SGT) | "let it just be mac only for now, we will think about it latr": new v3 models (Ablation A and later) stay on the Mac only, with no second copy, until the owner picks a target. The v3.0 30M models still have their 13 Dec copy in Linux `~/balatro_backup` (frozen archive). Treat every Mac model as the last copy: never remove one without the owner's path-list approval. |
| The three unexplained kills (15:25, 15:58, 16:12 SGT, 13 Dec) | "it might have been or some subagent, I remembering using the terminl to past an elvenlabs key in the mac terminal around then": cause not confirmed. No `pkill` or `killall` appears in the shell history or in any Claude, Codex, Gemini or T3 session log written that afternoon. Long jobs now run under launchd (`jobs/v3a/supervisor_v3a.sh`, ProcessType Interactive), outside any agent session; later passes launch the same way. |
