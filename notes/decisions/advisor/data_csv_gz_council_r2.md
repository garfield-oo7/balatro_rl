# data CSV gzip plan, council round 2 (24 Nov 2026), on plan v3

Sol (gpt-6.2-sol, high): DISAGREE. Blocking: R2S1 the guard misses indirect readers (shop20_facts.py:132 exists()+
open in a helper; round29_check.py:831 hashes ROOT / p from a list); R2S2 conversion preflight (source == HEAD blob,
pre-existing gz destinations, atomic inventory, stage only inventoried pairs, roll back from inventory); R2S3 a failed
overwrite exposed the old gzip in the draft, csv_files collapsed pairs (both reproduced); R2S4 status.showUntrackedFiles
=no hides ignored files: use --untracked-files=all --ignored=traditional, test -L .venvs, keep owner approval unless
the owner grants it. Non-blocking: R2S5 frozen notes/ scripts OK with commits and outside inputs listed (round28 needs
retained runs/ and refs); R2S6 record the Round 32 close-out SHA, one conversion commit on both branches.

Opus (claude-opus-5-5, high): DISAGREE on one item. Blocking: R2O1 a per-line call guard misses a path set on one line
and checked on the next (shop20_board_facts.py:182-183) and has no writer pattern; fix: guard on string literals in
scripts/, tests/ and non-frozen notes/ logs/ executables, exempt raw_files lines and an audited allowlist. Frozen
evidence acceptable if the list is mechanical, pinned by blob id, and everything else is scanned. Non-blocking: R2O2
._*.csv AppleDouble difference in globs; R2O3 temp name blinds.csv.gz.tmp matches blinds.csv* globs; R2O4 csv_files
pairs; R2O5 no git add -A; R2O6 worktree rule details (test -L, rev-parse HEAD, git fetch, thread settled, quote the
owner); R2O7 frozen list count mechanical, add logs/shop01_readouts.py via shop01_lanes.sh / shop01b_lanes.sh; R2O8
open_text has no positional mode, UTF-8 vs locale.

Response: plan v4 section 10; helpers fixed test-first (pair refused before mutation, injected rename failure, csv_files
pair, dot-prefixed temp names): tests/test_data_csv_gz.py 17 tests.
