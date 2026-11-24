# Council brief r1: amendments A3 (reconstruction, replay gate) and A4 (arms, P32, statuses)

**Goal.** Round 32 Phase 2 of the balatro_rl project estimates, for 8 frozen shop rules, a capped same-state effect on
reaching and clearing later blinds. The frozen plan leaves ten choices open that could change a score, a scorable set,
the replay gate or a status. Two amendment drafts close them. You are one of two council seats. Judge each item of
each draft. A3 gates build stage 1 (the reconstruction map, the bare-Game RR78 adapter, the 20-firing replay gate);
A4 gates stage 2.

Repository worktree: `/home/lostcase/.t3/worktrees/balatro_rl/round32` (branch `round32`). Notes dir:
`notes/decisions/rust_port/round32/`.

**Read.**
1. `notes/decisions/rust_port/round32/amendment_A3.md` and `amendment_A4.md` (the drafts).
2. `notes/decisions/rust_port/round32/facts/phase2_build_facts.md`, sections 1-3, 8, 9, 11 (the evidence; probes in
   `facts/phase2/`).
3. `notes/decisions/rust_port/round32_plan.md` v4 FROZEN, sections 2, 3.2, 6, 7 (the clauses being amended).
4. `round32/phase2_roster.md`, `round32/amendment_A1.md`, `round32/amendment_A2.md`.
5. Code as needed: `scripts/replacement_rule.py`, `scripts/round32_capture.py`, `scripts/round24_clear.py`,
   `scripts/blind_recorder.py`, the jackdaw sources the facts note cites.

**Questions, per item of each draft.**
- Does the text close the gap the facts note names, in a way a builder can implement without a further judgment call?
- Is it faithful to the frozen plan's text and intent (public-only scoring, the hidden partition, fail-closed, missing
  mass bounded and never dropped, no pass by exclusion)?
- Is there a more conservative reading the plan's text supports equally well? If so, give it.
- For A3 especially: could any item let the replay gate (plan 6.2, the single point of failure) pass by exclusion, or
  let a hidden value reach the scorer?
- Does any item change a frozen candidate, threshold, horizon, cap or the frozen roster? It must not.

**Verdict format.** For each of A3 items 1-6 and its disclosure, and A4 items 1-10: AGREE, or DISAGREE with a
verbatim replacement text in a quote block (your text is applied verbatim if adopted, so write it as amendment text).
Then any blocking point outside the items, and non-blocking notes. End with one line per draft: `A3: AGREE` or
`A3: DISAGREE (items ...)`, same for A4.

**Limits.** Read-only: no code or note edits except your output file, no games, no commits. Small diagnostics on the
Linux box are allowed, at most 2 cores, using the project venv `~/.cache/jdvenvs/py-rust023`. Do not compute or print
any Phase 2 score or rule effect, and no per-rule exposure beyond what `phase2_roster.md` states. List what you read
beyond the files above in a "Files read" section.

**Output.** Write your verdict to the path in your task message. Reply with the two final verdict lines.
