# Round 33 Step 1 plan council, Opus seat, round 2

Written 26 Nov 2026 by the Opus seat (claude-opus-5-5, high), a fresh reviewer. The round 1 Opus note was input, not
memory.
- **Read:** `round33/plan_brief_r2.md`, `round33/plan_brief.md`, both round 1 seat notes, `round33/step1_prereg.md`
  (v2), the facts note with its "Corrections after plan council r1", `round33/lever_decision.md` (caps), and the code
  cited below.
- **Ran:** one read-only scan of the C2-O archive on Linux, 1 core, script `/tmp/round33_plan_opus/bias.py`.
- **Advisor:** the built-in advisor tool (Fable) was consulted twice, before writing and before finishing. Its bias
  check was run here, and its notes below were checked against the code and the prereg text.
- **Vote:** no blocked item. Points 1-3 are accepted, with non-blocking notes on how to fold point 1 into v3.

## 1. Round 1 blocked item: applied as meant

**I3 is applied as I meant it.** v2's I3 row (section 4) and the "R guard exit" term (section 1) carry my replacement
text, and the remainder sentence is gone. I checked the following:
- **The guard.** b1's R call (`rust_scripted_shop.py:2133-2134`) requires `ctrl.rao`, `decision is None`, a snapshot,
  the agent's action being `NEXT_ROUND`, and `rao.in_scope(phase, snap.d)`. `in_scope` means phase `"shop"` and Ante
  4-6 (`replacement_rule.py:81,83,208-209`). That matches v2's "R guard exit".
- **b1's side is readable.** `rao_log` rows carry `visit`, `sell_sid` and `buy_sid`, plus `events_before`
  (`replacement_rule.py:147-155`). This supports Sol's point that the `events` rows lack the ids.
- **Failure handling.** "Both sides equal, or neither", with a missing partner counted as a failure that leaves (a) and
  (b1) unresolved (section 4), is the exact check.

My round 1 non-blocking notes are also in v2:
- the non-chosen readout is dropped;
- the head is named at freeze;
- C1 corrects the mask fact;
- `m` is built as the network builds it, or asserted equal (section 3(a) step 2).

## 2. Point 1: the Mac as launch host

**Accept the coordinator's text.** Three clarifications should go into v3 (non-blocking):

- **Define games/s as a price, not a batch throughput.** Write: "an arm's games/s on a host = the launch worker count ÷
  I0's mean end-to-end worker-s per game for that arm on that host at that worker count". I0 plays 24-60 games. On 15
  workers, the wall-clock throughput of that batch is set by its slowest games, and it would understate the rate badly.
  v2 already prices I0 in worker-s per game (sections 4 and 9), so this only makes point 1 use the same unit.
- **The Linux rate cancels.** Linux cap x Linux rate = Mac cap x Mac rate. "The converted cap covers its full game
  count" therefore holds exactly when the Mac, at I0's Mac price, would finish the arm within its own cap. The Linux I0
  price only sets the Linux time cap the watchdog enforces.
  - Without a Mac I0, b1 cannot run on Linux at either pinned reference: 14,560 games at 11/6.8, or 13,750 at 11/7.2,
    against 15,000.
  - b2 cannot run on Linux either (7,333 against 7,500).
  - (a) can (2,829 against 900).
  - Say this in the text, so nobody reads the Linux route as a live option for b1 when the Mac never measured.
