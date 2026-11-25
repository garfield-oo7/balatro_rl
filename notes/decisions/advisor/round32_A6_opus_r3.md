# Round 32 A6 v3: Opus seat, council round 3 (the last) (25 Nov 2026)

Seat: Opus 5.5, read-only. Brief: `round32/A6_council_brief_r3.md` (with `A6_council_brief.md` and
`A6_council_brief_r2.md`). Draft judged: `round32/amendment_A6.md` v3 (head `f1f6735f4`), items 12, 17, 18 and 19
only, plus any inconsistency they create. Read: `advisor/round32_A6_sol_r2.md`, my own r2 file, v2's text of the four
items (`git show 6235ddeb6:...amendment_A6.md`), plan v4 sections 4.2 (line 216), 6.2 (lines 308-330), 6.5-6.6
(lines 488-503) and 9 (lines 547-563), A4 items 1 and 8, `scripts/round32_p2_check.py`, the exception classes and
raises in `scripts/round32_p2_map.py` (`:83-91`, `:277`, `:381-388`, `:406-408`), the stage 2a reference's
qualifying-decision replay (`tests/test_round32_p2_stage2a.py:555-580`), and the pinned engine's `spendable`
(`jackdaw-core/src/action.rs:305-308`), with a grep for `bankrupt_at`.

No game was played, no test was run, no Phase 1 record, fixture or result file was opened, and no Phase 2 score was
computed.

## Summary

| Item | v3 source | Verdict |
|---|---|---|
| 12 Reason strings | Sol r2 | AGREE |
| 17 Cap units | Sol r2 | AGREE |
| 18 Timing set and forecast count | Sol r2 | AGREE |
| 19 Recorded-decision affordability | Sol r2 | AGREE (withdraws my r1/r2 text) |

No inconsistency among the four or with the agreed items (2, 3, 4, 6, 16, 20) was found.

## Items

### 12. AGREE
Sol is right that v2's "unsupported (... and every other map refusal)" contradicts the stage 1 checker, which I had
read as matching. `scorable` maps `pm.Malformed` and any other exception to "reconstruction gap", `pm.Unsupported`
(shape, owned voucher; `round32_p2_map.py:406-408`) to "unsupported", and `pm.Unscorable` to its own message, which is
"reconstruction gap" (`:277`, `:437`, `:451`, `:460`) or "private history" (`:384`, `:388`). v3's three dispatcher
reasons are that mapping exactly. The pair-level strings ("private history" for A3 item 6 and A5; "control refusal:
<guard>"; the map's own message) and the cell-level "outside horizon" match v2 and B1, and item 11's Ox stop already
uses "private history". The catch-all ("other pair reason strings ... follow the stage 2a reference") covers the
unnamed stops of items 21 and 22 and A4 item 6's unreconstructable preview. Reporting only; no score depends on it.

### 17. AGREE
Sol is right, and my r2 AGREE missed it: v2's "the remaining cap that `choose_D` compares with 0.8 x the forecast"
puts the 0.8 on the wrong side. Item 2 and plan 6.6 say forecast <= 0.8 x remaining cap. v2's wording would allow a
forecast up to 1.25 x the remaining cap. v3's "D fits when its forecast is at most 0.8 times the hard cap remaining
after those charges" agrees with item 2. The rest is v2's content: launch wall seconds from first spawn to last end,
battery pauses excluded, summed over every launch including timing and interrupted attempts (plan 9 "retries
included"). The 1.5 x limit applies to run-mode charges only, against the logged scoring forecast (plan 9 "1.5 x the
revised forecast"). At the earlier limit, dispatch stops, in-flight work is terminated (plan 9) and unfinished units
stay missing (plan 6.5). Per-worker seconds are diagnostics. As before, `prepare` time before the first spawn lies
outside a launch; log it beside the ledger.

### 18. AGREE
v3 keeps the substance both seats now accept: `prepare` runs on every anchor of the full-cap allocation first. The
timing list is the first 20 passing units in A4 item 8's cross-rule hash order. The forecast counts every allocated
unit, including refused ones. Sol's additions close three real gaps without loosening anything:
- It names the override of A4 item 8's literal "Time the first 20". This matters because the change can move D.
- If zero units pass, it reports a timing shortfall. It does not set D from an empty receipt, which matches item 3's
  "at least one selected scoring work unit".
- After a shrink, it runs `prepare` on newly selected anchors. The timing list stays fixed, so item 3's search cannot
  redefine the timing sample.

Binding the receipt to the scoring launch's host and worker count, and requiring scoring to use them, keeps item 4's
elapsed factor (planned worker count, batch wall seconds) valid for the run it prices. With item 20, a change of host
or worker count therefore needs new timing. That is conservative and fits plan 9's "No cap rises without a reviewed
amendment". "Full-cap allocation" is A4 item 8's own term. Consistent with items 3, 4, 17 and 20.

### 19. AGREE (I withdraw my r1/r2 text)
Plan 4.2 freezes "**Affordable**: cost <= cash" (line 216). Plan 6.2 says "legal and affordable" (line 312), and A4
item 1 says "no longer legal or affordable". The literal reading therefore checks engine legality and cash
separately. The engine's `spendable` is `dollars - bankrupt_at` (`action.rs:305-308`), which the buy, use and redeem checks use
(`action.rs:440-511`, `legal.rs:147`). Credit Card lowers `bankrupt_at` (`cards.rs:105`), so the engine allows
spending into debt. My v2 text folded affordability into `Game.check` and so read "affordable" more loosely than the frozen
definition. My reason for that reading in r1 was null identity: a recorded debt purchase must not be refused in a
null treatment while control takes it. Item 16 settles that by its own route, so the reason no longer holds.

Check against item 16, as the brief asks. Item 16 defines the null rule as rule and candidate None. It sends the null
treatment down the control's route and requires identical traces, results, exit cash and counters. v3's item 19
excludes "the control and item 16's null treatment" from the cash guard, so they take the control replay route
(engine legality only, which a refusal turns into "control refusal: first action" and an unsupported draw). The two
items agree. The cash guard applies only to a non-null treatment after a supported candidate sequence. A refusal
there goes to A4 item 1 (skip, continue the 6.2 route, counted in `refused_recorded`, item 6). It does not make the
pair unsupported. The free-reroll, current-price and missing-fact clauses agree with A4 items 1 and 6. RR78 and K12
keep their own frozen routes.

Could it change a score? Yes, in one case only. A non-null treatment refuses a recorded debit above displayed cash
that the control, which checks engine legality only, takes. A4 item 1 counts that refusal by rule, and plan 6.2's
"legal and affordable" requires it.

## Test follow-ups (not amendment text; for the tests-only child before the build)

These follow-ups add to my r2 list. They do not block the freeze.
- Item 19: the reference at `tests/test_round32_p2_stage2a.py:571-580` decides the treatment's recorded first decision
  with `g.check(a)` alone. Add the cash test (debit <= displayed cash, free reroll = no debit) for a non-null
  treatment only. Keep a null treatment (candidate None) on the control check. Add a Credit Card debt case: control
  buys into debt, the null treatment matches it, and a non-null treatment refuses under A4 item 1.
- Item 17: a cap-test case with the forecast just above 0.8 x the remaining cap that must not fit (this is v2's
  inverted reading).
- Item 18: a zero-passing-units case that must report a shortfall, and a shrink case that must leave the timing list
  unchanged.

A6: AGREE
