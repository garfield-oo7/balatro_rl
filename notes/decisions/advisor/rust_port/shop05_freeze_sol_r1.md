# shop05 freeze review — Sol round 1

Fresh independent GPT-6.1-Sol FREEZE review, 11 November 2026, HEAD `2325446b51ebd5f5312f7a879855a6008a502da6` (pre-registration unchanged since `16a9555`). Read the binding plan/checklist, both plan reviews, code review and before-freeze requirements, owner round 6/correction, facts, protocol, shop04 template, supplied implementation and evidence. Only this report is intentionally written; no code edits, commits, training, campaign panels, SSH or external posting. Small local tests used thread limits of two or fewer. This round finds one blocking document-conformance issue, not a proposed change to the experiment.

1. **BLOCKING — the promised verbatim rule is not actually copied verbatim.**

   Evidence: `notes/decisions/shop05_plan.md:20-40` explicitly requires the pre-registration to copy section 2 verbatim; the review brief makes this binding. `notes/decisions/rust_port/shop05/preregistration.md:29-66` labels itself copied from that section but rewrites the definition, AM and AR bullets, cap and recording text, and moves the original review-trigger bullet elsewhere. The expanded implementation conditions are sensible and agree with the prior code review; this is not evidence that the implemented mechanism is wrong. It nevertheless fails the explicit freeze-document requirement and makes the “copied” label inaccurate.

   Concrete fix: insert the exact body of plan section 2 (`shop05_plan.md:22-40`) as a clearly delimited verbatim block. Keep the useful additional implementation/counter/PPO/recording disclosures separately below it, labelled as clarifications; retain the stronger sale-review wording at `preregistration.md:133-136`. Explain there that the old `offers=` hook reference is historical and production uses the tested light `--offer-log` path, and that AR requires a legal reroll. No code or owner decision is needed for this textual repair. Submit the repaired document for round 2; this round does not authorize freezing or AM/AR campaign games.

2. **NON-BLOCKING — the per-copy START correction preserves the approved continuation intent.**

   Evidence: the owner selected shop04c finals plus 1M more steps (`notes/decisions/owner_questions.md:183`, Q3), and the plan specifies three copies × 1M in section 4 step 5. `scripts/train_ppo_baseline.py:213-249,515-528,556-561` anchors milestones to the loaded zip counter, retains that anchor on recovery, and learns the remaining total. `scripts/shop05_mac_lanes.sh:119-141,168-193` reads that counter, sets TOTAL = START + LANE_STEPS, and waits on the matching milestone names. `scripts/reevaluate.py:34,139-141` uses the same per-copy starts. The prior facts explicitly report the actual final counters while then making the wrong nominal-start extrapolation (`notes/decisions/shop05_facts.md:210-214`).

   `preregistration.md:151-162,244` gives consistent counters and smoke checkpoint names: s1/s3 3,053,392 and 3,103,392; s2 3,052,992 and 3,102,992. The campaign correction and smoke rows (`notes/decisions/jackdaw_rust_upgrade_campaign.tsv:314,316`) corroborate the per-copy anchor implementation; the smoke row itself does not enumerate those checkpoint names. Raw Mac zips/sidecars were not independently inspected in this no-SSH review. With 2,560-step rollouts, 391 rollouts add 1,000,960 steps as disclosed. This is an implementation correction to deliver “1M more,” not an arm, seed, rule, branch or substantive budget change needing the owner.

   Concrete carry-forward: retain the correction and s2 recovery history; check the registered start hashes and manifests on launch as specified.

3. **NON-BLOCKING — step 1's play/check/record procedure is executable and protects the old baseline.**

   Evidence: `preregistration.md:100-116` keeps the same output, chunking, identities and offer flag for the record pass and removes only `--fresh` while adding recording. `scripts/rust_shop_panel.py:129-165,174-212,332-358` resumes those checkpoint lines without playing their games. `scripts/panel_compare.py:45-115,128-144` checks all named copies, exact unique deal sets, all old run fields, ordered events/hand events and non-timing visits, zero A rule actions, provenance, and stray event/visit deals. Recording follows that comparison and preserves the originals in git. The two code-review hardening items are implemented at `rust_shop_panel.py:264-268` and `panel_compare.py:72-78`.

   `preregistration.md:120-141` correctly fixes AM minus A, the copies-mean interval, all-three-pairs HELPS, missing-copy disclosure, AR's descriptive role and the stop-on-non-HELPS branch. Input validation agrees with `logs/shop01c_primary.py:36-84`. Inference-only and reused-panel limitations appear at `preregistration.md:95-97,128,145-146,260-261`. Passive recording, sale/action/pack/dead-end/truncation/loophole reviews, advisor, heartbeat and completion wake remain required.

   Concrete carry-forward: run the comparator using the registered interpreter (the displayed comparator command names the Python script as shorthand); preserve all command arguments and the clean frozen checkout between passes. Do not replace the full comparator with the built-in blinds-only check.

