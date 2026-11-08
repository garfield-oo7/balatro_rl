# Stage 1 council round 1 — GPT-6.1-Sol

Verdict: **OBJECT (blocking)** at `b2cb0c60248248fc8440299042f9fb486ceb3174`.

The env/table implementation is substantially faithful, and the documented G13 outcome change is real. The gate cannot yet admit two weak exceptions, and the new observation layer contains a demonstrated loss of exactness. No implementation was changed by this review.

## Objections

### 1. BLOCKING — recovering exact base scores from float32 observations is not exact

Evidence: `scripts/obs_compat.py:76-78,184-190` reconstructs integer chips and mult from their float32 logarithms. The old encoder instead computes the base score from the actual hand type and level (`py-42404f6` installed `jackdaw/env/observation.py:870-904,949-956`). Float32 logs do not uniquely preserve those integers. `tests/test_rs_obs_compat.py:107-116` repeats the inverse-log implementation in its supposed Python oracle; it does not independently reproduce the old source's calculation.

I ran a seed-free, in-memory counterexample on CPU 6. High Card level 76,127 has base chips 761,265 and mult 76,127; `_unlog(float32(log2(1+761265)))` returns **761,266**. With blind chips and recorded chips both `1e12`, one hand left, `_rebuild` writes [226] **0.44846147**, whereas the old formula using the actual integers writes **0.44846144**. These are distinct float32 values. This is a high-level synthetic boundary case, not an assertion that the tapes or ordinary Ante 8 play reach it; the frozen contract nevertheless does not authorise this approximation.

Exact change: obtain the exact current best-hand base chips/mult from hand identity and level (or equivalent exact engine inputs), without reversing a lossy feature. Replace the self-referential oracle with the original integer calculation and a boundary regression, ideally through a real pack-opening observation. Do not add a float tolerance or a rule-fix exemption. Rerun the lockstep/transferred observation gates.

Minimal reproducer (no game, seed, or file writes; run with `PYTHONDONTWRITEBYTECODE=1`, single-thread numeric libraries and `taskset -c 6` in `py-rust023`):

```python
import sys, math, numpy as np
sys.path.insert(0, 'scripts')
import obs_compat as oc
c, m, bc = 761265, 76127, 1e12
v = np.zeros(235, dtype=np.float32)
v[223], v[224] = math.log2(1+c), math.log2(1+m)
x = oc.ObsCompat()
x._rec = oc._Record(blind_chips=bc, chips=bc, hands_left=1)
x._rebuild(v, 'pack_opening')
want = np.float32(min(math.log1p(c*m)/math.log1p(bc), 2)/2)
print(oc._unlog(v[223]), repr(v[226]), repr(want))
assert v[226] != want
```

### 2. BLOCKING — G182 is an explained engine difference, not yet a demonstrated vanilla correction

Evidence: `notes/decisions/rust_port/stage0.md:164,246-247` explicitly retains G182 as unconfirmed against vanilla; the Stage 1 classification table (`stage1/classify/report.md`, row G182) repeats that limitation. `stage1/build/notes_7.md` records six real $4 payout onsets. `build/out_7/repro_7.txt`, `G182_payout_downstream`, shows that the same transferred To Do hand pays equally; it isolates the cause but cannot establish that Rust's hand-selection order is vanilla's. A fixed `PAIRS_ORDER` following a probe and Lua code using `pairs` alone do not close that question.

Exact change: retain G182 as a candidate, not an admitted exception. Supply the missing vanilla capture/order evidence and an input/RNG-matched reproducer sufficient to establish Rust's choice, then admit it; alternatively implement Python compatibility or obtain an explicit owner amendment. Do not simply postpone confirmation to Stage 3 while declaring Stage 1's observed G182 divergences accepted. Record a blocking gate item until one route closes.

### 3. BLOCKING — G12-obs lacks the required transferred-state evidence

Evidence: `stage1/classify/report.md`, section “G12-obs”, and `build/out_7`/`classify/out/repro_deep.txt` distinguish the credible native observation from the invalid transfer. The stored transferred Rust case ends in `round_eval`, while Python stays in `blind_select`. Stage 0 already required completing G12's reproducer before admission (`stage0.md:164,246-247`); Stage 1 decision 5/R7 preserves that requirement. `tests/test_rs_allowlist.py`'s OBS_ALLOW entry currently excuses [123] nonetheless.

