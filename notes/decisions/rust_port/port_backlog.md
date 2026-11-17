# Rust port backlog (written at the hand-over, 10 Nov 2026)

The port coordinator thread is being settled (thread audit `notes/decisions/advisor/thread_audit_2026-11-10.md`, 40b1657;
owner approval 10 Nov). No thread owns the items below. Each one starts only when the owner asks for it, with its own
brief: facts, then an advisor, then a plan for the owner. Reviews are GPT-6.1-Sol only (A7).

## State at hand-over

Branch `jackdaw-rust-upgrade` (not pushed, not merged to `main`).

| Area | State | Evidence |
|---|---|---|
| Stage 0 | passed | `stage0.md` |
| Stage 1 | passed | `stage1.md` |
| Stage 2 | passed, 9 Nov | `stage2.md` header; Mac gate 442 + 7 at e904003 |
| Stage 3 | passed, 10 Nov (Sol r3 AGREE). Admitted G21, G17, G22 and G23 end-of-round | `stage3.md` header (de09046); `advisor/rust_port/stage3_sol*.md` |
| Score API | upstream PR #46 merged on 9 Nov; folded in (82d8c86); two-route gate passed (d07ef57) | `score_api/`, `stage3/gate_coord/` |
| Native observation | merged (7b436e5, c66685b, de2405d); Sol build r3 AGREE; campaign module c25bdbf6 cleared | `native_obs/build.md` |
| Minimal Stage 4 | `requirements-rust.txt`, official 0.2.3 wheels pinned by URL and sha256 (5e569b7) | first_campaign `build_notes.md` |
| First campaign | shop03 + shop02x on native (A12). Baseline rows in `data/jackdaw_0.2.3/` (b4349b6) | `first_campaign/` |

## Standing rule during the campaign

**Campaign module c25bdbf6 is never rebuilt or upgraded while the campaign runs.**
- **The module:** `~/jru/native_obs/campaign/venv` on the Mac, built from 7b436e5, native/ tree 12dde6fc.
- **What must not change:** neither its jackdaw source (cb107f4 = v0.2.3 + score API 597d581) nor the official 0.2.3 wheel used for evaluation.
- **Why:** the build is not byte-reproducible (85ddeed4 against c25bdbf6 from the same tree), so any rebuild gives a new digest. A new digest needs its own G3/G8 spot check and a pre-registration amendment.
- **Linux:** stays off the native route until G6 passes.

## Unfinished obligations

| # | Item | What is left | Depends on | Source |
|---|---|---|---|---|
| 1 | **Stage 4, full** | (a) `tests/fixtures/0.2.3/`; (b) the old suite green in the frozen checkout; (c) provenance and the wrong-hash refusal checked with uv **and** pip on **both** machines; (d) a representative parity subset on the Mac; (e) the page's card. Minimal Stage 4 covered only the hashed requirements file, `data/jackdaw_0.2.3/` and the Mac venv | nothing; can run any time outside training's Mac slots | plan stage table row 4; A9 "Stage 4 minimal" |
| 2 | **Stage 5, scripted baselines on the Rust panel** | random (fixed tape), greedy, greedy-discard, lookahead, greedy + C, lookahead + C on the 300 panel seeds. Rows go in `data/jackdaw_0.2.3/`, with a paired-by-seed table, divergence depth, and win-rate and blinds intervals; Sol review. The campaign's row 8 "+ C" rows (ft01_sK@1M + C) belong to the campaign, not here | shop03's close (plan: "after shop03 closes"; A2/A9 allow it in parallel only if Mac slots are free); only one CSV writer at a time | plan row 5; A2; A9 |
| 3 | **Stage 3 deferred items** | step 10 (rest), steps 11-13, step 12 T replays (greedy + C, lookahead + C on 30 non-panel seeds), the step 14 speed table, the readout scripts beyond `evaluate.py` and the exports, `train_bc` / teachers / labels / `ScriptedShopWrapper` | the first launch (A9); each only when a campaign needs it | `stage3.md`; `stage3/plan_draft.md`; A9 |
| 4 | **Trajectory splits** | classify the checkpoint-driven splits (20 of 130 run07_s1 games) and C2/s790603 (G182). Classify only; game-level divergence does not block (A9) | nothing | A9; notes_4567 open point 5 |
| 5 | **A6b test pruning** | one pass that sorts the suite into gate, quick and removed tiers. Keep every test that is the only proof of parity or of an admitted rule fix | after the first launch (A9) | A6b |
| 6 | **G6, Linux libm** | run07 and run10 equality on Linux for the native module, before Linux trains or evaluates on native | a Linux slot (at most 2 cores); a Linux build of the module | `native_obs/build.md` |
| 7 | **Speed acceptance (A5)** | the table on the same machine and the same method: run07_s1 / run10_s1 checkpoint-driven steps/s on 42404f6, the dict route, the API route and native. Native single env measured 4,301 / 2,342 against 42404f6's 1,137 / 188; training 673 against 62 (dict) against 251 (42404f6). A5 is no longer a Stage 7 precondition (A9), but it remains the owner's stated goal for Stage 6 | a quiet Mac | A5, A9; `score_api/plan_speed.md` |
| 8 | **Stage 6, switch `main`** | `requirements.txt` on `main`, `.balatro` rebuilt on both machines, rebase/merge, notebook entry, README, page | Stages 4 and 5 passed; no open owner question; owner approval. Decide whether `main` carries the native route (needs G6 for Linux) | plan row 6 |
| 9 | **jackdaw 0.2.4** (upstream #47 replace_state keeps the roll bound; #48 incl. the pool idle double-spin fix) | assessed with no rule or observation change against cb107f4; #47 changes no value for us. Adopting it means a new module digest and a new wheel, each with its own equality check (G3/G8 for native; the two-route gate for the wheel) | after the campaign; never during it | `native_obs/build.md` (de2405d); A11 |
| 10 | **Pool fix in our copied `native/pool.rs`** | port #48's idle double-spin fix. Idle CPU only, no effect on any output | after the campaign (changes the binary sha) | `native_obs/build.md` |
| 11 | **Upstream follow-ups** | (a) the Aura upstream PR (plan row 8); (b) the Spectral bugs to report (shop03 round 4 Q2): nothing left to file; Ankh M3 and Ectoplasm M1 are both fixed upstream in the Rust engine (`notes/upstream/jackdaw_spectral_fixes.md` M1, M3; G27); corrected 10 Nov 2026, round 5 Q10c; (c) the analysis API now upstream in 0.2.4: drop our patched-wheel route in favour of 0.2.4 once item 9 is done | owner authorisation per item (push rule) | plan row 8; shop03 round 4 |
| 12 | **Retrain other families** (run07, run10, ft01 warm starts) | each its own pre-registration | the first campaign's verdict | plan row 7; first_campaign `plan.md` "Not in this plan" |

## Where things are

- **Decision log:** `notes/decisions/jackdaw_rust_upgrade_campaign.tsv`.
- **Amendments A2-A12:** `plan_amendments.md`.
- **Mac layout:** `mac_setup.md`.
- **Gate scripts:** `mac_gate.sh`, and `stage3/gate_coord/mac_gate_routes.sh`. Fix in the latter: `|| true` after the `ls` of an absent `check_convert.log`, so it no longer exits under `set -e`.
- **Explainer page:** served from `stage2/explainer/`. Systemd user units `rust-port-explainer` and `rust-port-explainer-ip`. They are still running; stop them only with the owner's say-so.
