# Round 30 DC plan council, round 1: brief (same text to both seats)

You are one seat of a two-seat plan council (Sol: GPT-6.2-Sol; Opus: Claude Opus 5.5) for the balatro_rl project, an
RL agent for Balatro (Red Deck, White Stake). The council passes when both seats AGREE with no open blocking objection.
You did not write the plan. Review it independently and adversarially.

## Repository and limits
- Read from the worktree `/home/lostcase/.t3/worktrees/balatro_rl/round30-notes` (branch `round30`). Archived game
  records are under `/home/lostcase/personal_projects/balatro_rl/archive/round29/out/`.
- Read-only: no code or note edits other than your one output file, no games, no training, no git commits. Small
  diagnostics (Python reading the files below) are fine, at most 2 cores. Python: `~/.cache/jdvenvs/py-rust023/bin/python`.
- Write your review to `notes/decisions/rust_port/advisor/round30_plan_<seat>_r1.md` (seat = `sol` or `opus`) in that
  worktree. Plain language, short sentences.

## The question
Is the draft plan `notes/decisions/rust_port/round30_plan.md` (v1, sha256 8f50f7a3...) ready to freeze, so that its
smoke, Stage A and Stage B produce an honest, correctly powered answer to "does DC raise the win rate of the three
fixed shop13c copies under LHF2RR78AOa4"? Say AGREE (freeze as is, or with the should-fix items you list) or DISAGREE
(with numbered blocking items, each with the exact text or rule you want instead).

## Read these (in this order)
1. `notes/decisions/rust_port/round30_plan.md` (the draft).
2. `notes/decisions/rust_port/round30/facts_plan.md` (frozen Stage F plan; section 4 is the go-forward rule, the Stage
   A defaults and the carried requirements the draft must meet; section 2 F2 items 6-8 are build items).
3. `notes/decisions/rust_port/round30/facts/trackD.md` and `trackD.json`, `f4.json`, `f4_games.tsv` (Track D
   results: F1 voucher lists, F2 probe, F4 headroom). Recompute the F4 gate value (+0.3956 points), the 533 / 51 counts
   and the per-copy reroll predictions 13 / 13 / 25 from `f4_games.tsv` and `f4.json` (no separate Sol result round was
   held for Stage F; this council is where those numbers get an independent check).
4. `notes/decisions/rust_port/round30/power_check.md` (+ `power_check.py`, `power_check.out`): the power sketch that
   the sizing in plan section 7.6 relies on. Check its assumptions, especially scenario M (Round 29's diverged-game
   flip rate as a proxy for how a $10 purchase moves later play).
5. `notes/decisions/rust_port/advisor/round30_lever_opus_r2.md` "Ruling on honesty" (five conditions).
6. `notes/decisions/rust_port/round29_plan.md` sections 5-12 (the template the draft follows; Round 29 passed its
   council with these rules).
7. Code the plan relies on (read as needed): `scripts/rust_scripted_shop.py` (ARMS around :99-135, the AOV voucher
   step around :1600-1640 and :1860-1935, the Round 29 admission around :395-460), `scripts/voucher_rule.py`,
   `native/crates/balatro_native/src/table.rs:33-34, 144-146`, `data/round29_lhf_980000/README.md`.

## Points to judge in particular
- Validity of the design: purchase-qualified pairs from the control's record (5.1), prefix identity up to the
  purchase (5.3), the zero fill (5.4), the Stage B screen on the F1 list and its check (8.3), the weights (8.5).
- Whether Stage A on spent deals with the archived control is sound (7.2-7.3), and whether its stop rules (7.5) and
  the sizing rule and regions (7.6) follow the frozen defaults or depart from them with reasons.
- Whether the verdict rule (8.6) and routes (8.8) are right for a win-rate primary with a blinds harm guard.
- The honesty conditions: are all five met by the plan as written?
- The council questions in section 14 (Q1-Q5): answer each.
- Anything the plan misses that would make a smoke, Stage A or Stage B result wrong.

## Output format
1. Verdict line: `AGREE` or `DISAGREE`.
2. Numbered blocking items (only for DISAGREE), each with the replacement text or rule.
3. Should-fix items (non-blocking).
4. Answers to Q1-Q5.
5. Recomputed numbers (F4 gate, counts, predictions) and anything you could not check.
