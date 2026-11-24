PHASE 1: DISAGREE
PHASE 2: AGREE

# Round 32 plan council, Opus seat, round 3 (the last)

Written 24 Nov 2026 by the Opus seat (claude-opus-5-5, high) against `round32/plan_council_brief_r3.md` and
`round32_plan.md` (DRAFT v3, branch `round32`, head d76e2d023). Read-only: no code edits, no commits, no games.
Diagnostics ran on Linux under `nice -n 10 taskset -c 2-3`, with scripts and output in `/tmp/round32_plan_opus_r3/`.

Phase 1 has one blocking item, P1-1. It is a v3 delta: the lossless split, read literally, cannot pass. Applying its
text verbatim resolves my objection. With it applied, I agree to the Phase 1 freeze, and the build and Phase 1 can
proceed under the brief's fallback. Phase 2 has no blocking item. Its should-fix items below each come with verbatim
text.

## 1. Blocking items

### P1-1 (Phase 1). The listed hidden part does not complete the public part, so the 5(c) lossless check cannot pass

Section 3.2 item 4 defines the artifact as two parts. The public part is "section 2, an allowlisted schema". The
hidden part is "RNG, run seed, deck order, hidden targets, raw pool flags". Section 5(c) and the build's minimum tests
then require "every artifact record's public and hidden parts reassemble to the trace hash at its step". The hash
covers the whole canonical snapshot (`phase0_code.md` G1).

The snapshot holds fields that neither list names. I read one archived snapshot
(`archive/round24/replay_c2/exits/952000.json.gz`) and found these, among others:
- `sim.next_sort_id`, `sim.pending_deck_bottom`, `sim.shop_d6ed`, `sim.shop_free`, `sim.pending_tag_packs`,
  `sim.tag_history`, `sim.last_score`, `sim.hand_last_poll_size`;
- `sets.used_jokers`, `sets.banned_keys`, `sets.bosses_used`;
- `starting_params`, `consumeable_usage`, `round_bonus`, `current_round.voucher`.

`phase0_code.md:262-265` names some of these as hidden. Built as written, the lossless check fails on every record.
A failed coverage check stops the artifact field, and with it every Phase 2 state.

A builder who fixes this alone has two options, and both are bad:
- Add the fields to the hidden list, which changes frozen text.
- Widen the public allowlist, which can leak hidden state such as `pending_deck_bottom` and `used_jokers` into scorer
  inputs.

The rule has to say which way an unnamed field goes.

**Replacement text.** In section 3.2 item 4, replace "Two parts in separate files: **public** (section 2, an
allowlisted schema) and **hidden** (RNG, run seed, deck order, hidden targets, raw pool flags)." with:

> Two parts in separate files that partition the snapshot: **public** (section 2, an allowlisted schema) and
> **hidden**, every snapshot field the public allowlist does not name. The hidden part includes at least the RNG, the
> run seed, the deck order, the four per-round targets when their joker is not held, `sets.used_jokers`,
> `sets.pool_flags`, `sim.next_sort_id` and `sim.pending_deck_bottom`. A field goes to the public part only if the
> allowlist names it. A field the allowlist does not name goes to the hidden part, never to the public part. Where
> section 2 makes only part of a field public (the pool's contents but not the deck order; a per-round target only
> while its joker is held), the rest of that field is hidden.

In section 2, at the end of the **Hidden state** bullet, replace "and the raw pool flags (Q5 agreed by both seats)."
with:

> the raw pool flags, and every other snapshot field outside the public allowlist (Q5 agreed by both seats).

This changes no Phase 2 mechanics. Section 6.1 already rebuilds private simulator fields from public state and fixed
defaults, and its build gate tests that the hidden partition does not change results.

## 2. My round 2 blocking items

