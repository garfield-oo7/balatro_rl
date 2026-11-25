# Round 33 Step 1 plan council, Opus seat, round 1

Written 26 Nov 2026 by the Opus seat (claude-opus-5-5, high). I am a fresh reviewer and did not write the draft.
- **Read:** `round33/plan_brief.md`, `round33/step1_prereg.md` (v1), `round33/facts/step1_facts.md`,
  `round33/lever_decision.md`, `round32/closeout/process_note.md`, Sol's lever notes r1 and r2, and the code below.
- **Ran:** read-only checks, 1 core, scratch `/tmp/round33_plan_opus/`.
- **Vote:** one blocked item (I3's remainder). Everything else is non-blocking.

## 1. Fidelity

- **T1 and T2 are carried exactly.**
  - The draft carries (a)'s every-exit check before AO1, the pre-sale and post-sale masks on an isolated copy, the
    Ante 4-6 gate with Antes 7-8 descriptive, the fit/probe allocation and bounds, and the caps.
  - It carries b1's identity rule and its cross-check against (a), b2's prefix identity and the joint-effect wording,
    and the "total effect" wording.
  - It carries the identity batch on the run host and the stable host id.
  - All four gates and the +0.317 conflict line are verbatim in section 6.
- **Additions are marked as proposals:** the "any qualifying exit" reading (Q1), "unresolved (a)/(b1) stops" (Q4),
  the whole-run rule (Q8), the disk margin (Q7) and the cap conversion (Q5/Q6). Q4 and Q8 are the conservative
  choices, and Q5-Q7 are mechanical details. Q1's (i) is the less strict reading (the draft says so), but it is the one
  the agreed wording supports (next point). All of them should stand.
- **Q1's reading matches the agreed wording.** Sol's r2 text, which T1 condensed, says "the first legal R pair on
  qualifying Ante 4 to 6 exits". The draft's reading (i) follows those words. Sol r1's "from its first passing exit"
  is the earlier wording.

## 2. Feasibility and order of runs

**The policy-mask checks cannot reject R's pair under AO1C.** This is a code reading, not a run.
- The network decides on `m` (`rust_scripted_shop.py:2054-2068`). For AO1C, `m` equals `env.action_masks()`,
  because:
  - the `AO1C` dict sets `money=False` and no `search`, `k` or `af` (`rust_scripted_shop.py:158`; the defaults are
    `""` and False at 1219, 1220 and 1269);
  - `ShopController.restrict` then returns the mask unchanged (`rust_scripted_shop.py:1420-1426`).
- `RunWrapper.action_masks` (`balatro_wrappers.py:264-291`) differs from the base mask only on three things:
  - idle types 15-20;
  - PlayHand and Discard under a forced card;
  - card-targeted UseConsumable (type 11, the Bell guard).
- The shop08 rule clears and sets only idle types (`shop_swap_rule.py:80-105`).
- Every other `action_masks` in `scripts/` (15 definitions, full grep) either passes the mask through or belongs to
  another route:
  - pass-through: `hand_features.py:229`, `obs_exposure.py:39`, `blind_recorder.py:87`, `crash_capture.py:197`,
    `rust_shop_panel.py:99`, `rust_shop_view.py:387`, `shop_view.py:131`, `shop_in_loop.py:41`;
  - other routes: the training VecEnv wrappers `shop_search_rule.py:172` (search arms only) and
    `shop_swap_rule.py:348`, and `dc_rule.py:155`, which is a reference mask.
- BuyCard is type 8 and SellJoker is type 9 (`obs_compat.py:69`, `joker_order_layer.py:45`). `fire` reads the sellable
  jokers from the base mask (`replacement_rule.py:624-626`).
- So R's chosen sale is always policy-legal. The post-sale buy is policy-legal exactly when it is base-legal.

**Consequences:**
- The legality part of Q1 does not arise. A chosen pair is never rejected by a policy mask (except a post-sale buy
  refusal, which b1 turns into a `HalfSwap` stop; see section 5), and the "non-chosen legal pair" fallback never
  arises either.
- The exit part of Q1 still differs. Under (ii), if a copy-deal's first R pass is at a non-qualifying exit (for
  example, the agent traded a joker that visit) and a later qualifying exit passes, (i) counts it and (ii) may not.
  Sol r1's "every exit in scope" does not settle whether "scope" means the qualifying filter. I accept (i) on the
  agreed wording (section 1). The draft already reports the (ii) count.
- Gate 2 is in effect the count of copy-deals with an R `swap` outcome at a qualifying Ante 4-6 exit. The expected
  rejection count is 0. A non-zero count marks a defect in the shadow and should be investigated before the gates are
  read (non-blocking).

**The likely outcome is a gate 2 stop, and gate 3 plausibly passes.**
- shop21 Stage A, on older copies: R swapped in 130 of 450 games (28.9%), at any exit including non-qualifying ones,
  against gate 2's 29.3%.
- The same readout gives RAO minus AO of **+0.313 ± 0.132** (copies +0.34, +0.30, +0.30) against gate 3's +0.24.
- It had **0 failures in 8,978** scoring attempts, so `U` should be about 0 and an "unresolved" outcome for gate 2 is
  unlikely. Source: `shop21/results/stageA/stageA_readout_v2.txt:3-6,24,37` and its failures line.

**Order: keep the draft's single build and the order (a), (b1), (b2).**
- **(a) first, with (b1)/(b2) only if gates 1-2 pass:** no. The likely route is a gate 2 stop, and that route still
  uses both acting runs:
  - T2's stop route starts the next council "from (b2) and RRL's facts";
  - the conflict line needs b1's D;
  - b2's joint-effect readout needs b1 on 939000-939499;
  - T1 says b1 is never cut.

  Skipping (b) would drop exactly the facts the stop route uses.
