# Round 32 Phase 2 stage 1: gate r3 fix route, Opus seat (25 Nov 2026)

Brief: `notes/decisions/rust_port/round32/gate_r3_route_brief.md`. Read-only review at `59cccd857`. I ran no games and
no tests and made no commits.

Read for this ruling:
- Sol r3: `notes/decisions/advisor/round32_p2s1_code_review_sol_r3.md`
- the probes: `facts/p2s1_cr_sol3/probe.py` and `probe.out`
- the gate's claim code: `scripts/round32_replay_gate.py:956-1086`
- the r1, r2 and r3 gate tests
- `process_note_review_rounds.md`

## Q1: option (b)

### Facts that decide it

1. **The current key depends on the path.** `_claim` keys a claim on `input_snapshot`. The snapshot hashes each
   game's whole ledger row, including the absolute line path. That is the only reason why same-content synthetic OUTs
   in different temporary folders get different claims today (`round32_replay_gate.py:960-972, 1012-1016`).
2. **The registry is persistent and real.** Every r1 and r2 test and every probe that reaches `_claim` writes to the
   production registry in the git common directory. No r1 or r2 test replaces `_claims_root`. The registry holds 340 `inputs/` entries
   today.
3. **Synthetic claims use the production key.** `R1._freeze_log` writes `git rev-parse HEAD` as `gate_head`
   (`R1._head`, `r1:178`). Synthetic
   claims made at the frozen commit therefore carry the same freeze fields as the production claim and differ only in
   content.
4. **The collision happens across runs too, not only within one run.** Under K5 all OUTs built from the same
   synthetic content share one claim at one HEAD. A scenario that is green on its first run after the fix is refused
   on the next run at the same commit, because the first run's claim persists. The coordinator's own re-check would be
   that next run. Sol's call 2 ("a fresh, unique scratch parent per suite run") no longer separates such OUTs once the
   path leaves the key.
5. **Which old tests collide.** I checked every route into `run` in r1 and r2:
   - The r1 gate tests and the r2 G6a/G6b claim tests (`r2:598-790`) run over empty OUTs. Empty OUTs keep the
     path-based key (call 1), so they do not collide.
   - The only r1 or r2 tests that reach `run` over nonempty content are the two the brief names, both through
     `_base_out` (`r2:840-842`).
   - `test_G6b_input_snapshot_digest...` never reaches `run`.
6. **Which probes collide.** Five probes build the same content, game (2, 900110) [GOOD], and reach `run`:
   - `copied_nonempty_out`
   - `copied_out_with_rebased_receipt_path`, which is missing from the brief's list. It calls `run(a, log_a)`
     uncaught on content that `copied_nonempty_out` has just published, so it goes RED with GateRefused.
   - `disappeared_verdict_after_rename`. Its first `run` catches only InterruptedError.
   - `transient_out_replacement`. It claims the one-game set.
   - `corrupt_receipt_can_be_restored`

   `stale_dependency_cache_moved` runs a subprocess over an empty OUT in a fresh `mkdtemp` folder. Its key, if it
   reaches `_claim` at all, depends on its own path, so it cannot collide.
7. **The probe file can run unchanged from outside.** `probe.py` has a `__main__` guard and a `PROBES` tuple, so a
   runner can import it without running anything. K0 (bound in the r3 test header) already says a caller may replace
   `gate._claims_root`. The r3 tests isolate their scenarios that way (`_registry`, `r3:160-164`).

### Why not (a)

The r2 half of (a) is right. The probe half adds a switch to production code: an environment variable that moves the
claim registry. `_claims_root`'s docstring promises a registry "outside any path the caller chooses". Sol's calls 2 and
4 pin the claim to one named git common directory on the Linux box. An environment override undoes that. Any shell
that sets it gets a fresh registry and a second binding verdict over the same inputs. That is the one-execution
property G6 exists to protect, opened by a knob. "The production launcher never sets it" is a promise about the
launcher, not a property of the gate. The probes do not need the knob, because K0 already gives the seam.
K0 is also a caller-chosen registry, but replacing an attribute needs code other than the frozen source-only launcher
to run. An environment variable changes what the frozen launcher itself does. The first is a test seam; the second
is a production switch.

(c) leaves G6a unfixable, so it is out.

### Ruling text (verbatim, for the fix brief)

