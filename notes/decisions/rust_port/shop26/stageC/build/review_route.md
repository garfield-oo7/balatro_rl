# shop26 Stage C build: route after code review round 3 (25 Nov 2026, about 04:05 SGT)

Code reviews by a fresh Sol (gpt-6.2-sol, high, normal speed): r1 5 blocking, r2 5 blocking, r3 6 blocking
(`advisor/shop26_stageC_code_review_sol_r{1,2,3}.md`). AGENTS.md "Autonomy" allows at most 3 rounds; after that the
more conservative option is taken and logged. Here that is: **fix all six r3 blocking findings** (none is waived and
nothing launches around them), with this acceptance route declared before the fixes (precedent:
`round32/process_note_review_rounds.md`):

1. Each r3 blocking finding gets a named regression test that reproduces Sol r3's own probe (the scenario in its
   finding) and fails before the fix.
2. Acceptance = those named tests green, the whole Stage C suite green (`tests/test_shop26c_*.py tests/test_ao_rule.py`),
   and Sol r3's reproductions rerun by the fixer with the refusal or correct result shown. No fourth review round.
3. The Mac steps (module build, clean-clone tests, T6 golden with each module asserted by sha256) run at the fixed head.
4. If a fix would need a change to the frozen plan, it stops and goes to the Sol + Opus council as an amendment.

Finding 1 (Mac golden compared a module with itself: `python -I` dropped `PYTHONPATH`, and the script printed DONE
after a failed `cmp`) is in the build thread's own `mac_build.sh` and is fixed by the build thread; findings 2-6 go to
a fresh Opus 5.5 high fix worker.
