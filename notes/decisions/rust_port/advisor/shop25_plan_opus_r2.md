AGREE

# shop25 plan review, round 2 (Opus 5.5, high; council member beside Sol)

Plan reviewed: `notes/decisions/rust_port/shop25_plan.md` at **8ef1051c6** ("Sol r2 fixes"). That commit landed during
this review, on top of the briefed head 367412b3c. I read the full plan at 367412b3c, the removed lines of
`git diff 4579daca1 367412b3c`, and the whole diff 367412b3c..8ef1051c6, including `advisor/shop25_plan_sol_r2.md`.
The verdict applies to 8ef1051c6. Review was read-only: no games, no training, and only small `grep` and `python -c`
checks on one core.

**Verdict.** Every round-1 blocking item, Sol's and mine, is resolved, and so are Sol's two round-2 items. None of the
fixes makes the result invalid or uninterpretable, adds a gate that cannot be verified, or asks the build for
something it cannot do. The should-fix items below are text-only. Apply them at freeze; they need no round 3.

## BLOCKING

None.

## How each blocking item was resolved

| Item | What it required | Where the plan resolves it (8ef1051c6) | Holds? |
|---|---|---|---|
| Sol r1 B1, live reroll spec | Use the unique Reroll entry (type 5, no target) in the live base mask and the live `current_round.reroll_cost`, $0 included. Count free rerolls against the 5 and apply the floor to them. Assert isolation around scoring, not across the step. After the step, check: no episode end, exact debit, a refreshed shop area with disjoint ids, agent steps and blinds unchanged, the scripted flag restored, cap and base steps each +1. Re-resolve NextRound and run AO once. Fixtures for $0 and escalated prices. | §3 steps 3-4 and 7; test 2; test 6 | Yes. Engine checks: `reroll_shop` charges `current_round.reroll_cost`. `calculate_reroll_cost` sets the cost to 0 while `free_rerolls > 0`, so the live field is the amount charged. `reroll_body` removes the whole `ShopJokers` area and refills it. Only Flash Card reacts to `RerollShop` (`joker/batch_e.rs:196`). Sort ids come from the monotonic `sim.next_sort_id` (`snapshot.rs:1349-1360`), so the disjoint-ids assertion holds. `ActionType.Reroll == 5`. `Game.debug_set`, `debug_add` and `from_snapshot` exist, so a free-reroll fixture can be built. |
| Sol r1 B2, fail-closed records | Swap events under the `RAO` label, rerolls under `RR`. Boundary fields in both arms. The full-row k = 0 match. Per-reroll records. `rr_log` as a declared stream. Step reconciliation. | §3 Logs; §4 gates | Yes. The `RAO` label matches RB's precedent (`rust_scripted_shop.py:1442-1447`). `rao_log` already carries `step` and `blinds_done`. `state_hash()` is the same hash `isolation_state` uses. |
| Sol r1 B3, HURTS without the swap gate | All-deal interval always reported. HURTS at upper end < 0 whatever the exposure. Exposure gate on promotion only. | §5 verdict (1)-(5); routes | Yes. Labels are now consistent (`INSUFFICIENT SWAP EXPOSURE` in both places). |
| Sol r1 B4, identity coverage and manifest | Coverage of a reroll, a scoring attempt and a k >= 1 swap. Supplement deals. One owner per chunk. Reconcile at the cutoff, then whole-chunk reassignment. Linux fallback. | §6 Identity and chunk split; §2 order; §9 | Yes. The manifest is now on a tracked path. Sets are checked against the required lists, not just against each other. |
| Opus r1 B1, Bull and Bootstraps | No reroll while class C is held, with stop reason `cash_joker`. | §3 step 3; config pin `no_reroll_classes: ["C"]`; test 6 | Yes. |
| Opus r1 B2, Stage A harm stop and Stage B cost | Stop rule 4 at upper end < 0. The sizing record prints games and hours. The council confirms above N = 600. | §4 stop 4; §5 sizing | Yes. The 54-61 h Linux figure is right: 800-900 deals x 6 games x 326 s / 8 workers = 54.3-61.1 h. |
| Sol r2 B1, one floor | `floor = max(25, interest_cap)` in the condition, the pin, the records and test 2. | §3 step 3, Logs, pin; test 2; test 4 | Yes. `interest_cap` is exported at `snapshot["game"]["interest_cap"]` (`snapshot.rs:852`). It starts at 25 (`run.rs:77`) and vouchers raise it (`vouchers.rs:84`). |
| Sol r2 B2, completeness against exits | Expected firings derived from the driver's in-scope NextRound events. A fixture that removes the same firing from both arms. | §4 completeness gate; test 4 | Yes, and implementable. The driver writes the agent's NextRound event after the rule hooks (`rust_scripted_shop.py:1483-1486`), outside them. R/RR events come before it in the same exit segment, and AO's reorders are not in `events`. Each event carries `ante` and `phase`. Sol counted 8,764 of 8,764 exits matched in the shop21 control. |