4. **NON-BLOCKING — step 2's cells, contrasts, checkpoint masks and separate win panel are coherent.**

   Evidence: `preregistration.md:188-207` freezes M_on `shop05m_sK+shopAM`, M_off `shop05m_sK`, C_on `shop05c_sK+shopAM`, C_off `shop05c_sK`; the primary is M_on minus C_off. `results/attribution.py:35-41,50-70` reads those exact cells, rejects duplicates/wrong deals/missing cells, computes all five contrasts including the per-deal interaction, and applies the copies-mean interval. Independently reran its shop04 proof: stdout exactly matches `results/attribution_proof_shop04.txt` (diff exit 0). The interaction is computed, not hard-coded.

   `scripts/reevaluate.py:137-141` registers the plain finals and named 250k/500k/750k checkpoints; `rust_shop_panel.py:80-86,255-257` accepts those identifiers and exports AM suffixes. `preregistration.md:201-207` states off/on masks and reserves 400000-402999 for M_on/C_off finals, per-copy Wilson intervals, descriptive pooling, no selection and no `--record`. `scripts/export_win_panel.py:24-45` uses the correct range/Wilson calculation and parses AM from checkpoint filenames.

   Concrete carry-forward: retain all four cells even if the primary is disappointing. If a stopped copy makes attribution unavailable, report that absence rather than inventing or substituting a cell; the primary's missing-copy rule still applies.

5. **NON-BLOCKING — stop/recovery, provenance and budget obligations are carried forward.**

   Evidence: `preregistration.md:163-187,208-219` names the rebuilt module/hash/tree, per-copy hashes/history, gates, recovery, wake and costs. `build/launch_mac.sh:22-43` checks frozen clean HEAD/module/run folder/start hashes/locks and removes smoke overrides. `scripts/shop05_mac_lanes.sh:57-61,77-92,133-211` implements the stated gates, fail-closed missing checks, same-run milestone recovery, and final inverse-trunk gate. `build/watch_lane.sh:17-32` binds its result to an attempt/pid; it must be launched through a wake-capable job as its header specifies. The budget enumerates 24 plain jobs, 15 AM jobs and arm-A check work (about 13,000 games), 18,000 separate win games, six training copies, gates and smoke. These are estimates, not guaranteed runtimes.

   Concrete carry-forward: inspect production manifests after launch, record actual costs, and arm the promised watchers/heartbeat before leaving jobs running. No training starts until the step-1 reviews clear HELPS.

6. **NON-BLOCKING — the smoke sales, guard difference and build-game exposure are disclosed.**

   Evidence: `preregistration.md:68-81,239-251,262-265` discloses the guard on both routes, control/history confounding, all build-game categories, production-deal replay after smoke, and 2.6 rule-bound joker sales per training episode among 14.7 bound actions. The sales are about 18% of bound actions, already above the aggregate 10% review flag; sampled training smoke is not the greedy step-1 panel. `preregistration.md:133-136,248-249` preserves individual joker-sale examination before acting on the branch. This is pre-disclosed review-trigger material, not a new stop rule or grounds to change the cap after seeing outcomes.

   Concrete carry-forward: explicitly say the aggregate flag has already fired in the smoke when presenting the step-1 readouts. Examine/report the sales and loophole risk before starting step 2; do not describe AM as rerolls alone.

7. **NON-BLOCKING — a strictly evidentiary passing-suite append is acceptable without an extra review round for that append.**

   Evidence: `preregistration.md:229-232` reserves the suite result before hashing. Read-only inspection of `shop05-oldsuites` during this review showed it still running: the first three files had 7, 3 and 26 passes; later files were not yet complete. Its shell loop pipes pytest through `tail` without `pipefail`, then echoes SUITES_DONE, so service exit 0/SUITES_DONE alone does not prove the six suites passed.

   Concrete requirement: before hashing, replace the placeholder with the reviewed commit/interpreter, all six per-file outcomes, counts/skips, and durable log evidence; verify every pytest summary, not just unit success. A complete passing result with no unexpected skips and no code/design change may be appended without another review round solely for that append. A failure, collection/error/timeout, incomplete evidence, unexplained new skip, changed acceptance trace, or fix affecting implementation/provenance/rule/evaluation requires diagnosis and another fresh review before freeze. Do not silently waive a failure as environmental. This permission does not waive finding 1 or authorize freezing this draft.

Verification: independently ran `OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 RAYON_NUM_THREADS=2 ~/.cache/jdvenvs/py-shop05-scratch/bin/python -m pytest -q -p no:cacheprovider tests/test_shop05_*.py tests/test_panel_compare.py`: **107 passed**, no skips, four fake-vector render_mode warnings, 46.65 seconds. This includes the cached-record-pass regression and both hardening regressions. No new campaign panel or training run was played. Mac acceptance, module and smoke facts above are supported by the committed campaign evidence rather than a fresh remote rerun.

OBJECT