- **N1 (an RR78 first action replayed and recomputed; R's seed): RESOLVED (Phase 2).** v3 takes Sol's R2-2 and R2-3
  text (Q13a, Q13b; section 3 below). The ambiguity is gone: the control executes the recorded next RR78 decision, and
  the treatment attempts it under RR78's checks. The seed is stated. The second replay check, from the reconstructed
  public state, is in. There is one remaining gap, for trades: R's $25 reserve is not among the treatment's checks
  (should-fix S1).
- **N2 (K13 zero by construction under V): RESOLVED.** The Phase 1 half is the retrospective "visit the baseline
  leaves with a joker slot still free" label in 4.3. The Phase 2 half is the "K13's qualifying visit" bullet in 6.2.
  Under Q13a, a related bias, expected to run against K13, is now built in at exit anchors. It cannot create a pass, so it is a
  disclosure (should-fix S2).
- **N3 (K12's treatment ran S32 before its exit): RESOLVED (Phase 2).** In 6.2, K12's exit goes straight to the exit
  sequence with no S32.
- **N4 (the no-slot rule): RESOLVED (Phase 2, section 6.5 roster).** I accept Sol's narrower W_1, which counts
  "certainly triggered" winners only and drops my "plus those whose first actionable decision is unknown". W_1 only
  decides which rules get slots. Admitting a rule that cannot pass wastes slots but cannot produce a false pass,
  because section 7 still counts every possibly triggered winner as fully at risk. The cash-voucher exception is gone.
- **Round 2 should-fix 1-8:** all carried, in 6.2 kind (c), the replay-set stop-reason coverage, the early adapter
  checks, the "not scored (horizon)" label, the AUC de-duplication, the L_V tiers, the early-row status and the
  `r_bare` correction. `facts/r_bare.py:13` now takes `sellable` from `SellCard(area='jokers')`.

## 3. Q13a and Q13b

- **Q13a: AGREE with v3 (Sol's text).** The control's first RR78 decision is the recorded one. On the reconstructed
  state the public shelf, cash, interest cap and reroll price equal the recorded ones, so the control reproduces the
  baseline's decision exactly, with no seed. The treatment attempts the same decision under RR78's checks, which is
  the insertion estimand both seats accepted in Q8. RR78's firing state is the reroll count `k` only: `fire_rr` loops
  on `k` with fixed seeds, at most one swap per exit (`replacement_rule.py:1487-1553`). So "continue from the arm's
  state and reroll count" is complete. Two consequences need text: R's reserve for a recorded trade (S1), and K13 at
  an exit anchor (S2).
- **Q13b: AGREE with v3 (Sol's text).** Under Q13a the surrogate seed touches only decisions the adapter computes.
  Those are later RR78 evaluations on shelves the analysis RNG draws, plus the treatment's fallback on the anchor shelf.
  Any seed of R's estimator is one draw of the same randomized policy, and both arms share it. `Estimator` seeds
  `np.random.default_rng(deal*100 + visit)` and reduces the board seed mod 10^6 (`:281`, `:300-303`), so a 64-bit
  surrogate integer works. There is one residual, in the treatment's fallback on the anchor shelf: the control's
  decision there came from the original seed and the treatment's comes from the surrogate. How often that
  fallback happens is unmeasured, and the table already reports it ("how often the treatment cannot execute the
  subsequent baseline action"). The seed difference adds noise in no known direction. It is not blocking.

## 4. Should-fix items (verbatim text; none blocks)

**S1 (Phase 2). The treatment's recorded trade must pass R's reserve, and the reroll gate should be named in full.**
Section 15 says Opus N1's "the treatment never takes a step RR78 refuses" was taken. For a trade, v3 checks only
whether the legs can be executed. R refuses any trade that leaves cash below its $25 reserve (`Config.reserve = 25`,
`replacement_rule.py:94`; the check is at `:384`). After a K11 voucher, the treatment could complete the recorded trade
below $25. This biases E downward, so it cannot create a pass. In section 6.2 "RR78 at the anchor", replace "The
treatment attempts the same decision after the rule action under the same checks on the treatment's own state" with:

> The treatment attempts the same decision after the rule action under the same checks on the treatment's own state:
> for a reroll, RR78's reroll gate (`reroll_stop`: cash_joker, cap5, illegal, floor); for a trade, both legs
> executable as recorded and cash after the trade at or above R's reserve of $25 (`replacement_rule.py:94`, `:384`)

**S2 (Phase 2). K13 at an exit anchor: the treatment executes RR78's recorded free-slot stop.** At a kind (a) exit
proposal with a free slot, R returns `free_slot` (`:456-457`) and RR78 stops with "outcome" (`:1526-1527`).
`facts/board_full.out` shows 300 such evaluations in the sample. Under Q13a, the K13 treatment buys the joker and then
executes that stop, so RR78 never evaluates the now-full board in the treatment's qualifying visit. The bias is
expected to run against K13 (reasoned, not measured). Add to the "K13's qualifying visit" bullet in section 6.2:

> Where K13's anchor is an exit proposal whose recorded first RR78 decision is the free-slot stop ("outcome"), the
> treatment executes that stop after its purchase, so RR78 never evaluates the filled board in the treatment. The row
> reports the share of K13's sampled loss weight and winner weight at such anchors. A K13 E below the floor carries
> the reason "treatment keeps the recorded free-slot stop" beside "Phase 2 effect below the floor".

**S3 (Phase 2). Run check 2 at every R evaluation of the 20 anchors, not only the first.** In the archive, only 8 of
the 20 anchors' k = 0 evaluations reach R's estimator, and only 1 of those trades (980849, visit 14). Over every k,
29 of 49 evaluations reach the estimator and 5 trade (`/tmp/round32_plan_opus_r3/anchors_k.py`). Three anchors are
`free_slot` returns, which test nothing. Under Q13a the adapter's work in scoring is the later evaluations, and their
kind (b) artifacts are captured anyway, so Phase 1 does not change. In section 6.2 "Replay gate", replace the
**Check 2** sentence with:

> **Check 2**: at every R evaluation k of the 20 firings, from the reconstructed public state of that evaluation's
> decision point (section 6.1; the kind (a) exit proposal for k = 0, the kind (b) point for k >= 1), with the original
> deal seed (checker only), the adapter gives the same R evaluation (outcome, eligible pairs, chosen pair) and the same
> next stop or step as recorded. In the archive these are 49 evaluations, 29 reaching R's estimator and 5 trades.

**S4 (Phase 1, wording). Firing records per evaluation.** Section 3.2 item 3 says "next decision per firing", but
6.2 and 5(c) say "each next decision". In section 3.2 item 3, replace "RR78's stop reason, firing key, reroll count and
next decision per firing" with:

> RR78's stop reason and firing key per firing, and the reroll count and next decision at each R evaluation k

**S5 (record). Stale Q8 line.** Section 13's settled Q8 says "RR78 first actions are computed, N1". That contradicts
6.2 as v3 wrote it. Replace "(Sol accepted the insertion estimand; RR78 first actions are computed, N1)" with:

> (Sol accepted the insertion estimand; the control executes the recorded first RR78 decision and the treatment
> attempts it under RR78's checks, Q13a)

## 5. Premises verified

1. **The replay list reproduces.** `facts/rr78_replay_list.py` on `lists/sample.tsv` gives a file byte-identical to
   `lists/rr78_replay20.tsv`. Its sha256 is a4e2feee505a325e997b533972cd9fef2827e3029265a3755c8ad0bd64ad07a9, as the
   plan prints. The script finds 14,613 firings with six stop reasons (cap5, cash_joker, floor, illegal, outcome,
   swap), and cash_joker and illegal replace run order 1, visits 23 and 22. `sample.tsv` and `identity30.tsv` also
   match the printed hashes.
2. **Anchor content** (run, `anchors_k.py`, archive `rr_log`):
   - 20 firings with 49 evaluations, 29 of which have `preflight_ok > 0`;
   - 8 of the 20 k = 0 evaluations reach the estimator;
   - 5 trades, at k = 0, 1, 1, 1 and 2;
   - 3 `free_slot` k = 0 returns.
   This is the evidence for S3.
3. **RR78's firing state** (code read). The loop carries only `k`, fixed seeds and one swap at most
   (`replacement_rule.py:1487-1553`). The gate order is cash_joker, cap5, illegal, floor (`:1389-1400`). A free slot
   gives "outcome" with no reroll (`:456-457`, `:1526-1527`). R's reserve is 25 (`:94`), checked on `dollars + sale - cost`
   (`:384`).
4. **The estimator seed accepts a large integer** (code read): `default_rng(deal*100 + visit)`, board seed
   `(seed % 10^6) * 1000` (`:281`, `:300-303`).
5. **The snapshot has fields outside both artifact lists** (read). Top level, `sim`, `sets` and `current_round` keys
   of `archive/round24/replay_c2/exits/952000.json.gz` (P1-1). `phase0_code.md:262-268`: `to_dict` and `from_dict`
   round-trip to an equal hash, so a lossless split that is the complement of the allowlist is feasible.
6. **The probe outputs match the plan's text.** `facts/r_seed.out`: raw equals reconstructed in 87 of 87; 52 of 87
   are unchanged at seed+7, and the choice differs in 4. `facts/r_bare.out`: 87 states, 0 errors.
   `facts/board_full.out`: full board 95.7-99.5% at Antes 4-8, `rr_out_free_slot` 300.

RECOMMENDATION: Apply P1-1 verbatim (the hidden part is the complement of the public allowlist), then freeze Phase 1 and item 8's contract and start the build; freeze the Phase 2 protocol now, with should-fix S1-S5 folded in as written. With P1-1 applied, both verdicts are AGREE from the Opus seat.
