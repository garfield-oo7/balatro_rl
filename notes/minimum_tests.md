# Minimum test list (owner, 14 Nov 2026; AGENTS.md "Tests: the minimum, then run")

The standing checks every pass runs before a training run or a panel. Keep it short; add a line only for a failure
that really happened, with the date and the incident.

1. **Tests of the changed paths**, once at the final code, with the platform-dependent checks on the machine that
   will play. While fixing, run only the tests of the files you changed.
2. **One short smoke per changed launch path** (a few minutes: the training lane at a small budget, or a panel on about
   10 non-panel deals), once at the final code. It must show the run starts, saves, passes its gates and records the
   expected provenance (model, observation version, module). Receipt reuse: AGENTS.md "Tests and reviews".
3. **Start models and module pinned:** the start models' sha256 and the module hash match their pins.
4. **Panel validity** after the panel: 300 deals per cell once each, no masked actions taken, no dead ends, no
   truncation, identity as pinned.
5. **Joker reorder kept** (owner, 22 Nov 2026; AGENTS.md "Joker reorder: never drop it"): `tests/test_ao_rule.py`
   passes, and `scripts/ao_check.py OUT` passes on every panel output of a current arm before it is recorded. `finalize_panel.py`
   runs the same check. Incident: an audit found nothing forced a new arm or route to keep AO, worth +0.31 blinds
   per game.
6. **Preflight passes** before every training or evaluation launch: `scripts/preflight.py EXPECT.json` on the machine
   that will play (campaign protocol step 3), and `tests/test_preflight.py` passes when the script changes.
   Incidents (ops audit, 26 Nov 2026): job copies without the training `manifest.json` (Round 31, 23 Nov; Round 32,
   24 Nov) or without the plan's notes (Round 32, 24 Nov); the shop26 C1 evaluation on a training venv (24 Nov); the
   Mac's host name drifting from the receipt (Round 32, 25 Nov).

Run more only when the pass changes something these do not cover (for example `native/` or the observation code: then
the golden-record check), and say why.