- **I0's game choice biases its price upward, but only a little.** I0's games are picked to show an agent sale,
  purchase, reroll and AO swap, then extended until R trades appear, so they are mostly games that reach Ante 4.
  - **Scan.** In the C2-O archive (Mac-measured `seconds`, six P copies, 2,000 games each), games with at least 9
    blinds beaten cost 1.06-1.08 times the all-game mean. This holds raw and with games over 3x the median removed
    (pause contamination):

    | Copy | Mean s per game, all games | Mean s per game, at least 9 blinds | Ratio |
    |---|---:|---:|---:|
    | p1_s1 | 5.45 | 5.79 | 1.063 |
    | p1_s2 | 5.36 | 5.70 | 1.064 |
    | p1_s3 | 5.15 | 5.51 | 1.070 |
    | p3_s3 | 5.22 | 5.61 | 1.076 |
    | p5_s2 | 5.49 | 5.86 | 1.067 |
    | p5_s3 | 5.30 | 5.71 | 1.079 |

    About 90% of games reach Ante 4 (1,763-1,820 of 2,000). "At least 9 blinds" is a proxy for I0's selection, which
    is not fixed yet. b1 still fits at W=15 for any selection ratio up to 1.25 (9.0 ÷ 7.2), so a stricter choice has
    headroom.
  - **At W=15** the upper b1 price becomes about 7.2 x 1.08 = 7.8 worker-s, under the 9.0 that fits. The bias does not
    block b1 there.
  - **At W=11** the bias pushes b1 further past its 6.60 limit. Section 9 already discloses that b1 is not expected to
    fit at W=11.
- **Worker count (operational line for the run thread).** The Mac's `machine.py` printed 11 workers on 25 Nov (10.4 GB
  available; facts 5.4), while C2-O ran at 15.
  - At 11, b1 is expected not to fit, so it waits, and the 72 h clause can make it unresolved.
  - The run thread should launch b1 when `machine.py` gives at least the worker count at which I0's b1 price fits:
    W >= 15,000 x price ÷ 9,000 s, which is 12 workers at 7.2 worker-s and 13 at 7.8. C2-O ran at 15.
  - That count goes in the mac-claim row.
- **The 72 h clause** is new and conservative: it leaves an arm unresolved sooner than an open wait. Accept. Its clock
  starts at the freeze log row.
- **Places the fold must touch, so the frozen text has one host rule:**
  - section 7's "Linux conversion" bullet;
  - section 8's Host bullets and its "Mac power rule" paragraph. It still says "With no answer or a no, run on Linux".
    Under point 1 that holds only for an arm whose converted cap covers its games: (a) always; b1 and b2 only with a
    Mac I0 price.
  - section 9's last two cost bullets;
  - the Q5 and Q6 rows;
  - the "Before the freeze" line.

## 3. Point 2: Q5's b1 reference

**Replace 11/6.8 with 11/7.2** (the repriced upper end, so the conservative one), or drop the pinned b1 and b2
references and say plainly that without a Mac I0 only (a) may run on Linux. Under point 1 the value decides nothing:
b1 is refused on Linux at either value (section 2). Either text is fine. Non-blocking.

## 4. Point 3: a chosen-pair mask rejection stops the run

**Accept.** By code it cannot fire. Under AO1C the policy mask equals the base mask on types 8 and 9 (round 1 section 2;
facts C1). R's preflight also runs the sale and the buy on a throwaway game (`replacement_rule.py:31,392-397`), so a
live refusal after a pass is an engine or shadow defect either way.

Stopping is the conservative text. It applies at every exit the shadow evaluates, including non-qualifying and Ante
7-8 exits, and that is correct, since a firing anywhere is a defect.

One note for the run thread: I0(ii) (shadow on against off, with isolation asserted) is the last place a shadow defect
is still recoverable. Once (a) has launched, a firing makes (a) unresolved and stops the teacher (Q4, Q8). I0 should
include the shadow's mask assertion on its games.

## 5. Facts checked this round

- **C1's open item is closed.** `shop_swap_rule.check_invariant` (`shop_swap_rule.py:108-120`) only raises
  `SwapMaskError`. It never changes the mask, so `agent_mask` changes only idle types, as C1 says.
- **Section 9's arithmetic reproduces:**
  - b1: 15,000 x 5.8-7.2 worker-s gives 2.20-2.73 Mac h at W=11 (v2 prints 2.72, a rounding difference) and
    1.61-2.00 at W=15;
  - b2: 1.38-1.53 Mac h at W=11;
  - fit limits: 6.60 and 7.92 at W=11, and 9.0 and 10.8 at W=15;
  - (a): 22 worker-s;
  - Linux games: 14,559 (b1 at 11/6.8), 7,333 (b2) and 2,829 ((a)).
- **No error found** in v2 or in the corrections section beyond the stale section 8 sentence named in section 2.

VERDICT: AGREE
