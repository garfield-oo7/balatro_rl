# Round 32 plan council brief (round 1, both seats)

Review `notes/decisions/rust_port/round32_plan.md` (DRAFT v1) before it is frozen. Repository root
`/home/lostcase/.t3/worktrees/balatro_rl/round32` (branch `round32`). AGENTS.md "Autonomy": the council passes when
both seats (Sol: gpt-6.2-sol xhigh; Opus: claude-opus-5-5 high) AGREE with no open blocking objection, at most 3
rounds; after that the more conservative option is taken and logged.

Background:
- **The lever and its 12-item text are settled** by the three-round lever council: `round32/lever_decision.md`. Do not
  reopen the facts-pass lever, the sample, the 0.363 floor, the caps, or item 9's status wording. The plan must carry
  every item; where the plan and the decision differ, the decision binds.
- Phase 0 facts: `round32/facts/phase0_code.md` (capture hooks, engine reads, hashes, clone, masks, admission,
  identity tooling, Round 24 estimator, sizes, build outline) and `round32/facts/phase0_data.md` with
  `phase0_joins.py` / `phase0_joins.out` (sample list, per-cell ceilings, shop action counts, the mask check from data,
  the identity list, decision counts, the D6 bounds by first-action ante, timing). Probes `round32/facts/ao_bare.py`
  (AO v1 on a bare `Game`) and `round32/facts/rr_intermediate.py` (RR78 post-reroll shelves).
- Lists: `round32/lists/sample.tsv` (sha256 42037e3a...), `round32/lists/identity30.tsv` (sha256 ae6d7371...).
- Lever council notes: `advisor/round32_lever_{sol,opus}_r{1,2,3}.md`.

Questions:
1. Is the plan complete, unambiguous and checkable before any Round 32 game is played: the capture (section 3), the
   candidate rules and the qualifying-decision walk (section 4), identity (section 5), Phase 2's arms, policy, credit,
   draws and sampling (section 6), the gates and statuses (section 7), costs and disk (section 8), stops (section 9)?
2. Does it carry every lever-decision item (1-12) faithfully, including item 4's decision-state artifact and
   public / hidden separation, item 5's three identity parts, item 6's freeze of triggers and first-action rules before
   Phase 1 data, item 8's controls and same-blind credit with the per-target AUC, item 9's formulas and status text,
   item 10's order and caps, item 11's stops?
3. The plan's own questions (section 12): Q1 two windows per class; Q2 the qualifying-decision definition with RR78
   post-reroll shelves as decision points; Q3 unopened pack contents drawn by the analysis RNG; Q4 P32 and S32, the
   draw rule, the 600 + 600 split, winner coverage; Q5 the hidden fields; Q6 the K1-K13 rule texts and lists; Q7 the
   rest-of-visit construction. For each, AGREE or give replacement text.
4. Anything that would make Phase 1 counts or Phase 2 estimates invalid or uninterpretable: information leaks into
   triggers or scorer inputs (outcome-conditioned or hidden fields), rules that are zero by construction, an arm
   asymmetry, a credit path that can count a blind twice, a coverage gap that would read as zero exposure.
5. Verify at least two factual premises the plan relies on, in the code or the archive (for example: the trace covers
   RR78, R and AO helper steps, `scripts/rust_scripted_shop.py:1801-1805, 2064-2065, 2137-2138`; RedeemVoucher legal
   and never chosen, G3; targeted Tarots have no shop-phase table entries, `scripts/compat_env.py:309-321`; the
   6,416 intermediate RR78 shelves; the D6 bounds; the Round 24 sanitizer at `scripts/round24_clear.py:46-53`).

**AGREE** means you would freeze the plan as written. **DISAGREE** only for an objection you consider blocking, with
exact replacement text. List should-fix items separately; they are not blocking.

Limits: read-only; no code edits, no commits, no games or training; small diagnostics only (at most 2 cores,
`nice -n 10`). The archive is at `/home/lostcase/personal_projects/balatro_rl/archive/round29/out` (Round 24 snapshots
in `archive/round24/`). Scratch under `/tmp/round32_plan_<seat>/`.

Output (absolute path under the root above):
- Sol: `notes/decisions/rust_port/advisor/round32_plan_sol_r1.md`
- Opus: `notes/decisions/rust_port/advisor/round32_plan_opus_r1.md`

First line exactly `AGREE` or `DISAGREE`. Then blocking items with replacement text, then should-fix items, then your
answer to Q1-Q7, then the premises you verified. End with one line starting `RECOMMENDATION:`.
