# Sol council freeze check — v4

## Verdict

**AGREE — freeze v4.** All eight round-3 edits are applied as requested. No additional design change or weakened gate was introduced by the v3-to-v4 diff. This agrees to the plan's acceptance contract; it does not certify that any implementation or stage has passed.

Reviewer: **Sol (GPT-6.1-Sol)**. Line references below are to `notes/decisions/advisor/jackdaw_rust_upgrade_plan.md` v4.

## Per-item check

| Round-3 item | Finding | Exact v4 text and location |
|---|---|---|
| Sol r3-1: remove the encoder-only wrong-value exemption | **APPLIED** | Lines 332–334: “anything else, including an upstream correction of a feature value that was wrong in 42404f6, is reproduced project-side to 42404f6's value, even if the old value was wrong”. Lines 331–332 retain only admitted rule-fix or necessary Aura exemptions; lines 335–337 require an explicit owner amendment before passing and retain full observation gates. The overview (54–55, 68–70) and section-14 responses (527, 533) are consistent. |
| Sol r3-2: full bounds-result parity regardless of consumers | **APPLIED** | Lines 209–211: “Parity holds for every field `Scorer.bounds` returns” and “whether or not a current caller reads it”. Lines 221–224 require the “`normal` 8 Lucky fixture”, recognise “another local compatibility route”, and state that any combination without an exact route “blocks Stage 2's gate”. The consumer-conditioned waiver is removed. |
| Opus r3-1: Bull/Bootstraps buffer correction and its affected-board gate; Lucky combination | **APPLIED** | Line 117: “Pre-named candidate (Opus r3-1): Bull and Bootstraps count `dollar_buffer`.” Lines 118–125 provide source paths/lines, the Bull/Gold-seal reproducer and the requested gate: “totals must be bit-equal; then Rust's own bounds must contain Rust's real plays (part C) and equal the extreme board edits.” Lines 234–235 specify “Python's money, plus the in-hand earnings under the admitted `dollar_buffer` rule fix”. Lines 217–224 recognise score changes from Lucky money, require Lucky with Bull or Bootstraps at three Oops and its parity-input count, and predict an owner question unless an exact route is found. |
| Opus r3-2: withdraw encoder wrong-value exemption | **APPLIED** | Same operative correction as Sol r3-1, lines 329–338. Section 14, line 533, explicitly says “the wrong-value class withdrawn by Opus in round 3 and removed in v4”. |
| Opus r3-3: frozen live-RNG users and process-wide NOPEEK counter | **APPLIED** | Lines 188–193 list scripted players/readouts, including every lookahead node, and require “the same, never-advanced copy of the live RNG”. Lines 194–201 specify the process-wide counter, all three consumption points, reset/base semantics and the `seed_base + k` special case. Lines 201–202 require the non-panel Stage 2 seed-sequence comparison “call for call”. |
| Opus r3-4: BoardSequence restoration, carry allowlist, RNG comparison and all end-of-round handlers | **APPLIED** | Lines 287–293: “The carried set is an explicit allowlist: playing cards by `sort_id`, joker dicts, and Python's `SEQ` streams”, with frozen targets and other fields restored before every hand. Lines 301–303 require “every joker's `end_of_round` handler plus perishable and rental processing”. Lines 310–314 compare the keys Python drew and require “any other stream the Rust round end touched is restored before the next hand and listed with its source line”. This comparison restriction is the requested correction, not an extra waiver. |
| Opus r3-5: passive-operation preconditions | **APPLIED** | Lines 259–263 require “the held joker sold in place” with no duplicate and strip Eternal “On the throwaway only”. Lines 267–270 explicitly cover debuffed and `added_to_deck` candidates: “a difference is a mismatch that goes to the owner unless a named rule fix covers it”, outside the generic refusal case. Existing all-joker/output gates remain at lines 273–275. |
| Opus r3-6: enumeration helpers, patched globals and target-info gate | **APPLIED** | Lines 357–360 require copies of “`_card_actions`, `_cached_card_actions` and 42404f6's `_subsample`” using the numpy generator and require seams to “patch the globals the copy reads”. Lines 361–365 require the old legal-card set, target-info comparison “for every targeted consumable”, and matching enumeration call count/order. |

## Anything else

None. The remaining diff consists of version/history, overview and response-table updates that describe these edits. In particular, the buffer correction remains an individually admitted rule-fix candidate with evidence, not a general extra exception; the Lucky feasibility problem still blocks without an exact route; and encoder-only fixes require reproduction or an explicit owner amendment. Section 15 accurately records the eight edits.

Reviewed the freeze brief, both complete round-3 reviews, v4 and the full diff from `e822d3e`. This was a plan-text compliance check, not another design round. No runtime probes, game seeds, training, evaluation, upstream actions, commits or delegation. Only this output file was written.
