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
5. **Joker order: no scripted reorder in new arms** (owner, 16 Dec 2026; AGENTS.md "Joker order: the network learns
   it"): new arms, baselines and evaluation routes run with no scripted reorder; the network orders the jokers itself.
   `tests/test_ao_rule.py` passes, and `scripts/ao_check.py OUT` passes on every panel output before it is recorded:
   a V3AO1 output (or any older AO arm's) must show AO ran, and a V3 output must show none (no AO firing, no scripted
   swap). `finalize_panel.py` runs the same check. History: from 22 Nov to 16 Dec 2026 the rule was the opposite
   ("Joker reorder: never drop it"), after an audit found nothing forced a new arm or route to keep AO, worth +0.31
   blinds per game; results trained or evaluated with AO keep that check.

6. **Per-game CSVs gzipped** (owner, 24 Nov 2026; `notes/decisions/data_csv_gz/`): from the Round 33 conversion on,
   `scripts/gzip_data_csv.py check` passes and `tests/test_data_csv_gz.py` passes, before a panel is recorded and
   after it. Incident: post-record scripts left 63 cells with `blinds.csv.gz` beside plain streams, so readers had to
   special-case one file; a stray plain twin now makes the readers refuse the cell.

Run more only when the pass changes something these do not cover (for example `native/` or the observation code: then
the golden-record check), and say why.
