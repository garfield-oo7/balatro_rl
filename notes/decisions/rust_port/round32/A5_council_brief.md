# Council brief: amendment A5 (R's trial trades and Fortune Teller)

**Goal.** Decide whether frozen A3 v3 item 2's R-trial clause stands or is replaced, before the stage 1 map freezes
and before the replay gate runs. Read `notes/decisions/rust_port/round32/amendment_A5.md` (the draft, the facts, the
options and the default), then A3 v3 (`amendment_A3.md`, items 2 and 3), plan v4 sections 6.1-6.2
(`notes/decisions/rust_port/round32_plan.md`), `facts/phase2_build_facts.md` section 12 with
`facts/phase2/ft_clause_probe.py` and `.out`, `scripts/replacement_rule.py` (how R scores a trial board), and the
disclosure addendum item 4.

**Questions.** Is option B faithful to the plan's public-only scoring and fail-closed rules? Is the development
evidence enough to justify changing a frozen text before the gate runs, given that the trigger was seen in a gate
firing? Is there a more conservative reading than B that still lets the gate decide on merit? Would B let a hidden
value reach the scorer, or let the gate pass without being earned?

**Verdict.** AGREE (to the draft text), or DISAGREE with a verbatim replacement text, or "A3 stands". End with one line:
`A5: AGREE`, `A5: DISAGREE (replacement)`, or `A5: A3 STANDS`.

**Limits.** Read-only except your output file; no games; no commits; at most 2 cores of small diagnostics on Round 24
development states only. Do not open any Phase 1 production record, smoke record, fixture or `rr78_replay20.tsv`
firing record, and do not look for Fortune Teller, Satellite or The Fool in any other replay firing.
