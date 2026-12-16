# Joker-move rules: second opinion (Neon)

Read-only discussion note; no decision is being taken now. **[Checked]** marks facts verified in `sim.py`, `results.json`, `episodes.json`, `verify.md`, `build_plan.md`, `decisions.md`, and `AGENTS.md`. **[Judgment]** marks my reasoning.

## 1. Is the owner's diagnosis right?

**No — moving onward from a worse order did not cause the 64% figure.**

- **[Checked]** In `sim.py` (lines 473–498), `guided` *already* returns immediately after every worse forward move (below the cap). On A2 k=5, it ends below start in **0.1%** under NONE (2/2,016) and **0.0%** under D (0/2,016), and in 0 of 36 `episodes.json` NONE traces does it move forward from a worse order.
- **[Checked]** The ~36% miss rate on A2 k=5 (**64.6%** NONE, **64.1%** D) comes from **blind random search plus a 3-try stop (`GUIDED_PATIENCE = 3`)**. Five jokers have 120 orders (16 distinct neighbors per step); 36.1% start best (mean 42.8 best orders). `guided` picks random legal moves and plays after 3 tries without a new best (ties count as fails), checking only **4.54** (NONE) or **4.66** (D) distinct orders and **4.68 / 4.63** of 10 moves (cap hit **2.0% / 2.1%**). On stress k=5 (9.8% start best, 10.7 best orders, 37.7% needing 2–3 moves), ~5.2 blind tries land on best only **31.7%** (NONE) / **30.8%** (D).
- **[Checked]** NONE beat D in the sim (by 3.1–6.6 pts at k=3, 0.8–2.7 at k=4, 1.0 on stress k=5) for two reasons: (1) At k=3 (6 orders), D's visited mask cuts routes (**24.6%** unreachable by mask on stress k=3). (2) All 4 times `guided` moved forward from a worse order under D in `episodes.json` (0 under NONE) happened after it randomly picked **undo** from a *better* order — D's "no redo" then permanently locked that good order out.

## 2. Encouraging "go back after a worse try" without breaking the no-scripts rule

- **Score-reading mask** (after a drop, only "go back" or "play" legal): **[Judgment]** **Breaks the rule** — a script judges "better vs worse" from one hand's score and restricts legal moves (`decisions.md`, 16 Dec, kept D score-blind for this reason). Fails in Balatro on **stepping stones** (2-move fixes whose first move dips), **non-score effects** (Blueprint copying economy jokers like Mail-In Rebate or DNA, or Ceremonial Dagger), and **overkill/ties** when the hand already beats the blind. Medium build cost (wire menu scores into the mask; special-case non-hand phases).
- **Extra score memory in the observation** (add 2–3 floats to `pending`: score before last move, best menu score seen this decision): **[Judgment]** **Allowed** — pure information, like the scored menus (`decisions.md`, 16 Dec). `V3Policy` is *feedforward* (no memory of earlier steps), so without these numbers it cannot even tell if its last move helped. Safe for stepping stones and economy jokers because the network can ignore a dip. Very low build cost.
- **"Return to best order seen" action** (optional button): **[Judgment]** **Bends the rule's spirit.** Even if optional, a script defines "best" by single-hand score and runs a multi-swap macro absent from Balatro, with no meaning outside hand play. Medium build cost.
- **Let training alone teach it** (optionally with the 2–3 memory floats above): **[Judgment]** **Cleanest fit.** Unlike `guided`, a trained network reads joker types directly (+Mult left of xMult, Blueprint left of the best target). **[Checked]** Optimal reordering takes ≤ **2 moves** on A2 (mean 0.67 at k=5) and ≤ **3** on stress (mean 1.31). Zero extra logic.

## 3. NONE + cap vs D for training

**[Judgment] Choose NONE + cap over D.**

1. **D does not protect the 30M-step budget.** **[Checked]** At k ≥ 4, D never runs out of legal moves before the cap (`verify.md`). `random` uses identical moves under both (**3.60**, **11.8** steps at A2 k=5); `persistent` hits the cap **100%** under both (**31.0** steps); `guided` saves only **0.04–0.47** moves (0.05 at A2 k=5). Under `gamma = 1` on sub-steps (zero reward cost), PPO's *entropy bonus* (a nudge to sample varied actions while learning) can still burn all 10 moves under D — across distinct orders instead of A-B-A.
2. **D is messy to keep *Markov*.** *Markov* means the network sees everything determining legal moves. **[Checked]** `results.json` shows **72,662** collisions where D's undo stack alone cannot determine its mask; the full visited set (up to 11 joker orders, or 16 hand orders since D was locked for Hand moves on 17 Dec) is needed too. Encoding permutation sets bloats the input; omitting them hides the mask rules. NONE needs only `moves_used`.
3. **D hurts exploration:** Early random undos permanently lock out good orders.

## 4. What may be missing

1. **[Judgment] The real budget risk is cap size + where moves are legal, not NONE vs D.** **[Checked]** `Joker moves` enables `Move joker` in *every* decision state (shop, blind select, round end, every hand/discard) with cap `k + 5` (30 sub-steps at k=5) and `gamma = 1` inside a fixed **30M-step** budget. Even 3–4 wasted moves per decision slashes games played by **5–10x**. Any k-joker order is reachable in ≤ `k - 1` moves (4 for 5 jokers; planner needed ≤ 3). Tightening the cap (e.g. `k` or `k + 1`) and watching `games_played` early matters far more than NONE vs D.
2. **[Judgment] `guided` had memory that `V3Policy` lacks.** Adding 2–3 score-memory floats to `pending` is cheap and needed if we want try-and-revert during early learning.
