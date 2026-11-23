# Round 31 choice-of-lever council: round 2 brief (both seats)

Written 23 Nov 2026 by the Round 30 close-out thread. Round 1 used `round31/lever_brief.md` (commit 6ae464046); its
goal, hard constraints, files and limits all still apply. Repository root:
`/home/lostcase/.t3/worktrees/balatro_rl/round30-notes`; raw data under
`/home/lostcase/personal_projects/balatro_rl/archive/`.

## Round 1: the same lever, different designs

Read both notes in full:
- Sol: `notes/decisions/rust_port/advisor/round31_lever_sol_r1.md`
- Opus: `notes/decisions/rust_port/advisor/round31_lever_opus_r1.md` (scratch scripts `/tmp/round31_lever_opus/`)

**Agreed:** the lever is a **last-hand discard ("dig")**. When the hand player (LH v2, and LHF's plain path) has one
hand left, a legal discard, and every searched play scores a zero clear chance, it currently plays the losing hand
(the tie breaks toward "play"; `scripts/lookahead_hand_rule.py:392`, `scripts/lhf_rule.py:714`). The rule discards
first in that state instead. Both seats keep AO v1, LHF, RR78 and the three shop13c weights; both exclude face-down
states; neither touches the shop. Both rank a shop-records capture next.

**Cross-check that holds:** both seats counted **152 of 3,000** Round 29 baseline games ending on this state at the
**Ante 8 Boss** (Sol: 48 / 45 / 59 by copy, 0 baseline wins; Opus: 152 of 236 Ante 8 Boss arrivals).

**Differences to settle:**

| Point | Sol r1 | Opus r1 |
|---|---|---|
| Trigger scope | Ante 8 Boss only (152 of 3,000 games) | every blind's last hand, Mr. Bones excluded (1,383 of 3,000 games, 46%; Ante 6 Boss 395, Ante 7 Big 150, Ante 7 Boss 241, Ante 8 Boss 152, other cells 105) |
| What the dig does | a legal discard plus a bounded continuation that can spend the remaining discards; act only when independent samples support the discard | discard first, then LH plays as usual |
| Forecast | +0.15 to +0.40 win points if it works | about +0.02 blinds per game, about +0.1 win points (+0.03 to +0.27); "no loss possible" |
| Primary | paired win difference | paired blinds; the win effect is too small for any affordable block, said up front |
| Pilot (spent 980000-980999) | 152 Ante 8 Boss replays, cap 4 active Mac h | 1,383 trigger replays, about 5.6 Mac h |
| Go to a fresh test | at least 9 net wins of 3,000 (+0.30 points), gains in two copies, no negative copy, 80% power within 16 active Mac h | blinds HELPS rule; any paired loss is a gate failure; Stage B 500-800 fresh deals, 8-16 Mac h |
| Extra | none | turn the existing offer log on in both Stage B arms after an identity check, to record shop offers for Round 32 and shop26 |

**Opus's "no loss" claim.** Outside Mr. Bones the baseline lost the blind in 1,383 of 1,383 trigger states, so the
treatment acts only in games the baseline was about to lose at that blind, and blinds and wins can only rise if the
prefix up to the trigger is identical. Check it: is that monotone argument sound (deterministic replay, the same
state at the trigger, no effect of the dig on anything before it)? Does it hold for both dig designs?

## A synthesis to accept or reject

The thread proposes this, built from both notes. AGREE only if you would freeze a facts plan on it; otherwise
DISAGREE and give the exact replacement for each item you reject.

1. **Lever LD:** the dig at every blind's last hand (Opus scope), Mr. Bones and face-down states excluded. The
   Ante 8 Boss triggers are a subset, so the pilot reports them separately at no extra design cost.
2. **The dig's action** is fixed in the facts plan from both designs: Sol's bounded continuation with an
   independent-sample check, or Opus's discard-then-LH, whichever the facts stage shows is legal, honest (public
   information only; Sol's facts item 1) and bounded in time.
3. **One spent-deal pilot** on 980000-980999, capped at 6 active Mac hours: every trigger game replayed in the LD arm,
   instrumented control reruns and sampled non-trigger checks for identity. Readouts: saves by cell, wins gained,
   paired losses, actual discards, failures, seconds per game.
4. **Validity gates (stop on any):** a paired loss in blinds or wins, an identity failure, an information leak, an
   unresolved legality or timing failure.
5. **Go to a fresh test** only if the pilot shows **both** (a) a pooled blinds gain whose fresh test at 80% power fits
   in 16 active Mac hours with the pilot's observed spread and cost, and (b) at least **N_w net wins** of 3,000 (state
   your N_w; Sol r1 proposed 9, which Opus's forecast would usually fail). If (a) passes and (b) fails, the council
   decides between a blinds-only fresh test (wins reported with their interval, never as the headline) and adopting
   nothing. Say which you would choose and why.
6. **Fresh primary:** the deal-paired blinds difference with the no-loss gate; the win difference is a co-primary or a
   declared secondary (say which), always reported with its interval. Deals from one released block (983000-985999 or
   953000-955999), reserved at the freeze; the `ROUND30_RESERVED` / `ROUND30_HELD` guard is lifted for that block
   in the Round 31 build with its own test. A Round 31 LHF admission; a new module rather than edits to the pinned
   `lhf_rule.py`.
7. **Offer log:** on in both fresh arms only if an identity check on spent deals shows it changes no game; otherwise
   off. Say whether you accept this rider or want it run as a separate facts pass.

## Your answer

Recompute what you rely on. In particular:
- Sol: recount Opus's 1,383 total and its per-cell split from the Round 29 archive, and say whether the broader
  scope changes your view.
- Opus: reconcile your +0.1 win-point forecast with Sol's +0.15 to +0.40, and say which save rates at the Ante 8 Boss
  each assumes.

Limits unchanged (read-only; at most 2 cores of small diagnostics; scratch under `/tmp/round31_lever_<seat>/`).

Output, by absolute path:
- Sol: `/home/lostcase/.t3/worktrees/balatro_rl/round30-notes/notes/decisions/rust_port/advisor/round31_lever_sol_r2.md`
- Opus: `/home/lostcase/.t3/worktrees/balatro_rl/round30-notes/notes/decisions/rust_port/advisor/round31_lever_opus_r2.md`

First line exactly `AGREE` or `DISAGREE`. Then, for each synthesis item 1-7: accept, or the exact replacement text.
Then the recomputation above. End with one line starting `RECOMMENDATION:`.
