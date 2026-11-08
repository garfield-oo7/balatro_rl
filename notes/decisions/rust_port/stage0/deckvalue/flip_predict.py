"""Stage 0 (iv) deck_value round 2 PROTOTYPE: offline predictor of total flips for the joker-parameter route, mirroring
both engines' final step total = floor(chips * mult) (Python scoring.py:337/978, Rust scoring.rs:660).

Case A (combo_tower): Stone Joker infeasible at Stone pc (rc = pc + 1, naive extra' = 25*pc/rc), Steel Joker feasible
with k Steel cards kept out of the hand (no held x1.5). chips = C + Stone effect; mult = m * (1 + 0.2*k).
Case B (steel_chariot): Steel Joker infeasible at pc with h held Steel cards: mult = m * 1.5^h * Steel effect.
Prints the predicted flips (small chips C and base mult m) per count. Usage: flip_predict.py"""
for pc in (18,):                                   # Stone, unfixable on the diagonal (float_check)
    rc = pc + 1; x = 25 * pc / rc; py_eff, rs_eff = 25 * pc, x * rc
    hits = []
    for k in range(1, 20):
        steel = 1 + 0.2 * k
        for C in range(5, 600):
            for m in range(1, 30):
                mp = m * steel
                py = int((C + py_eff) * mp); rs = int((C + rs_eff) * mp)
                if py != rs: hits.append((k, C, m, py, rs))
    print(f"A stone pc {pc}: {len(hits)} predicted flips over k 1..19, C 5..599, m 1..29; first by k, C: {sorted(hits)[:12]}")
for pc in (19, 37, 38):                             # Steel
    rc = pc + 1; x = 0.2 * pc / rc; py_eff, rs_eff = 1 + 0.2 * pc, 1 + x * rc
    hits = []
    for h in range(max(0, rc - 5), rc + 1):
        for C in range(5, 600):
            for m in range(1, 30):
                mm = float(m)
                for _ in range(h): mm *= 1.5
                py = int(C * (mm * py_eff)); rs = int(C * (mm * rs_eff))
                if py != rs: hits.append((h, C, m, py, rs))
    print(f"B steel pc {pc}: {len(hits)} predicted flips over held h {max(0, rc - 5)}..{rc}, C 5..599, m 1..29; e.g. {hits[:6]}")
