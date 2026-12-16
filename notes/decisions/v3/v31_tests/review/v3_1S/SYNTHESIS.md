# Arm S (direct shop context) at 5M: synthesis of the blind review (17 Dec 2026, about 08:15 SGT)

Two analysts evaluated arm S on their own (`analyst_1/REPORT.md`, `analyst_2/REPORT.md`, from `../analyst_brief.md`
plus a common note asking for per-copy shop measures). Two council seats reviewed both reports without knowing who
wrote which (`council/seat_a.md`, `council/seat_b.md`). Authors: `../REVIEWERS.md`.

## Gate (hypothesis.md): FAIL on both bars, agreed by all four

| Bar | Arm S | Arm L | A2 | v3.1 | Bar |
|---|---|---|---|---|---|
| Training mean ante, (4.5M, 5.0M], s1 / s2 / s3 | 3.46 / 3.54 / 3.54 | 3.82 / 3.95 / 3.81 | 3.75 / 3.89 / 3.87 | 3.46 / 3.47 / 3.42 | ≥3.65 in 2 of 3 |
| Ante 5 Boss beaten, 600 curve games | 24.2% (18.0 / 26.5 / 28.0) | 34.0% | 35.3% | 24.3% | ≥30% pooled |

- Bar 1: 0 of 3 copies; the best is 0.11 short, about 5 times the window noise. Bar 2: the whole 95% interval
  (about 20.5-28%) lies under 30%. Wins 0 of 600.
- Paired on the same 200 deals: S minus v3.1 −0.2 points (about −4.5 to +4.0); S minus A2 −11.2 (−16.0 to −6.3);
  S minus L −9.8 (−14.2 to −5.5). On outcomes, S is plain v3.1.
- No bug or evaluation problem: flags on in all 3 manifests, model sha256 match, same 200 deals, 0 dead ends,
  ao_check PASS.

## What the arm shows (agreed)

1. **The new inputs are used but did not change the outcome.** Replacing S's direct shop inputs changes about 27-39% of
   its greedy shop choices (the two methods differ), so the change is wired in and trained.
2. **The learning problem is untouched.** approx_kl 0.028 and clip fraction 0.14 equal plain v3.1's (A2 0.013 and
   0.10); the training ante curve flattens from about 2M as v3.1's did. The latent is as large as v3.1's.
3. **Shop habits did not move towards A2.** s1 still almost never sells in the shop; entry cash at Ante 4-6 shops is
   a median of $30, as in arm L; S opens fewer booster packs than any other recipe (0.32 per Ante 4-6 visit against
   A2 0.56). Its other shop measures sit inside the copy-to-copy range of L or v3.1.
4. **Read with arm L:** bounding the latent (L) brought v3.1 level with A2 at 5M; giving the shop direct inputs (S)
   did nothing on its own. The latent growth was the main 2M-5M blocker.

## Where the reviewers split: why S's inputs did not help

- Seat a (with Report 2): the growing latent saturates the shop head's first layer (81-87% of units at 5M, rising
  sharply between 2M and 3M) and drowns out the new inputs.
- Seat b (with Report 1): "drowned out" is wrong; the direct block carries about two thirds of the latent's influence
  on choices. Saturation does not separate pass from fail either: A2 (68%) and v3.1 (70%) have the same shop-head
  saturation and sit on opposite sides of the gate. Latent size and approx_kl are what separate them.
- My reading: seat b's counter-example holds in the analysts' own tables (A2 68.3%, v3.1 69.8%), so saturation alone
  is not the cause. Both seats agree on the part that matters for the decision: the latent, not the shop's inputs.

## Recommendation (all four agree)

**Drop S. Run arm L alone to 15M** (resume from L's 5M models, about 7.2 hours, one night), as the pre-registration
says for the one arm that passed; it needs the owner's approval. L+S is a new recipe that cannot resume from L's 5M
models: from scratch to 15M it takes about 10-11 hours, more than one night, and S's data give no reason for it now.
Keep it as a later option if L at 15M nears the 30-win bar but still trails A2 in the shop.

Watch in L's continuation (from both arms' councils): the 10M curve point (Ante 5 Boss share per copy), approx_kl,
shop sells per visit in s1 and s3, and the saturation of the shop head's second layer, which is high in L's two
non-selling copies (35.5% and 19.3%) and near zero in s2.