> **Claim isolation for earlier tests and probes (gate r3 route, Q1).**
> 1. Every pre-r3 test scenario that reaches `gate.run` over a nonempty accepted OUT gets its own claim registry: a
>    fresh folder with a random suffix under that test's `tmp_path`, set by replacing `gate._claims_root` (K0) for
>    the runs of that scenario. Runs inside one scenario share it. Today this covers
>    `test_G6b_retry_binds_the_verified_input_snapshot` and `test_G6c_an_invalid_out_never_spends_the_claim` in
>    `tests/test_round32_p2_stage1_r2.py`. If any other pre-r3 test fails only because of this collision, the same
>    change applies to it, and the fix report names it. In the old test files, the diff changes registry setup only:
>    no assertion, case list, docstring claim or helper output changes.
> 2. The gate's production code gains no switch that moves the claim registry: no environment variable, argument or
>    file. `_claims_root()` stays the git-common-directory registry.
> 3. Sol's r3 probes are rerun unchanged through a separate runner,
>    `notes/decisions/rust_port/round32/facts/p2s1_cr_sol3/run_isolated.py`. The runner imports `probe.py` as a
>    module and calls each function in `PROBES` in order. For each call it replaces `gate._claims_root` with a
>    folder made by `tempfile.mkdtemp(prefix=f"claims-{name}-{uuid4().hex}-")` under the probe folder. It prints
>    GREEN or RED per probe in `probe.py`'s format and exits nonzero on any RED. It is run with
>    `.venvs/py-rust023/bin/python -B` and imports only the standard library before `probe`, so the gate loads in the
>    same order as in a direct `python -B probe.py` run. `probe.py`'s sha256 equals its
>    sha256 at `f5b3eea54` (its only commit), and the fix report records both hashes. `stale_dependency_cache_moved` runs in its own
>    subprocess and keeps its path-keyed empty-OUT claim. The runner does not reach into it.
> 4. Acceptance is the r1, r2 and r3 gate test files and the runner, all green at the fix commit, then the G6 tests of
>    the three files (`-k G6`) and the runner green once more at the same commit. The second run shows that no claim
>    persisted from the first run joins a later scenario. Only scenarios that claim over nonempty content can collide
>    across runs, so the rest is not rerun.

### When I would accept (a)

I would accept (a) only if all three of these hold:
- the gate writes its effective claim root into the start marker and the verdict;
- a verdict made under the override is non-binding by construction: the gate puts a field in it that the stage 2
  reader refuses;
- the launcher clears the variable.

That costs more code than the runner and buys nothing the runner lacks.

### Note, no action asked

The production registry holds hundreds of synthetic claims from earlier suite runs. They cannot match the production
claim, which is keyed on production content and the production OUT path, so they do not block it. Removing them is
file removal and goes to the owner with a path list, if anyone wants it.

## Q2: keep

All the extra members encode the property Sol named as a family. The round 2 process note gives the reason they
matter: fixes made against examples instead of properties are why r1 and r2 did not converge, and r3 has no round 4
to catch a second miss. I ruled on each member:

| Member | Ruling | Reason |
|---|---|---|
| G1, Check 2 float or string types and entities | keep | Sol's call 8 ruling: "Require the integer and null identity domains under G1." The archived helpers Check 2 compares are the same helpers. A domain held in one comparator and not the other is the denylist pattern the process note names. |
| G2, exact status "ambiguous" | keep | The gate already returns "ambiguous" for duplicate firings, decision-row counts and artifact records (`round32_replay_gate.py:385, 391, 416`). Its status table makes "ambiguous" incomplete and "mismatch" a failure (`:65`). "Not equal" alone would let a fix turn evidence ambiguity into a failed gate. That changes the verdict class, so the exact status is the property. |
| G4, a receipt failure on a game whose rows qualify (`firings`, `values`) | keep | Reading: a failed field of a verified coverage receipt is not overridden by the gate's own recomputation from the same archive. The receipt says that archive disagrees with the trace on firing completeness, pair identity, ante or board, which are exactly the facts qualification rests on. `_flag` writes an unlocated failure, so no bound input names which pair or value is wrong. The qualifying status is therefore unknown, and Sol's text then requires "publish an incomplete verdict and keep the otherwise known comparisons". This mirrors Sol's nonqualifying probe. The test also requires the good game's members to be kept (ruling 7). |
| G5, `deleted`, `replaced` and imported-before modes | keep | Each mode accepts "refused", so none forces one fix design. `replaced` (a valid .pyc of the true source put back) is the sharpest test of Sol's point that "checking the cache on disk cannot establish the origin of code already in memory". |
| G5, the `moved` mode across every loaded `scripts/` module (not in the brief's list) | keep | Sol's G5 asks for an entry path that enforces verified source loading for the code that runs, not for `round32_p2_check` alone. The r2 standing G5 tests already enumerate `R2._loaded_scripts()` (`r2:521, 551`). This is the costly part, one subprocess per module on 4 threads. It still runs no games and is acceptance for this fix only. |
| G6c, capture path is a file; empty ledger with no capture folder | keep | The same property, "require and bind the capture directory". Both are cheap and in-process. |

These members are acceptance for the r3 gate fix. They are not additions to `notes/minimum_tests.md`. That fits the
owner's "Tests: the minimum, then run" rule: the standing list does not grow, and no smoke is rerun because of them.

Q1: (b)
Q2: keep
