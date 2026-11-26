# Ops rules: Sol r1 findings and what changed (26 Nov 2026)

Review: `ops_rules_sol_r1.md` (DISAGREE, 7 blocking, 1 non-blocking). Fixes in the commit after d5797e958.

| # | Finding | Disposition |
|---|---|---|
| 1 | Preflight passes with only `job` | Fixed. Every key is required except `resume` and `mac_power`; a missing key exits 2 (`missing keys`). `kind` ("training" / "evaluation") replaces the optional `evaluation` flag. Stages with no models or notes write empty lists. Tests: only-job expectation, omitted `models`, omitted host, bad `kind`. |
| 2 | Malformed manifest, unpinned model, absolute note, provenance only printed | Fixed. The training manifest must parse as a JSON object; every model needs a pin; notes must be relative paths inside the job copy; `engine_wheel_sha256` (required) must equal provenance's `wheel_sha256` for both kinds, and evaluation still needs py-rust023 + official True. Binding the *loaded* native module goes through its file pin in `pins`; the launchers' own module checks stay (preflight does not import jackdaw's module). |
| 3 | Output and machine claim | Output fixed: fresh means absent or an empty folder; `resume: true` needs the folder's `manifest.json` (the launcher's manifest check then binds the job identity, as `rust_shop_panel.py` and the round dispatchers already refuse a mismatched manifest). Claim: kept as a log rule, not a preflight check, since the claim lives in the campaign log, not on the playing machine. Protocol step 3 now defines it: the owning coordinator writes a `claim` row, committed and pushed before launch; before claiming, pull and check for an open claim (no later `release`) and no running project job; `release` row at job end. |
| 4 | Recovery routes fail preflight | Fixed. Host drift: a logged amendment writes the fresh write-once record (the one the launcher uses) and points `host_from` at it (test: drift then fresh record passes). Battery: `mac_power` is `"ac"` or `"owner:<ts of the owner's row>"`, required on macOS; missing on a Mac fails (tests: owner permission passes, missing fails). |
| 5 | Step 7 unlinks before owner approval; `finalized.json` | Fixed. Step 7 is now ordered: retention.md path list, owner approval, finalize at source on approved paths only (writes `finalized.json`, syncs before unlink), transfer gz + `manifest.json` + `finalized.json` + sha256 list, then archive and remove. A format the finalizer does not take keeps its plain files until the plan names a verified route. AGENTS.md storage bullet says "after the owner approves the path list". |
| 6 | Housekeeping can lose a last copy; H9 whole folders | Fixed. "How to approve" now: re-hash, gzip_verified, fsync gz + folder + done-list row before unlink (finalize_panel's order); files with no listed second copy (all H6, 26 H8) keep the plain file until the `.gz` is on the Mac and checked there; H9 removes only the manifest's files, then empty folders; unlisted files stay. |
| 7 | systemd on the Mac; legacy no-AO eval example | Fixed. Step 3: Linux systemd unit, Mac `nohup caffeinate -i` with an exit file (round32 p2_launch_runbook), same preflight and finish wake. Evaluation goes on the frozen plan's route with AO/AO2; run10's queue is the pattern only, its A/C arms legacy. |
| 8 | Trial boundary, time rows | Fixed. Trial passes: Round 33 Step 1 and the next pass. Preflight is a standing check, not on trial. Added `launch-result` and `job-end` time rows. |

## Sol r2 findings and what changed

Review: `ops_rules_sol_r2.md` (DISAGREE: r1 #2 open on package pins; 3 new blocking, 1 non-blocking).

| # | Finding | Disposition |
|---|---|---|
| r1-2 | Package versions not compared | Fixed. Required `packages` {distribution: version} ("python" = interpreter version), read in the target interpreter with `importlib.metadata` (as `shop26_stage_b.dep_versions`). Test: torch pinned 2.14.1, found 2.15.0 fails. Real Linux run caught python 3.13.0 vs 3.13.16. |
| 1 | Output rules vs launchers | Fixed. Fresh means absent (an empty folder fails, matching the trainer's exclusive mkdir). `resume` now names the launcher's receipt inside the output (`manifest.json`, `binding.json`); the launcher keeps the identity comparison. Tests: file, empty folder, used folder fail fresh; `binding.json` resume passes, `manifest.json` resume on a binding-only folder fails. |
| 2 | Removal trusts historical lists | Fixed. Step 7: compress at source keeping plain (`gzip_verified`), transfer gz + manifest + sha256 list and verify on arrival, owner approval, then `finalize_panel.py` (reuses the gz, removes plain). Housekeeping: every unit re-hashes the actual Mac copy on the day (or copies and checks one) before the done-list row and the unlink. AGENTS.md "Second copies" now says re-hash the other copy on the day. |
| 3 | Claim left open after a refused launch | Fixed. Release row also when a refused or cancelled launch is confirmed to have started nothing. |
| 4 | Linux fallback expectation | Fixed. A plan with a qualified Linux fallback freezes one expectation file per machine beside its pinned launch command. |

## Sol r3 findings and fixes (round 3 of 3): acceptance proposed, pending the owner

Review: `ops_rules_sol_r3.md` (DISAGREE: 3 blocking, 1 non-blocking; r1-2, r2-3, r2-4 RESOLVED). All three blockers
look mechanical. The round-3 rule this diff adds (a mechanical fix accepted by its named probe) is not in force yet:
it is in this unmerged diff, and rule changes are the owner's. The rule on `main` says "at most 3 rounds, then the
owner", so acceptance goes to the owner. Each fix and its probe:

| # | Finding | Fix | Probe and result |
|---|---|---|---|
| 1 | AGENTS.md close-out order contradicts step 7 | AGENTS.md "Close-out storage step" now points to step 7's ordered procedure and lists it in that order (inventory first). | `grep -n "Close-out storage step" -A2 AGENTS.md`: inventory, compress, verified copy, approval, finalize, archive. PASS |
| 2 | Finalizer can unlink a file outside the approved inventory | Step 7.5: before `finalize_panel.py`, list the files it would take (`results.json`, `ckpt/*.jsonl`) and compare path and sha256 with the approved inventory and the verified copies; any difference holds the folder. | Trace with an extra `ckpt/extra.jsonl`: the comparison finds a path not in the inventory, the folder is held, the finalizer does not run. PASS (procedure) |
| 3 | Empty `packages` skips the version check | Preflight requires `packages` to pin at least python, torch, numpy, stable-baselines3, sb3-contrib, gymnasium; the launch recipe lists package versions. | `test_bad_expectation_file_exits_2[change6]` (`{}`) and `[change7]` (torch only) exit 2; 31 preflight tests pass. PASS |
| 4 (non-blocking) | Recovery keeps the fresh expectation | Step 5: the crash amendment names the resume expectation (`resume` = the launcher's receipt). | Read. PASS |

Acceptance: proposed 26 Nov 2026 by the ops-rules build thread, pending the owner (finding 2's probe is a
procedure trace, not a runnable test). Real preflight at the final code on Linux: PASS 8/8 with the six package pins.
Training venvs report a wheel sha256 (py-rust023-scoreapi 134947b8..., py-rust023-local c883f1ab...), so the
required `engine_wheel_sha256` can be met there. Not yet run on the Mac (its python3, real pmset). Related suites: `tests/test_ao_rule.py`,
`tests/test_shop10_check.py`, `tests/test_preflight.py`: 118 passed.
