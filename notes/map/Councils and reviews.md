---
tags: [concept]
---
# Councils and reviews (Astra, Neon, Opus, the advisor; no Sol)

**Used by:** [[notes/map/v3-0|v3.0]], [[notes/map/Ablation A|Ablation A]], [[notes/map/Ablation A2|Ablation A2]], [[notes/map/v3-1|v3.1]] and the v3 plan itself. Hub: [[notes/map/Concepts|Concepts]].

Independent models check plans and results before they are trusted.

- **No Sol.** On 12 Dec the owner stopped using GPT-6.2-Sol as a reviewer, because its reviews fixated on edge cases and pushed the project the wrong way ([[AGENTS|AGENTS.md]], "No Sol reviews").
- **Neon's process.** Automated invariant checks before every launch, then one fresh review round that reports blockers only. A blocker is a problem that would waste a night of compute or make a result untrustworthy.
- **The council.** For v3.0, GPT-6.3 Astra reviewed the build code, and Astra and Neon each reviewed the shop-row limits (decision D-caps). Ablation A's readout was scored by Astra 8/10, Neon 7/10 and Opus 6/10, and was revised after their findings. For A2 and v3.1 the owner asked for a council at every step. A2's readout was scored by GPT-6.3 Astra 8/10, Gemini 4 Neon 9/10 and Claude Opus 5.5 9/10, none with a blocker. v3.1's plan and code were reviewed by Astra and Neon. After v3.1 lost, Opus and Neon each reviewed the four investigations into why ([[notes/map/v3-1 deep dive|v3.1 deep dive]]), and Neon reviewed the code of the two follow-up arms ([[notes/map/v3-1 tests L and S|v3.1 tests L and S]]). Neon then reviewed the v3.1 write-up itself and returned FIX FIRST, and the readout, entry 78 and these pages carry its fixes (`notes/decisions/advisor/v31_writeup_neon.md`). Their answers are saved under `notes/decisions/advisor/`.
- **The advisor** is a stronger model that a thread consults at set moments, such as when a plan is ready or a run has finished.

**What reviews caught.** Both v3.1 reviewers found that a Turtle Bean makes 13-card hands, which would have overflowed the planned 12 hand rows ([[notes/map/Slot head and hand_refs|Slot head and hand_refs]]). At A2's first step the council found ten bugs in the launch and resume scripts, such as a check that reported success on a failure and a dry run that could kill the real copies. All were fixed before launch. The Ablation A council found that softlock-as-loss applies only under the v3 reward and that skip-tag logging was missing, and the revised readout dropped a sign test that treated 3,000 games as independent.

Sources: [[AGENTS|AGENTS.md]] "No Sol reviews" and "The advisor", [[notes/decisions/v3/v31/council|v3.1 council]], [[notes/decisions/v3/ablation_a2/council|A2 council]], [[notes/decisions/v3/ablation_a2/readout|A2 readout]], [[notes/decisions/v3/ablation_a/readout_draft|A readout]], [[notes/decisions/v3/decisions|decisions.md]] rows "Build reviews" and "D-caps".