Exact change: hold the candidate until a small reproducible transfer with the necessary B/C normalization demonstrates the claimed disabled-bit difference without the spurious round transition. This can be test-local normalization with an explicit audit; it need not pull the entire Stage 2 converter into Stage 1. Alternatively rebuild the field or seek an owner amendment. The native result strongly supports the proposed correction, but does not waive the agreed evidence requirement. Leaving it unadmitted until Stage 2 also leaves this Stage 1 gate open.

### 4. REFINEMENT — limit the continuation claim; close the overlapping-divergence hole by Stage 3

Evidence: `tests/test_rs_p1_replay.py:118-122` emits only the first state difference and ungated-after-gated onsets. A new class during an ungated stretch cannot become an allowlist event. `stage1/build/notes_7.md`, Open issues 2, discloses this accurately. The stage report's “every first divergence and onset classified” is true only under this restricted onset definition.

Exact change: carry an explicit Stage 3 obligation to classify new matched-diff paths/classes during already divergent stretches, with a planted-new-class negative control. Prefer closing it now using the scan machinery, but I do **not** make this a new Stage 1 blocker: frozen plan section 5 T explicitly gates comparison to the first divergence, and the implementation already exceeds that minimum. Do not claim all post-divergence differences have been proved downstream merely from strict-mode success.

### 5. REFINEMENT — narrow or implement the test helper's reset promise

Evidence: `tests/test_rs_support.py:240-277` describes installation as resetting episode bookkeeping, but does not reset `_blinds`, `_agent_steps`, `_action_counts`, `_episode_blinds_beaten`, or the inner step count. Fresh/reset test envs avoid most consequences today; reusing a stepped env can retain old metrics or hit its old cap.

Exact change before relying on reuse in Stage 2/3: either reset all episode counters consistently and test installation after real steps, or state/enforce that the helper requires a freshly reset env. This is not evidence that today's fresh-env terminal fixtures are wrong.

## Answers to questions 1–6

### 1. Stage-row coverage

Tests exist for the enumerator/seams, forced-card mask, suppressed types, fallback, terminals/rewards, cap/refusal, cache, Aura execution and capacity, native tapes, scripts, and observations. The table report covers all four slot/budget combinations, oversized/forced tables and target-info equality. The speed report is an appropriately labelled plain-env comparison, not a training forecast. The row cannot pass because of objections 1–3.

Accepted recorded deferrals: Aura shop-view **row content/head integration** to Stage 3 (the table/cap side exists now); later consumers of `raw_state` to their assigned stages; manifests and remaining path/provenance consumers to Stage 4; original tests requiring old private state remain the frozen record, with ported behavior tests now and a green full suite required before activation. Ante 7–8 native T remains shallow; explicit win/loss fixtures satisfy this stage's named terminal cases, while deep scripted-shop T belongs to Stage 3. These are not proof of deep trajectory parity.

The documented 87-test strict suite is coordinator evidence, not my full-suite rerun. My read-only selection passed **59 tests**, with two report/file-writing cases deselected; see verification below.

### 2. Coordinator decisions

1. **Confirm** frozen non-engine dependency pins in the separate Rust venv and preservation of wheel identity.
2. **Confirm** measuring first and building the base-observation layer now; the native timing differences justify it. **Do not confirm completeness/exactness** of the current inverse-log implementation (objection 1).
3. **Confirm** removal of `raw_state`, with explicit stage ownership of remaining consumers and the activation suite obligation.
4. **Confirm** the pinned Stage 0 converter as temporary tooling and the Stage 2 table-gate rerun; it cannot excuse the specific missing G12 admission evidence.
5. **Confirm R1** off-panel test seeds; **R2** fallback interpretation preserving the old idle fallback while suppressed 21/22 and round-eval sells stay absent and Bell filtering still applies; **R3** versioned run-directory helper now/manifests later; **R4** table/cap checks now and shop-view content at Stage 3; **R5** two labelled smoke paths; **R6** both targeted-pack readings, with source-backed unreachable cases recorded; **R7** evidence before rule-fix admission. Applying R7 consistently produces objections 2–3.
6. **Confirm only for admitted, demonstrated rule corrections**, not every class bearing a G-number. G182 and G12-obs are not yet admitted.
7. **Confirm** centralized, explicitly test-only private-attribute plumbing pinned to the wheel; see refinement 5 about its reset semantics.

The additional third tape policy is acceptable: explicit, deterministic, off-panel coverage seeking, with depth limits disclosed. It adds evidence rather than changing the production recipe. G12-obs pass-through is the plausible eventual implementation, but its exemption cannot pass the gate before objection 3 closes.

### 3. Admission list

