# Round 32 Phase 2, build stage 1 brief: reconstruction map, bare-Game RR78 adapter, replay gate

**Goal.** Phase 2 scores 8 frozen shop rules from states rebuilt from public data only. Every Ante 4-8 exit runs
RR78 (rule R plus up to 5 rerolls), so the control arm needs R on a bare engine `Game`, and the plan's replay gate
(20 recorded firings) must show the bare adapter and the public-only rebuild reproduce R's recorded decisions. If the
gate fails, nearly every Phase 2 state is unscorable. Stage 1 builds exactly the pieces the gate needs, and nothing of
stage 2 (P32, S32, arms, AUC, allocation, timing).

**Frozen texts (binding, in this order of precedence):** `round32/amendment_A3.md` v3 FROZEN (sha256 f25ab8ff4542cdd5...), `round32/amendment_A4.md` v3 FROZEN
(sha256 cff90599732bc855...; only its item 6 binds stage 1, through the map), A2 v4, A1 v2, `rust_port/round32_plan.md` v4 sections 2, 3.2, 6.1, 6.2. Evidence and engine citations:
`round32/facts/phase2_build_facts.md` (sections 1-3, 8-11) and its probes `facts/phase2/`, `facts/r_bare.py`,
`facts/r_seed.py`, `facts/ao_bare.py`.

**Work order (process note `round32/process_note_review_rounds.md`).** A tests-only child writes the acceptance
tests below first and shows them red; it implements nothing. Then a build child makes them green and may not edit
their assertions. Then a fresh Sol code review. The replay gate runs once, at the reviewed head, after the map file
and the head are frozen in a campaign-log row.

## Deliverables (module names are binding so the tests can import them)

1. `scripts/round32_p2_map.py`: `rebuild(public: dict, descriptor: dict, draw_seed: str) -> Rebuilt` with
   `Rebuilt.game` (a jackdaw `Game`), `Rebuilt.ids` (captured sort_id -> canonical sort_id), `Rebuilt.approximations`
   (the declared approximations that applied). Raises `Unsupported(reason)` for shapes outside the shop shape and
   `Unscorable(reason)` for the A3 item 2 and item 5 cases. Reads only its arguments. Exact-key allowlist on `public`
   and `descriptor` (unknown key at any level raises).
2. `notes/decisions/rust_port/round32/phase2_map.md`: one row per snapshot path the rebuild sets: source (public path,
   formula with its engine file:line, fixed default, analysis draw with seed string), and whether it is exact (in the
   checker list) or a declared approximation. A3 items 1, 4, 5, 6 fix its content.
   The map also freezes A4 item 6's preview seed, deck canonicalisation and permutation (A3 item 6 names it), so
   the stage 1 freeze covers them although P32 itself is stage 2.
3. `scripts/round32_p2_check.py`: `scorable(public, hidden, descriptor) -> {"ok": bool, "reason": str|None,
   "mismatch_fields": [...]}` (the per-field mismatch names are a readout for the dispatcher, never for the worker).
   Applies the map and compares the frozen exact list with the hidden part (A3 item 1).
4. `scripts/round32_rr_bare.py`: the bare-Game RR78 adapter and AO v1.
   - `fire(game, deal: int, visit: int, rerolls: int = 0, recorded: dict | None = None) -> Firing` with
     `Firing.evals` (per k: outcome, eligible pairs by sort_id, chosen pair, next), `Firing.actions` (engine actions
     with entity sort_ids), `Firing.hashes`, `Firing.stop`. It reuses `scripts/replacement_rule.py`'s `evaluate`,
     `reroll_stop`, `no_offer_guard`, `preflight`, `ineligible` unchanged and replaces only the wrapper inputs
     (sellable from `SellCard(area='jokers')`, reroll legality from a legal `Reroll`, engine steps). With `recorded`,
     it executes the recorded first decision under plan 6.2's hard guards and refuses (returns a refusal reason) when a
     guard fails.
   - `ao_apply(game) -> list[action]`: AO v1 (`scripts/joker_order_rule.py`) as engine `SwapJokersLeft` steps.
5. `scripts/round32_replay_gate.py`: Check 1 and Check 2 (plan 6.2 as amended by A3 item 3) over
   `round32/lists/rr78_replay20.tsv`, reading the private fixtures and the Phase 1 records. Writes one verdict JSON
   (checks, per-evaluation results, failures and incomplete comparisons separately). Refuses to run unless the head
   and the map sha256 equal the frozen log row's; refuses to run when any verdict file or start marker exists. It
   computes in memory, prints no per-evaluation result, and writes the verdict atomically at the end. Pre-declared
   (Opus r3 note): a run that ends without writing a verdict has shown nothing; one rerun at the same frozen head and
   inputs is allowed after its log row, and any verdict file written, complete or incomplete, binds.

