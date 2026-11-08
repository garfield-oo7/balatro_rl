# Council review, Stage 0 round 1: spike and freeze of the jackdaw Rust port (balatro_rl)

You are one of two independent reviewers (the other is a different model, working in parallel with the same brief).
Stage 0 passes only when both of you say AGREE with no open objection. Be concrete: every objection cites file:line,
an output file, or a command you ran. Up to three rounds; what is still disputed after round 3 goes to the owner.

## Context

balatro_rl trains a MaskablePPO agent to win Balatro (Red Deck, White Stake) in the `jackdaw` simulator. The owner
decided (8 Nov 2026) to port from jackdaw 42404f6 (Python engine) to Rust jackdaw 0.2.3 **one to one**: every behaviour
(wrappers, scripts, shop C and its valuation incl. stage 2 / `BoardSequence` and C3, the lookahead, observation and
action layouts, reward, evaluation, tests) keeps 42404f6's answer on the same state, proven by parity. The only allowed
differences: named Rust game-rule fixes (each with source line and a minimal reproducer) and Aura's choosable target.
Any unexplained mismatch at a gate blocks it and becomes a specific owner question. The plan was frozen by this council
on 9 Nov 2026: `notes/decisions/advisor/jackdaw_rust_upgrade_plan.md` (v4 + erratum, sha256
3ea36fa83ae548e356ce27417a3aac98728abca723123f73f5d264307504d1be). **Stage 0** (section 2, row 0; section 3) is a spike: ten
items (i)-(x) proving that an exact route exists for each case, measured as prototypes. Its gate: "one table case x
route: exact yes/no, cost; every case exact by some route, or an owner question; both reviewers pass." Stage 0 results
are prototypes; later stages pass only through their own tests.

## Read (repo root `/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade`, branch `jackdaw-rust-upgrade`)

- **The stage report:** `notes/decisions/rust_port/stage0.md` (status table, case x route table, per-item sections,
  rule-fix candidates, the open frozen-count class, proposed compatibility edit (e), predicted owner questions).
- Item reports and code under `notes/decisions/rust_port/stage0/`: `field_audit.md` and `conv_classes/report.md`
  (converter); `i/` (bounds); `ii/report.md` (NOPEEK); `iii/` (`_passives`, shop boards); `iv/` (swap route);
  `deckvalue/` (C3 route, if present when you start; else read `stage0.md`'s (iv) `deck_value` section); `v/` (refill);
  `vi/report.md` (action tables); `vii/report.md` (divergence); `viii/` (won); `ix/` (costs); `x/report.md`
  (`BoardSequence`). Shared code: `convert.py`, `board.py`, walk tools `walk_py.py`, `walk_rs.py`, `walk_batch.sh`;
  tapes `walks/tapes/` (`walks/README.md` says how to regenerate).
- Decision log: `notes/decisions/jackdaw_rust_upgrade_campaign.tsv` (rows from 2026-11-08T16:43Z on are this stage).
- The plan (frozen) and its council history: `notes/decisions/advisor/council_*`.
- Python side: frozen checkout `~/.t3/worktrees/balatro_rl/pre-rust-port` (tag `pre-rust-port` = main 38087c5), venv
  `~/.cache/jdvenvs/py-42404f6/bin/python`. Rust side: `~/.cache/jdvenvs/py-rust023/bin/python` (official 0.2.3 wheel).
  Upstream source read-only: `git -C ~/personal_projects/jackdaw-balatro show upstream/dev:<path>` (never switch, commit
  to or modify that checkout).

Several item reports were written by Opus 5.5 helpers and saved by the coordinator; the coordinator spot-checked the
headline numbers against the committed outputs (TSV row "Spot-checked helper headline numbers"). Large dumps live in
`/tmp/jru/` and regenerate from the tapes; rerunning any script is welcome within the limits below.

## Questions

1. **Gate.** Does Stage 0 meet its gate: is every case in the plan's Stage 0 row ((i)-(x)) covered, and is each either
   exact by a stated route (with evidence) or recorded as an owner question? List any case the plan names that is
   missing, not exact, or exact only by an argument you do not accept. Check the case x route table against the items.
2. **Rule fixes.** Are the rule-fix candidates correctly named, each with Rust source line, 42404f6 line and a minimal
   reproducer: Bull/Bootstraps `dollar_buffer` (pre-named in the plan; gates in (i), (iii), (x)), G22 `8ball`, G203
   round-eval sells, G206 idle swaps, and the transfer-step classes (G09, G12, G38, G39, G41, G50, G57, G182, G205, G40)?
   Is any listed difference not actually a rule fix (i.e. a project-side difference that must be rebuilt)?
3. **Compatibility edit (e).** Do you accept adding edit (e) to section 4's compatibility measures (CompatGymEnv keeps
   42404f6's round-eval legality: no SellJoker/SellConsumable at round eval), as edit (b) keeps 42404f6's idle legality?
   Alternative: admit G203 (round-eval UseConsumable indices shift). Say which, and why.
4. **Routes.** Are the routes sound and faithful to the plan's section 3 (no live RNG value copied into independent or
   sequence boards; frozen fields reproduced; nothing approximate): the bounds low/high edits incl. the per-joker `odds`
   edits and the `lucky_money` stream edit (and the stated "roll exactly 0.0" caveat); the pad, swap and swap+low routes;
   the `debug_add` refill class rule; `BoardSequence`'s undo list; the converter mappings and its need for tape history?
5. **Open items.** Are the honest gaps acceptable as Stage 2/3 test obligations rather than Stage 0 blockers: (x)'s
   untested cases (Vampire, Midas Mask, Strength; Cloud 9 with a shattered 9; joker destruction; Satellite; 8 Ball;
   Cavendish extinction; DNA); (vii)'s narrow scope; Oops x2 with Lucky; Stage 1's coverage list in (vi); the frozen-count
   class and its predicted owner question for C3? Which, if any, must be closed before Stage 0 passes?
6. **Verdict:** AGREE (Stage 0 passes), AGREE WITH CHANGES (exact changes; you agree once made), or OBJECT (blocking
   objections). Separate blocking items from refinements later stages can settle under their own gates.

## Limits

Read-only: do not edit any repo file except your output file; do not commit. Small diagnostics only, at most 1 core
(`taskset -c 6` or 7), check `uptime` first (other projects load this box). Never use game seeds 100000-100299 (panel)
or 200000-200029 (pilot). No training, no panels, no `reevaluate.py`, no `scripted_shop.py --record`, nothing under
`data/`. Do not file anything upstream. If your harness refuses to write the output file, put the full review in your
final reply instead.

## Output

Write your review to OUTPUT_PATH (sections: Verdict; Objections (numbered, each with evidence and the exact change you
want; mark each BLOCKING or REFINEMENT); Answers to questions 1-5; What you verified). Reply with the verdict and the
numbered objections in under 40 lines.