On the recorded source/reproducer evidence, accept the **demonstrated manifestations** of G13 (including Magician/Pillar), G30, G35, G37, G38 (Standard pick, pack routing, bought playing card), G41, G42, G50, G55, G57, G59, G60, G265 and Sixth Sense/debuffed six. The classification report and `notes_7.md` give the engine/Python/Lua sources and transferred cases; their saved outputs exhibit the stated differences. Admission is not a blanket exemption for every later change with the same G-number. G41/G42/G59 also include bookkeeping/state representation differences; the current unread-field classification must not excuse future observable consequences without checking them.

**Hold G12-obs** for the valid normalized transfer (objection 3). **Hold G182** for vanilla confirmation (objection 2), including its payouts. Neither “no transferred reproducer yet” nor “unconfirmed against vanilla” becomes acceptable merely because another stage will revisit it. G203 stays excluded by edit (e).

### 4. G13 on game seed 710074

**Confirmed independently.** I read Rust `v0.2.3:crates/jackdaw-core/src/pools.rs:345-351`, installed Python `engine/game.py:2585-2588`, and Lua 1.0.1o `card.lua:275,365`. Lua replaces the ability table and rechecks the blind; Rust does likewise; Python changes the ability without that recheck. The Magician removes `played_this_ante` on its two targets, so The Pillar should release their debuff.

Using `build/repro_7.py` as read-only machinery, I replayed Python to t=76 with its built-in no-drift assertion and loaded that identical converted snapshot on Rust. Both received `UseConsumable(0,[1,4])`, then `PlayHand([0,1,2,7])`, then `PlayHand([2,3,4,5,6])`.

- After the Tarot, Python keeps both targets debuffed; Rust clears them.
- At t=78 Python reports **94 × 27 = 2,538**, Rust **104 × 27 = 2,808**; accumulated chips are **8,626 / 8,896**, target **10,000**, ante **4**.
- After the next play accumulated chips are **9,880 / 10,150**; Python is `game_over`, Rust `round_eval`.

Thus this is an admitted named rule correction, not an unexplained win improvement. This establishes a boss-clear/loss change, not an Ante 8 run win. The previously unsaved score claim is now independently reproduced in this review's command output.

### 5. Harness hole

**Stage 3 obligation, refinement at this gate**, for the reason in objection 4. A cheap close now is welcome but not a retroactive expansion of the frozen Stage 1 first-divergence requirement.

### 6. Soundness

The composition adapter, copied helpers, (a)–(e), numpy seeding/sampling order, global mask-table rebinding, and cache invalidation are consistent with sections 3–5. The Aura pack read is necessary to enumerate the authorised target; it shares the memo and stays within one hand read per step. Diagnostic dead-end hand reads are separately documented. `game_state().won` correctly avoids the raw Ante 8 loss flag.

The last-round record, D/A timing rules and the [21] cached read have a coherent source-backed design, and the existing observation tests exercise the documented ordinary states. I do not certify them as wholly exact because of objection 1 and the unadmitted [123] exemption. The test-only installation approach is appropriate; its reset promise needs the refinement noted above.

## What I verified

- Checked uptime first (load 0.62/0.61/0.75) and exact HEAD. All executed commands were pinned to CPU 6; numeric-library threads were set to one for Python diagnostics/tests.
- Read the frozen plan's stage row and acceptance/design sections, Stage 0 admission obligations, stage report, facts and draft, observation/test-data/classification/build/speed reports, campaign log and supporting summaries/reproducer outputs. Inspected the production modules and test harness; checked the G13 source lines directly.
- Ran with `PYTHONDONTWRITEBYTECODE=1`, `OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`, `taskset -c 6`, and pytest `-p no:cacheprovider`:
  - `tests/test_rs_run_wrapper.py tests/test_rs_seams.py tests/test_rs_cap_refusal.py tests/test_rs_harness.py tests/test_rs_sixth_sense.py -k 'not reproducer_fixtures_rerun'`: **47 passed, 1 deselected**.
  - `tests/test_rs_obs_compat.py tests/test_fast_enumeration.py -k 'not lockstep_zero_differing_columns'`: **12 passed, 1 deselected**. This includes the encoder-off control and all 2,251 transferred observation cases.
- Did not execute the report-writing full suite, native P1 aggregation, or output-writing fixture regeneration under the read-only constraint. Their saved suite/strict-run evidence was inspected; I do not present those as independently rerun gates.
- Ran the two-engine G13 checks and seed-free inverse-log counterexample entirely in memory/stdout. No training, panels, data writes, upstream changes, commits, or sub-agents. No excluded game seeds were run. This output file is the only intended file write.
