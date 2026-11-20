# Round 28 plan council, Sol seat, round 3

DISAGREE on the freeze as written. Reviewed plan SHA-256 `0e7138790ff9e8c735628200916a8060ea2568471f65c6f6ea3769312ac97ba9` at `6d7741da1`.

## Q4b

ACCEPT. At a fixed sizing target of +0.20 percentage points, more discordant pairs can raise the variance by deal and push sized N past 2,000 even as net gains increase. The cap lets a strong pilot lead to a useful fresh test within budget. The five-trade minimum per copy, the fresh HELPS gates, and the single final readout still apply. The sizing record discloses the nominal power at the target when N exceeds the cap.

## Round 2 blockers

1. **B1, cleared.** Section 3 requires nonnegative raw cash immediately before and after each B1 step, checks the sale credit and live buy price, and invalidates a failed check or half-swap.
2. **B2, cleared.** Section 4 applies the named timing exclusions recursively, requires every declared stream, checks pins separately, and fixes the acquisition and retention cutoff. The test order, paired supplements, smoke stop, and Stage 1a gate match r2. The leftover wording in section 3 is editorial because section 4 explicitly governs its comparisons.
3. **B3, partly cleared.** The boss check is scoped to exit-23 pairs. All Stage 2 controls must pass validation before list derivation, and the readout and zero-fill order match r2. The empty-list completion condition still conflicts with the new list rule.
4. **B4, partly cleared.** Stage 1 bypasses the legacy refusal only with verified permission for the two arms and committed pairs. The smoke is s1-only, both arms, with a committed full B1 list outside measured N_run. Panel precheck, worker validation, and the smoke and panel B1 manifest requirements are present. Stage 2 permission depends on a record whose runtime estimate depends on the smoke it authorizes. The rewritten paragraph should also restore r2's explicit refusal of all other arms in the fresh ranges.

## BLOCKING

1. **Section 7, empty Stage 2 chunks.** The list rule starts no treatment job for an empty list. The gates still require both jobs to finish. The current list parser refuses an all-empty list. Replace the sentence ending with “carry the frozen build head” with:

   > Each chunk counts only after its control job passes validation and its committed treatment list matches the independently rebuilt list. For a nonempty list, require the treatment job to pass all gates on the same machine, wheel, and frozen build head as the control. For an empty list, verify the committed empty-list hash and zero treatment games. The validated control and empty list complete the chunk.

2. **Sections 7 and 9, Stage 2 launch order and admission.** The sizing record is required before the first smoke game, yet the same record must include a smoke-based estimate. Split the timing estimate from the immutable admission record. Replace the last sentence of go-rule item 5 with:

   > Before any Stage 2 game, commit the sizing record with the go decision, s1, N, N_run, actual pilot trades per copy, the per-copy trade projection, and a provisional Mac-hours estimate using Round 27 timing and the frozen skip rule. After the smoke passes and before the first measured chunk, log a separate runtime estimate using only the smoke timings and the frozen skip rule. Keep the committed sizing record and measured deal list fixed.

   Add to section 9 after the Stage 2 experiment permission:

   > Reserve both Stage 2 ranges at panel precheck and worker entry. Admit only LH2RR78AOa4 and LH2RR78B1AOa4 under the applicable Stage 2 permission. Verify the strict head manifest, the committed sizing record hash, and every applicable treatment list hash before passing admission to worker entry.

## SHOULD-FIX

- In section 3, change “`rr_log` stays byte-identical” to “the B1 continuation leaves RR78's firing rows untouched.” State explicitly that equality across runs uses section 4's comparison rule. Include `b1_track` in the section 3 list of treatment-only streams.
- In section 7, replace “Going on pilot data cannot raise false adoption” with “Under the stated null assumptions, the fresh test controls the false-adoption rate conditional on the pilot and fixed N_run. Opening more confirmations can increase the unconditional chance relative to stopping at the pilot.” Describe the variance increase as possible because the placement and signs of flips within each deal also matter.
- State that a zero Stage 2 scorer denominator passes the ceiling and is printed as zero attempts. The fresh exposure rule still precludes HELPS with zero trades.
- In “Changes from r1,” remove the stale claim that only a low-variance, one-sided pilot opens Stage 2. In section 8, attribute a positive pilot stop to the fallback budget rule only when that rule is what stopped it.

## Checks run

- Fast-forwarded from `37b8eef49` to `6d7741da1` from `origin/jackdaw-rust-upgrade`. Verified the plan hash, read the r2-to-r3 diff and both r2 reviews, and ran `git diff --check aaee3474b..HEAD`.
- Read the cash and retention paths in `replacement_rule.py`, the timing and identity comparison helpers in `shop25_check.py` and `round27_check.py`, and the list parser and admission checks in `rust_shop_panel.py` and `rust_scripted_shop.py`.
- Used the requested Python at nice 19 in a single process. Checked the conflicting clauses and recomputed sizing on synthetic zero-filled pilot outcomes with one gain per affected deal. Adding gains increased sized N past the cap. No games, code edits, or commits.

VERDICT: DISAGREE
Q4B: ACCEPT
