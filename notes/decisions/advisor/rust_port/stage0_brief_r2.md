# Council review, Stage 0 round 2: spike and freeze of the jackdaw Rust port (balatro_rl)

You are one of two independent reviewers (the other is a different model, in parallel, same brief). Stage 0 passes only
when both say AGREE with no open objection. Every objection cites file:line, an output file, or a command you ran.
This is round 2 of at most 3; what is still disputed after round 3 goes to the owner.

## Start here

1. Read the round-1 brief `notes/decisions/advisor/rust_port/stage0_brief_r1.md` (context, read list, limits all still
   apply) and both round-1 reviews: `stage0_sol.md` (GPT-6.1-Sol: OBJECT, blocking 1-2, refinements 3-5) and
   `stage0_opus.md` (Claude Opus 5.5: AGREE WITH CHANGES, blocking 1-2, refinements 3-9).
2. Then read the updated report `notes/decisions/rust_port/stage0.md` (commit 9a1170d) and the new item reports below.

## What changed for each round-1 objection

| Objection | Change | Where |
|---|---|---|
| Sol 1 (BLOCKING): `BoardSequence` lacks the full-deck readers, changed tallies, non-Glass destruction, Cloud 9 shattered 9 | (x) round 2: 20 boards, readers alone and combined, Vampire/Midas (route F + License fallback), Sixth Sense (route D, the only non-Glass destroyer, cited inventory), Cloud 9 (route C `nine_pad`; the brief's shatter-proof idea failed with Glass Joker and is rejected), route H; no rank change in sequence play (cited). (x) round 3: the 8 context readers the audit found untested on BS (Stencil, Swashbuckler, Abstract, Blueprint/Brainstorm, Throwback, Fortune Teller, Loyalty, Card Sharp), route L. Controls per route; rounds 1-2 reproduce | `rust_port/stage0/x/report_r2.md`, `report_r3.md`; outputs `x/out/batch_r2_n16.txt`, `controls_r2_n16.txt`, `tally_r3_n16.txt`, `fire_r3_n16.txt`, `controls_r3_n16.txt` |
| Sol 2 (BLOCKING): C3 route domain not closed (`max_size` is hand_size + 6, not 14) | deckvalue round 2: size = `min(hand_size, pool)` (the + 6 never binds; lines cited); hand-size source table: <= 18 with distinct jokers, unbounded with duplicates; grid pc 0-51, size 8-52, 6 cases: 309,477/309,477; License crossing 16 exact with `extra = 1`; first failing board Stone 18 / size 19 (Python 13432, Rust 13433, 64/2,552); round 1's "at most 14" retracted | `rust_port/stage0/deckvalue/report_r2.md`; `deckvalue/out2/`, `out2c/` |
| Opus 1 (BLOCKING): raise the C3 owner question now | Raised with the round-2 facts and **answered by the owner** (decision 3: stand-in joker at Python's exact value where its per-board check passes, else Rust's value, logged with its count; applies at Stage 3) | `stage0.md` "Owner decisions" 3, "Owner questions raised at this gate"; TSV row "Owner decision 3" |
| Opus 2 (BLOCKING): frozen-field reader audit | Audit table, Classes A-E, one row per reader, per caller (C1, LA, DM, BS, DV); tests where a caller lacked evidence: C1 29,521/29,563 (42 = `dollar_buffer`), LA 2,754/2,754, DM 2,739/2,739; your `rd_*` boards regenerated durably (your Swashbuckler boards had `sell_cost` 0 and did not fire; fixed with `set_cost()`, now fires 799/799); new rule-fix candidate: Stencil/Swashbuckler count debuffed jokers in Lua and Rust, not in 42404f6 | `rust_port/stage0/readers/report.md`, `readers/out/` |
| Opus 3: Tarot kinds; `UseConsumable` | 8 more kinds durable: 115,577/115,577 (15/15 valued kinds); `UseConsumable` after-Tarot check and Fortune Teller on C3 listed as Stage 3 obligations | `readers/report.md`; `stage0.md` "Stage 2/3 obligations" |
| Opus 4: Bootstraps line | rule-fix table cites `batch_b.rs:199-205` | `stage0.md` rule-fix table |
| Sol 3, Opus 5: bounds prefix, zero roll, two-Oops | Stage 2 obligations (size the search to the board's worst case or assert advances; fail closed; zero-roll assert; `normal` 4 fixture; total-only control labelled) | `stage0.md` obligations |
| Sol 4, Opus 6: G12/G40 evidence, G182/G09 unconfirmed | marked in the rule-fix table; completing G12/G40 rows is required before any admission | `stage0.md` rule-fix table, obligations |
| Sol 5: summaries vs measured scope | status rows, case table, (ix) estimate, Lucky combo, Tarot and Oops wording reconciled (commits 5ed917c, 9a1170d) | `stage0.md` |
| Opus 7: (x) named routes | routes F, D, C, H, L named and measured | (x) round 2-3 reports |
| Opus 8, 9: (vii) scope; `hand_pool` | obligations list | `stage0.md` |
| Both: edit (e) | recorded as accepted by both, with Opus's conditions | `stage0.md` compatibility section |

## Disclosures

- The helper harness refused report writes; the coordinator saved `x/report_r2.md` verbatim and `x/report_r3.md`,
  `readers/report.md`, `deckvalue/report_r2.md` lightly condensed (every number and line kept). Outputs are on disk.
- deckvalue round 2 used one walk state (seed 700103); the failing board is constructed; its reachability needs duplicate
  hand-size jokers and a sixth joker slot. The stand-in route is prototyped on 5 boards only and is not identity-safe
  (rarity 3 vs 2; Baseball Card, Blueprint/Brainstorm); the owner's decision makes it conditional on a per-board check.
- Loyalty Card and Card Sharp behave differently from live play in both engines' `BoardSequence` (frozen `hands_played`;
  no `played_this_round` reset); both agree; the port keeps 42404f6's numbers.
- New rule-fix candidate (debuffed-joker counting) and a side finding (Valuation's cache keys on `(chips, mult)` only).

## Questions

1. Are your round-1 blocking objections resolved? For each, say resolved / not resolved, with evidence.
2. Gate: with the owner's decision 3 recorded, is every Stage 0 case now exact by a stated route or an owner question
   (raised; here answered)? Name anything still missing.
3. Does the distinct-joker tier argument hold (hand-size source table; `size = min(hand_size, pool)`; pc + 1 <= size)?
4. Is the Stencil/Swashbuckler debuffed-joker difference correctly classed as a rule-fix candidate (Lua lines), and its
   reachability (Crimson Heart only) right?
5. Are the new `BoardSequence` routes (F, D, C, H, L) sound and faithful to plan section 3 (no live RNG copied into
   sequence boards, frozen fields reproduced, nothing approximate)?
6. Verdict: AGREE / AGREE WITH CHANGES (exact changes) / OBJECT (blocking). Separate blocking from refinements that later
   stages can settle under their own gates.

## Limits and output

As round 1: read-only except your output file; no commits; at most 1 core (`taskset -c 6` Sol, `taskset -c 7` Opus); check
`uptime` first; never game seeds 100000-100299 or 200000-200029; no training, panels, `reevaluate.py`,
`scripted_shop.py --record`, nothing under `data/`; nothing upstream. Write to OUTPUT_PATH (Verdict; Objections numbered,
BLOCKING or REFINEMENT, evidence, exact change; Answers 1-5; What you verified). Reply with the verdict and objections in
under 40 lines. If your harness refuses the write, put the full review in your final reply.
