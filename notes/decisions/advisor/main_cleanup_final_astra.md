# Final review of the main clean-up proposal at bea76c71

Proposal paths are relative to `notes/decisions/disk/main_cleanup/`. A2 references use `a2-two-step-tarot` at `680be479`.

1. **Merged setup (resolved).** `proposed_text/handoff.patch:19-21` assigns the Setup change to the a2 merge. `proposed_text/README.patch:63,74-75` defers to Setup. The two environments match a2's `notes/decisions/v3/noao_baseline/make_job_copy.md:73-75` and `notes/decisions/v3/noao_baseline/env.sh:9-10`. Tests use `py-j130` and the job uses `py-v3noao`.
2. **Branch retirement (resolved).** `README.md:18-24` requires remote containment and verification of the pushed archive tag at `b751e99e`. It then checks that home is clean and idle, switches it to `main`, fast-forwards it and updates the branch tools before remote deletion with a lease and local deletion with `git branch -d`. The switch clears the checkout guard in `scripts/branch_prune.py:71-73`.
3. **AO before the a2 merge (resolved).** `proposed_text/AGENTS.patch:17-20` limits the older AO requirements in `AGENTS.md:152-157,205-208` to historical runs. Every new arm, baseline and evaluation route excludes scripted joker ordering, as required by a2's `AGENTS.md:152-157` and `notes/decisions/v3/decisions.md:42`.

## New blockers

None.