- **(b1) first, with (a) only if gate 3 passes:** no.
  - A gate 3 stop is the less likely one (shop21: +0.31).
  - The likely stop, gate 2, needs (a).
  - b1's own validation (I3) needs (a)'s every-exit log.
  - Splitting the build would double the identity batch, the smoke and the review hops (process rules 2 and 4) to save
    (a)'s build only in the less likely world.
- **Nothing in Step 1 is wasted**, with one exception: the "non-chosen fallback" readout in section 5 (a). It is
  unreachable by the mask argument above. Drop it rather than build the extra `Rebuilt` steps it would need
  (non-blocking).
- **Caps.**
  - (a) needs about 0.15 Mac h against its 0.5 h cap.
  - b1 fits its 2.5 h cap at W=15 (1.72-1.89 h). At W=11 it does not fit at the upper estimate, and Q6 covers that.
  - b2 is cut first by T1's own rule.

## 3. Review plan

The plan is proportionate. Full review goes to the identity comparator (I0-I4), the route admission (deal lists,
model and code pins, host id) and the gate script. Those are where a defect admits wrong evidence or moves a gate.

Two non-blocking downgrades are possible:
- **Shadow isolation:** I1 (900 games equal to C2-O) and I0(ii) (on/off traces) catch any leak from end to end, so one
  round is enough.
- **The two mask checks:** they cannot add a positive, and a defect that wrongly rejects one shows up as a non-zero
  rejection count, which the mask argument says must be 0. One round plus that tripwire is enough.

## 4. Q1-Q13

| # | Vote |
|---|---|
| Q1 | Accept (i), chosen pair only, on the agreed wording. No policy mask can reject the chosen pair, but (ii) can still differ on which exits count (section 2). Report the (ii) count. Drop the non-chosen fallback readout as unreachable. |
| Q2 | Accept. Also state that a copy-deal with any unscored qualifying Ante 4-6 exit never counts toward `N[l,probe]`. The draft's "missing scores never help a negative count" already implies it. |
| Q3 | Accept. |
| Q4 | Accept. It is the conservative reading, and a gate that cannot be read cannot pass. |
| Q5 | Accept. |
| Q6 | Accept. The split is by whole copies, fixed from I0's prices before launch, with games in proportion to throughput (AGENTS.md), and I0 is played on Linux too. |
| Q7 | Accept 1.25x. |
| Q8 | Accept, whole run. |
| Q9 | Accept. |
| Q10 | Accept. |
| Q11 | Accept. |
| Q12 | Accept: it is a diagnostic only, and the log row discloses it. |
| Q13 | No dependency. F1 compresses with a verified read-back and keeps the Mac originals until F2 (`shop26/stageC/retention.md:69-81`), and the comparator must read `.jsonl.gz` anyway. |

## 5. Blocked item: I3's remainder

**The draft says:** "A remainder in I3 is explained before any (a) or (b1) gate number is read." It does not say
whether an explained remainder passes I3, and nothing can be amended after the freeze.

**Why this blocks while Q1 does not.** By the code, a remainder can only come from a defect. "Explained" would let a
defect through a check that gates the teacher. Q1's remaining difference is a defined reading with a reported
alternative count.

**The code leaves no legitimate remainder.**
- b1's R is called at every agent greedy `NextRound` in a shop at Antes 4-6 that no scripted decision has replaced
  (`decision is None`, `rust_scripted_shop.py:2133-2134`). Those are the same exits as (a)'s Ante 4-6 exits, if the
  shadow uses the same guard.
- `fire` executes whenever the outcome is `swap` (`replacement_rule.py:635-636`).
- `execute` either completes both steps or raises. An assertion fires on the sale (`replacement_rule.py:589-597`), or
  `HalfSwap` on a refused buy (601-602). Both stop the run.
- The scorer is seeded by deal and visit, and the game is identical to C2-O up to b1's first trade.
- So in b1, an R pass at an Ante 4-6 exit is always that game's first trade.

**Replacement text** for the sentence in section 4 that begins "A remainder in I3...":

> I3 is exact. (a)'s exits for this check are the exits where b1's R guard would call R: an agent greedy
> `NextRound` in a shop at Antes 4-6 with no scripted decision (`rust_scripted_shop.py:2133-2134`). Any copy-deal
> where b1's first trade and (a)'s first R pass at those exits differ, or where only one of them exists, is an I3
> failure. It is diagnosed and reported, and (a) and (b1) are then unresolved.

## 6. Facts checked

- **Recomputed and confirmed:**
  - the P within-lineage sd on 939000-939999: **0.2283**, df 12, mean 14.7228, from `C2O/per_seed.csv`;
  - 264/900 = 29.3% and 130/450 = 28.9%;
  - the 300-deal allocation hash `2470e6fe...e809`, with the same first fit and first probe deals.
- **Code:** `git diff 4f60b4ee2 HEAD -- scripts native tests` is still empty at HEAD `a05fca988`. The facts note cites
  `63e591a14`; the freeze should name the head it freezes at.
- **Not rechecked by this seat:** the 787 bound, the per-game prices and the disk figures.
- **Two corrections to the facts note:**
  - **1.4 understates the mask fact.** "The two masks may agree, but no code asserts that" should read: by code, the
    two masks are equal on types 8 and 9 under AO1C's flags (section 2).
  - **The facts note names the wrong mask for the network.** It calls `env.action_masks()` at line 2011 the policy
    mask. The network actually picks from `m`, after `ctrl.restrict`, the `k` restriction and `af`. Under AO1C, `m`
    equals that mask. The shadow should build `m` the same way, or assert that `m` equals the mask at each exit it
    checks (non-blocking).

VERDICT: DISAGREE
