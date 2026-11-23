# Round 31 Stage F: F3(a-b) brief (source inspection, live predicates, the 415 count)

Repository: `/home/lostcase/.t3/worktrees/balatro_rl/round31-notes` (branch round31, head at or after c236e8c12).
Read first: `notes/decisions/rust_port/round31_plan.md` (FROZEN v3) sections 2 (LD, the bound U) and 3 item F3;
`notes/decisions/rust_port/round31/amendment_A1.md`; `notes/decisions/rust_port/round31/build_report.md` (the F3
rows of the test table, open points 6, 12 and 14); `notes/decisions/rust_port/round31/facts/plan_facts_code.md`.

## Goal

Do the F3(a-b) part of Stage F, which the build left open (build report open point 6):

1. **Source inspection per named class.** For each class F3(a-b) names (Misprint, Bloodstone, Space Joker with a
   same-hand level-up, Lucky card mult and money, Lucky Cat, Business Card, Reserved Parking, Bull and Bootstraps with
   each money roll, Oops! All 6s, 8 Ball, Glass in hand, Acrobat, Dusk, The Tooth, The Ox, Matador outside The Hook,
   retriggers by Red seal / Hack / Sock and Buskin / Mime, Blueprint or Brainstorm copying a chance joker), decide from
   the code whether (a) the honest route preserves the class's relevant scoring inputs and (b) the high edits
   (`rust_score.py` `Scorer._high_pair`, `_play`, `_apply_high`; `ld_rule.py`'s bound code) bound every effect on the
   same hand's total, interactions included. Cite file:line for each claim: the engine's scoring code for that
   joker or card (find where it lives: `native/`, the jackdaw Rust sources, or the Python scorer), and the high
   edit that bounds it. Say PASS or EXCLUDE per class, with the reason. A class whose bound you cannot establish from
   the source is EXCLUDE. Note where the build's forced-roll fixtures (`tests/test_round31.py`
   `test_f3_ab_high_bound_covers_forced_roll_outcomes`, `test_f3_ab_money_effects_reach_the_actual_play_and_stay_under_u`)
   already cover a class and where they are weak (open point 14: static classes, The Tooth / The Ox without Bull, the
   Matador fixture never triggers The Club's debuff).
2. **The exact live predicates.** List the predicates the live code uses to decide supported / static / high /
   excluded / Hook / hidden for a candidate (from `ld_rule.py`: `CHANCE_JOKERS`, roll-joker sets, `EXCLUDED_JOKERS`,
   the route choice), verbatim with file:line, and check they match the classes in item 1. Flag any named class the
   predicates do not route to the high board, and any board the predicates call static that can still roll.
3. **The one-third count.** If any class is EXCLUDE, count the union of terminal trigger candidates it would exclude
   among the 1,245 trigger games (`round31/lists/`, the Round 29 archive at
   `/home/lostcase/personal_projects/balatro_rl/archive/round29/out`, `round31/facts/exposure.py` and
   `candidate_rows.json` show how the earlier counts were made). Count each unobserved decision state as possibly
   excluded unless archive evidence rules the class out. Report the upper count against the limit 415. Record The Hook
   separately as a planned exclusion (12 Hook triggers per the build's sweep). If no class is EXCLUDE, still report
   the Hook count and say the union is empty.

## Limits

Read-only for code: do not edit scripts, tests, lists or pins, and do not commit. Small diagnostics only: at most 2
cores, `nice -n 10`, Python `.venvs/py-rust023/bin/python` from `/home/lostcase/personal_projects/balatro_rl`
(cd to the worktree; scripts import from `scripts/`). Play no games and run no LD action; engine probes on fixture
states are allowed. Do not touch the Mac (a Round 31 job is running there). Scratch files under
`/tmp/round31_f3ab/`.

## Output

Write `notes/decisions/rust_port/round31/facts/stageF_F3ab.md` (in the worktree above): a table of classes with
PASS/EXCLUDE, the source citations and reasoning; the live predicates verbatim; the count; and a short list of any
doubts. Prose in plain English, short sentences. First line: `F3(a-b): PASS` (no exclusions) or
`F3(a-b): EXCLUDE <classes>` or `F3(a-b): STOP` (union above 415). Reply with that first line, the count, and any
class you were unsure about.
