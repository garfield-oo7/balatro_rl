# Handoff (written 10 Nov 2026, about 13:00 SGT, by the first-campaign thread)

Supersedes the shop02 close-out of 8 Nov (git history: 77faf46). Next experiment: **shop03 on jackdaw's Rust engine,
native route** (owner Q10 = native, amendment A12). Thread structure from the owner-approved audit
`notes/decisions/advisor/thread_audit_2026-11-10.md` (GPT-6.1-Sol, commit 40b1657):
**shop03 freeze and launch** (next) -> **shop03 runs and results** -> **questions and next plan** after the pass.
The rest of the Rust port is parked in `notes/decisions/rust_port/port_backlog.md` (port coordinator, e06c060: 12 items with dependencies; c25bdbf6 never rebuilt or upgraded during the campaign).
Thread cleanup done 10 Nov: 98 old threads settled (nothing deleted); open are the port coordinator (paused, heartbeat on
idle checks until the runs thread watches the training) and this hand-over.

## The experiment (owner-approved, not yet frozen)
- Plan and answers: `notes/decisions/rust_port/first_campaign/plan.md` (approved; owner Q1-Q8 in `owner_answers.md`,
  amendment A10). Pre-registration draft: `first_campaign/preregistration_draft.md`. Build record: `build_notes.md`.
- shop03_sK = shop02_sK (`runs/shop02_sK/final.zip`, sha256 s1 7797fe76, s2 07438f9a, s3 4edbfa5e) + 1M steps with hand
  play unfrozen, lr 1e-4, entropy 0.01, own shop; control shop02x_sK = the same with the trunk frozen. Training seeds
  1, 2, 3. Primary verdict: shop03 minus shop02 on the Rust panel (base rows already recorded, b4349b6).
- **Engine: variant B, native** (A12). Module `c25bdbf6…` in `~/jru/native_obs/campaign/venv` on the Mac, built from
  7b436e5 (native/ tree 12dde6fc); never rebuilt or upgraded during the campaign (no jackdaw 0.2.4). Native env
  contract: bit-equal wherever the Python route returns an observation; the face-down checks are not ported (Q11 = A,
  A11). Lanes launch from a git clone made from a bundle at the frozen commit (coordinator decision (a)); a manifest
  written there must name repo_commit, native_tree and the module sha before launch.
- **Evaluation stays on the official 0.2.3 wheel's dict route** (`~/jru/venvs/py-rust023` on the Mac), rows into
  `data/jackdaw_0.2.3/`.

## To do before launch (the freeze-and-launch thread)
1. Resolve the draft to variant B only (it still shows both variants and calls Q10 open).
2. `scripts/reevaluate.py` ROWS: point shop03_sK and shop02x_sK (finals and @250k/@500k/@750k) at
   `runs/jackdaw_0.2.3+scoreapi.597d581/` (the native run folder), with a test.
3. Fresh GPT-6.1-Sol freeze review of the pre-registration (at most 3 rounds); log the frozen sha256 and commit.
4. Start the **runs and results** thread with the frozen brief, and verify its wake signal, before launching.
5. Launch three lanes on the Mac: `NATIVE=1 PY=~/jru/native_obs/campaign/venv/bin/python scripts/shop03_mac_lanes.sh
   shop03 K && ... shop02x K`, K = 1, 2, 3, under nohup + caffeinate, from the bundle clone. Measured speed 456-459
   steps/s per copy with three side by side; about 1.5-2 h of training in total.

## Proven already (do not redo)
Sol code review r3 AGREE on the tooling (0ea69e1); lane recovery smokes on both routes (a TERM mid-training, then
RECOVER=1); native smoke on the campaign module from a bundle clone (6683f65); step-5 base rows (b4349b6). Hand-play
drift states: `runs/jackdaw_0.2.3/drift_states/` (Mac `~/jru/wt_first`).

## Ownership
- One writer at a time for `data/jackdaw_0.2.3/` and for main's `site/` (lab notebook entry 43, results page Rust card):
  the first-campaign thread until the hand-off, then the runs-and-results thread.
- The Mac belongs to the campaign while it trains; no port jobs.
- Not approved, kept for the questions round after the pass: the strategy review's proposals
  (`notes/decisions/advisor/strategy_review_open_proposals.md`).
