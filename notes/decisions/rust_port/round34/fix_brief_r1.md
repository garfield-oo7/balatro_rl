# Round 34 build fix round 1: brief (27 Nov 2026)

Goal: make the Round 34 route launch-safe by fixing every finding of the two section 15 reviews of 5d2341a37, test
first, so Sol's round 2 can pass it. Spec: the frozen `round34/prereg.md`. Reviews:
`advisor/round34_build_review_sol_r1.md` (Sol 1-10) and `advisor/round34_build_review_gemini.md` (Gemini 1-9).
Sol's probes: `advisor/round34_r1_tests/test_review.py` (4 red now; they must go green, moved or mirrored into
`tests/`).

## Fix all of these (each with a red test first, then the fix)

| # | Property the fix must satisfy | Sources |
|---|---|---|
| F1 | One launch identity per stage across every OUT and both hosts (separate keys only for the two host smokes). The identity lives somewhere both hosts see (a committed launch ledger in `round34/`, checked at `manifest` and `run`), not only beside OUT. A resume reopens the original OUT with its original manifest and caps. | Sol 1 |
| F2 | Every export and every receipt verifies the prerequisite receipts at the sha256s the manifest bound at launch (panel: the logged fresh HELPS receipt, and pilot; fresh pairs: smoke(s) and pilot), before any output is written. Later receipts outside the bindings stay compatible. | Sol 2, Gemini 1 |
| F3 | `certify` and `write_receipt` compare the manifest's actual lists, arms, agents, model pins, host (allowed for the stage; ledger rule equals host), chunking and caps with the frozen stage pins before attesting; the shared time and disk balances are reconciled exactly (unrounded `active / factor`, the shared 500,000,000 B disk) from all committed shared receipts. | Gemini 2, Sol 9 |
| F4 | Initial Mac launch rechecks the worker rule and price against a consistent current memory reading before workers start; resume keeps W and the other pinned inputs and defers when the current window cannot support that W. | Sol 3 |
| F5 | Timing measurements needed for pricing (smoke parent and candidate per-game end-to-end worker-s; pilot candidate) are kept across all producing segments; if complete timing evidence is unavailable, downstream pricing and cap admission stay unresolved (refuse with a reason), never price from a partial set, never crash on zero timed games in an all-cached resume. Linux conversion and transfer use the complete samples. The frozen mix (live end-to-end vs archived game `seconds`) stays. | Sol 4, Gemini 3 |
| F6 | Resume preflight rejects mismatched cached records before any worker plays: full pinned gameplay identity and host identity (wheel), the route's checkpoint shape; never crashes on a malformed line (non-dict identity is a refusal, not an AttributeError). | Sol 5, Gemini 5 |
| F7 | A recorded invalid or wrong-identity game (truncated, dead end, masked action) reaches the pool's stop path when its game ends and stops further play; the completion scan still independently rejects invalid or missing records. | Sol 6 |
| F8 | Publication of receipts and pairs CSVs is atomic (temp + fsync + rename): no final path or a complete file; a retry keeps an already complete artifact and finishes an interrupted one without deleting evidence. | Sol 7 |
| F9 | RSS coverage counts only pool worker PIDs (not the resource tracker, not the sampler's own `ps` child); each pool segment must have a worker sample through worker exit before the aggregate can authorize a worker override; keep the post-join `ru_maxrss` reading. | Sol 8, Gemini 6 |
| F10 | No thread is running when the pool forks workers on Linux (start the sampler after the pool's workers exist, or use a non-fork start method; your call, smallest safe change). | Gemini 4 |
| F11 | `round34_admission()` fails closed on invalid or non-dict JSON; `round34_run.py` refuses `BALATRO_SCORE_*` scorer override env vars (check what Round 33 refused and match it). | Gemini 7 |
| F12 | `derive("panel")` without `pilot.json` refuses with a reason; any receipt it reads (e.g. `smoke_mac` RSS) is bound in `doc["receipts"]`. | Gemini 8 |
| F13 | `code_pins()` covers every script a Round 34 game, check or export runs (incl. `lhf_rule.py`, `ao_check.py`, `finalize_panel.py`, `raw_files.py` if used); `panel_outcome` on scan failures refuses rather than writing an INVALID receipt (or justify keeping it in build_design.md); `ckpt_lines` refuses `.jsonl`/`.jsonl.gz` twins. | Gemini 9 |
| F14 | `first_difference` always names the differing stream and key, even with no event step (e.g. a missing empty declared stream). | Sol 10 |

## Rules

- Smallest change per property; reuse Round 33 helpers where they already satisfy it. Update `round34/build_design.md`
  (one section "Fix round 1": finding -> file:function -> test).
- Do not edit `prereg.md`, facts, reviews or the campaign log. No `native/`. Do not push.
- No games except unit tests; the Linux end-to-end check may be rerun once on the 12 `smoke_parent` games into a
  scratch folder (never `jobs/`) if F7/F9/F10 change the live pool path (they do: rerun it once at the end and commit
  its small result files under `round34/results/build_fix1_e2e_linux/`).
- Run `tests/test_round34*.py`, `tests/test_ao_rule.py`, the Round 33 suites and every suite that calls `check_deal` or
  `route_records`; all must pass. Commit in small units.
