# Council brief: amendment A9 (outside credit for direct-pilot eligibility)

**Read:**
- `notes/decisions/rust_port/round32/amendment_A9.md` (v1 draft, 1 item).
- The Sol stage 2b review r2 that raised it, `notes/decisions/advisor/round32_p2s2b_code_review_sol_r2.md`. Read its
  "AMENDMENT NEEDED" paragraph.
- The probe `pilot_refusal_flip` in `notes/decisions/rust_port/round32/facts/p2s2b_cr_sol2/probes.py`, with its output
  `pilot_refusal_flip.txt`.
- A8 v2 (items 1 and 3) and A7 item 12, in the same folder.
- Plan v4 section 7: the direct-pilot sentence, and lever decision items 9 and 12.

**Questions:**
1. Is the item faithful to the frozen intent?
2. Is there a more conservative reading the text supports equally well? One example is excluding the coverage-case
   cells' E_max from the plausibility answer as well.
3. Can the item change a status?

**Verdict per item:** AGREE, or DISAGREE with replacement text, quoted verbatim. End with `A9: AGREE` or
`A9: DISAGREE (items ...)`.

**Limits:**
- Read-only except your output file. No games and no commits.
- At most 2 cores, and synthetic data only. You may run the probe with
  `~/.cache/jdvenvs/py-rust023/bin/python`.
- Never open `runs/round32_phase1/` or `runs/round32_phase2/`.
- Do not use `/tmp`. Use `jobs/` for scratch files.

**Output:** `notes/decisions/advisor/round32_A9_<seat>_r1.md`.