## Acceptance properties (the tests child turns each into tests; construct each so the whole family fails, not one example)

- **P1 hidden-partition invariance.** For each development state, enumerate every leaf path of the hidden part
  (`round32_capture.split`); mutating any one leaf (and all at once) leaves `rebuild`'s output (`game.to_dict()`
  canonical, legal actions) byte-identical for a fixed descriptor and seed.
- **P2 public preservation.** Splitting the rebuilt state gives a public part equal, as one whole canonical record, to
  the input public part after the canonical sort_id rebinding. No field-by-field allowlist of what to compare.
- **P3 determinism and pairing.** Same inputs give the same `state_hash`; two calls for the two arms of one draw give
  the same deck permutation; different draws differ in deck order.
- **P4 fail-closed.** A pack-opened-from-shop shape and a tag-pack shape raise `Unsupported`; Fortune Teller or
  Satellite held raises `Unscorable("private history")`; a descriptor whose recorded first decision uses The Fool
  raises the same; an unknown or missing key at any level of `public` or `descriptor` raises.
- **P5 checker.** For every path in the map's exact list, changing the hidden value makes `scorable` return
  `ok: False, reason: "reconstruction gap"`; the frozen exact list in the code equals the map file's list; the
  result has exactly the keys above.
- **P6 descriptor allowlist.** `rebuild`'s output is identical when anything outside the allowlisted descriptor
  changes (deal, copy, firing key, paths); a descriptor carrying a deal, copy, firing key, path, label, outcome, hash
  or R statistic is refused.
- **P7 adapter.** On the saved smoke fixtures of copy 1 of 980607 (`runs/round32_phase1/saved_smokes/`, already
  disclosed), `fire` from each fixture snapshot with the original deal and visit gives the recorded action sequence
  and every post-step hash (this is Check 1's mechanism on a disclosed game, not the gate). Refusal cases: resume at
  a nonzero reroll count; a recorded reroll refused after a cash-joker purchase; a two-leg trade whose final cash would
  fall below $25; sellable set non-empty on a full board.
- **P8 comparator.** Check 2's comparator flags a mismatch when the outcome, any one eligible pair, the chosen pair,
  either trade leg or the next stop changes; marks the check incomplete for a missing, duplicate, ambiguous or
  unscorable evaluation; and the gate passes only with all 49 present and equal and Check 1 complete and equal.
  Check 1 also compares the fixture's initial hash. Where the archived record lacks the full eligible set for an
  evaluation (for example R returned `current_fail` before the capture's pair list was complete,
  `replacement_rule.py:467`), the comparator returns "unavailable" (incomplete) and never compares a partial set.
  The first complete or incomplete verdict file is binding; the gate script refuses a second run.
  Uses synthetic records, never production fixtures.
- **P10 history guard reaches refusal.** When an R trial board would hold Fortune Teller, or an arm would test or
  use The Fool (A3 item 2), the adapter returns the "private history" refusal to its caller. R's scorer callback
  catches exceptions and records a scorer failure (`replacement_rule.py:511`), so a guard that only raises inside
  the callback is not enough; a test shows the refusal surfaces.
- **P9 isolation.** The input artifact's bytes and the process RNG states (`random`, `numpy`) are unchanged around
  `rebuild` plus a short simulation.

## Firewall (A3 item 1)

A3 item 1 (v3) is binding. Develop and test the map only on the Round 24 development states (`facts/r_bare.py` names where they are) and
synthetic states. Do not run `rebuild` or `scorable` on any Phase 1 production state, saved smoke state or fixture
before the freeze row, and do not run Check 2 at all. P7 runs the adapter on full fixture snapshots of the disclosed
smoke game; it never uses the map. The map, its implementing revision, the checker inputs and the comparison
rules are frozen once; none is revised after the checker or a replay check has run on any Phase 1 state.

## Limits

Linux only, at most 4 cores. No games beyond P7's fixture steps. No Phase 2 score, rule effect or exposure. Do not
edit Phase 1 code paths that the capture head certified (`round32_capture.py`, `rust_scripted_shop.py`,
`rust_shop_panel.py`, `round32_check.py`); import from them. Run the minimum list (`notes/minimum_tests.md`) and the
Round 32 suites at the end.
