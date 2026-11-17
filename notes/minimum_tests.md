# Minimum test list (owner, 14 Nov 2026; AGENTS.md "Tests: the minimum, then run")

The standing checks every pass runs before a training run or a panel. Keep it short; add a line only for a failure
that really happened, with the date and the incident.

1. **Unit tests of the files the pass changed**, on the Mac, once at the final code.
2. **One short smoke of the real job** (a few minutes: the training lane at a small budget, or a panel on about 10
   non-panel deals), once at the final code. It must show the run starts, saves, passes its gates and records the
   expected provenance (model, observation version, module).
3. **Start models and module pinned:** the start models' sha256 and the module hash match their pins.
4. **Panel validity** after the panel: 300 deals per cell once each, no masked actions taken, no dead ends, no
   truncation, identity as pinned.

Run more only when the pass changes something these do not cover (for example `native/` or the observation code: then
the golden-record check), and say why.