## SHOULD-FIX (text-only; apply at freeze; no round 3)

1. **Use the Mac window while the council confirms N.** Any Stage B that runs at all plays at least the first 400
   deals (N >= 400). §5 makes the council confirm before any Stage B game when N > 600, so the Mac idles during that
   round. Fix: add to §5, "Once the sizing record is logged and identity has passed, the Mac may start chunks within
   964000-964399 while the council confirms. Nobody reads their outcomes until the verdict. If the council cancels
   Stage B, those games are labelled not counted." This leaks no Stage B information into the go/no-go.
2. **Say what "confirms" means.** Between 600 and 1,000, the council either confirms the computed N or cancels Stage
   B. It never chooses a smaller N. Add that sentence to §5 so Stage B cannot be re-sized after Stage A's AO contrast
   is known.
3. **Run identity earlier.** §2 puts the identity check after the sizing record. It could run right after the smoke:
   Linux plays its 20 LH games (about 15 min) while the Mac plays Stage A (about 8 min) and then its 20 LH games. That
   way identity is never on the critical path to the Mac's Stage B chunks. Reorder §2, or allow this order
   explicitly. Stage A on the Mac before identity is fine either way, because both arms run on one machine.
4. **Declare the tail chunks up front.** §6 says "50-deal chunks" but also "the Mac's last chunks before its cutoff
   are 10 deals each". The manifest is committed before launch, so it must already list those 10-deal chunks. Plan
   their boundaries from the smoke's measured Mac rate, in the same record as the sizing.
5. **Wording.** In §6, "Linux owns the experiment (plan, reviews, Stage A, ...)" contradicts §4, which runs Stage A
   on the Mac. Change it to "Linux coordinates", or drop "Stage A" from the list. The §5 Cost bullet still says
   "about 300 [worker-s] on Linux" and prices only N = 400, while §6 and the sizing bullet use 326 and 54-61 h. Use
   326 in the Cost bullet and point to the sizing bullet.
6. **Snapshot key name.** §3 step 4 says "`shop_jokers` area". In the snapshot dict `d` the key is
   `areas["shop_jokers"]`, which R already uses, but in `snap.raw` and the offer logs it is `shop_cards`. Name both,
   so the build asserts disjointness over the right list.
7. **Budget realism.** The build is large: the RR executor, two arms, a production guard, extra logging columns in
   both arms, and a checker with the completeness, prefix, identity, sizing and verdict logic. It will probably use
   most of the Mac window before 14:00 SGT. The plan's Linux fallback covers this, but the sizing record should
   expect Stage B mostly on Linux. At N of about 800-900 that means about 2.5 days. That is the council's call at
   sizing, and the N > 600 clause gives it that decision.

## What I checked

- The diff 4579daca1..367412b3c, the removed lines especially. No gate or control was dropped: the old k = 0 and
  prefix gates were replaced by stricter ones, the old -0.15 harm stop became the stricter < 0 stop, and the old
  exposure-first verdict was reordered as Sol r1 B3 asked.
- The diff 367412b3c..8ef1051c6 (Sol r2 fixes) and `advisor/shop25_plan_sol_r2.md`.
- Engine source at `score-api-023`: `shop.rs:197-234` (charge, refill, `RerollShop`), `cards.rs:402-421`
  (`calculate_reroll_cost`), `legal.rs:185`, the `free_rerolls` sources (Chaos the Clown at `flow.rs:99`,
  `cards.rs:117`; the D6 tag at `tags.rs:380`), the `interest_cap` export and its use in `round.rs:352`, and
  `next_sort_id` monotonicity.
- Project code: `replacement_rule.evaluate`, `execute`, `fire`, `in_scope` and `LOG_COLUMNS`;
  `rust_scripted_shop.isolation_state` and `event`; the R and RB hooks and the driver's event write
  (`rust_scripted_shop.py:1419-1486`).
- The Python API: `ActionType` values, and that `jackdaw._core.Game` exposes `state_hash`, `debug_set`, `debug_add`
  and `from_snapshot`.
- Consistency across sections at 8ef1051c6: one floor everywhere (§3, the pin, the logs, §7, tests 2 and 4), one
  exposure label, the deal ledger (§9) covering every block named in §§4-8, and the order in §2 matching §6.
- The cost arithmetic: 54-61 h for 800-900 deals on Linux, 2,400 games for N = 400 and the existing Mac estimate.
