# Round 32 A9 council, round 1, Opus seat (25 Nov 2026)

Reviewer: Opus 5.5 (`claude-opus-5-5`), seat `opus`. Read-only review of `rust_port/round32/amendment_A9.md` v1. The
built-in advisor tool (Fable) was consulted twice, before writing and before finishing. No games, no commits, 2 cores, synthetic worlds only.
Scratch scripts are in `jobs/a9_opus_r1/`; their worlds and output lines are pasted below.

## Verdict in one line

A9 v1 closes the route Sol found, but two other refusal routes still make a pilot eligible with no favourable
evidence. I give replacement text that closes all three. **Item 1: DISAGREE.**

## Q1. Is the item faithful to the frozen intent?

Yes, as far as it goes. Lever item 9 lets eligibility add "at most the ceiling from outside validated reach". A
coverage-case cell already enters the endpoint through its measured lower contribution (A8 item 3). Crediting its
E_max as well counts the same cell twice. Removing it is within "at most".

The arithmetic checks out. I reran Sol's world. After the refusal, Small's E_max is 0.100 and its lower contribution
is -0.075. A9 v1 gives 0.350 - 0.075 + 0.160 - 0.100 = 0.335, the same as full coverage, which is below the floor of
0.363. So that flip is closed.

The intent sentence is broader than that one route. A8 item 3 says "A refusal that removes a harmful cell then cannot
make a pilot eligible". The plan 7 rule is that unknown mass may not change a gate. A9 v1 still leaves two routes.

**Route 1: direction (a harmful cell, inside the A8 item 3 sentence).** The refused cell is harmful in bank B. With
full coverage, bank B is negative, so direction mismatches and E is unusable. The pilot is not eligible. After one
Small clear is refused, Small is a coverage case and leaves E. Bank B turns positive, E becomes usable, and A9 v1
says eligible. A7 item 4 is frozen text on this: an unresolved direction makes E unusable "for a status or pilot
decision". A8 item 1 already checks direction over every subset of coverage-case cells for the pass. A8 item 3 copied
only its lower endpoint into eligibility, not its direction check.

**Route 2: the straddle (a helpful cell, outside the sentence's literal words).** With full coverage, E is [0.142,
0.375]. It straddles the floor, so A7 item 12 says coverage leaves the need for a horizon pilot unresolved, and the
pilot is not eligible. After one Small clear is refused, Small's positive contribution (+0.025) leaves E. E's upper
bound falls to 0.350, below the floor, so the plausibility answer becomes yes. A9 v1's endpoint is 0.117 + 0 + 0.433 -
0.100 = 0.450, so it says eligible. The refusal removed favourable evidence and the pilot became eligible. The anchor
is A7 item 12's own straddle line, read over A8 item 1's subsets: the set that adds Small back gives E [0.142, 0.375],
which straddles the floor, so the need for a horizon pilot is still unresolved. If Sol reads A8 item 3 narrowly, the
direction fix stands on its own.

### Synthetic check

`jobs/a9_opus_r1/rules.py` runs each world through the estimator with and without one refused Small clear. It reads
the per-cell, per-bank bounds from the estimator's `cellsum` and computes three rules: the current code (A8 item 3),
A9 v1, and the replacement below. D = 4. Floor 0.363029.

Worlds (all rule K1, copy 1, design weight 1; `draws(c, t)` means control clears in the first c of 4 draws, treatment in
the first t):
- **Sol probe.** Boss: 14 losses draws(0,3), 10 clears draws(4,4). Small: 12 losses draws(3,0), 10 clears draws(4,4).
  emax_all 47/75.
- **Positive control.** The Sol probe with emax_all 0.9.
- **Straddle.** Boss: 14 losses draws(0,2) with the last draw unsupported (None), 10 clears draws(4,4). Small: 12
  losses draws(0,1), 10 clears draws(4,4). emax_all 0.9.
- **Direction.** Boss: 7 losses A draws(0,3), B draws(0,1); 7 losses A draws(0,3), B draws(0,0); 10 clears draws(4,4).
  Small: 12 losses A draws(0,0), B draws(4,0); 10 clears draws(4,4). emax_all 0.9.

Output (trimmed to the deciding fields; status is `unresolved` in every row):

```
sol_probe        refuse=False cov=[]          EA=[0.275,0.275] EB=[0.275,0.275] out=0.060 plaus=False  A8=False A9v1=False(0.335) OPUS=False
sol_probe        refuse=True  cov=[A8-Small]  EA=[0.350,0.350] EB=[0.350,0.350] out=0.160 plaus=True   A8=True  A9v1=False(0.335) OPUS=False
positive control refuse=False cov=[]          EA=[0.275,0.275]                  out=0.333 plaus=True   A8=True  A9v1=True(0.608)  OPUS=True
positive control refuse=True  cov=[A8-Small]  EA=[0.350,0.350]                  out=0.433 plaus=True   A8=True  A9v1=True(0.608)  OPUS=True
straddle         refuse=False cov=[]          EA=[0.142,0.375]                  out=0.333 plaus=None   A8=False A9v1=False(0.475) OPUS=False
straddle         refuse=True  cov=[A8-Small]  EA=[0.117,0.350] Small lo/hi A +0.025/+0.025 out=0.433 plaus=True A8=True A9v1=True(0.450) OPUS=False (aug upper 0.375)
direction        refuse=False cov=[]          EA=[0.350,0.350] EB=[-0.042,-0.042] usable=False plaus=False A8=False A9v1=False OPUS=False
direction        refuse=True  cov=[A8-Small]  EA=[0.350,0.350] EB=[0.058,0.058] usable=True out=0.433 plaus=True A8=True A9v1=True(0.683) OPUS=False (signs=[1, 0])
```

The positive control stays eligible before and after under all three rules. So the replacement does not just say no.
With no coverage-case cells, all three rules agree in every world, as they should. In the direction world the script
prints bank B's augmented sign as 0. By hand, bank B's augmented range is 0.058 - 0.100 = -0.042 to 0.058 (Small's
bank B contribution is -0.100 at both bounds), so the sign is not fixed.

## Q2. Is there a more conservative reading the text supports equally well?

**Excluding the coverage-case E_max from the plausibility answer too.** It changes nothing that matters. In Sol's
world it gives 0.350 + 0.060 = 0.410, still above the floor, so it does not undo the plausibility flip. It cannot
change eligibility either. Eligibility needs the lower test L = E lower + sum of min(0, lower) + outside - coverage
E_max >= floor. E's upper bound is at least L's first two terms, so E upper + outside - coverage E_max >= L >= floor.
The stricter plausibility answer is therefore yes whenever the pilot is eligible. I would keep the published
plausibility answer as A7 item 12 defines it. It is a report, and a coverage-case cell really is outside validated
reach.

**The reading that does matter is A8 item 1's subset rule.** Eligibility should hold for the validated cells and for
every set formed by adding coverage-case cells. A8 item 1 already uses this for the pass, and the frozen text supports
it at least as well as A9 v1. It closes all three routes. Its lower endpoint is in fact looser than A9 v1's, because the
subset worst case keeps a positive lower contribution while A9 v1 counts it as zero. I keep A9 v1's lower test, the
stricter of the two.

## Q3. Can the item change a status?

No. The status branch in `scripts/round32_p2_estimate.py` (the `failed` / `passes` / `unresolved` block after the
K11 voucher section) reads the ceiling, the open checks, E, W and the A8 item 1 result. It never reads `direct` or
`direct_pilot_eligible`. Across `scripts/`, the only other reader is `round32_p2_table.py`, which only prints the
field. Plan 7 statuses depend only on the gates and W. My replacement changes only
`direct_pilot_eligible`, and only from yes to no. Every synthetic row above keeps status `unresolved`.

## Roster effect to accept knowingly (not blocking)

The coverage cases include the zero-allocation ones: the non-Boss cells of K2, K4, K5, K7 and K11 (A7 item 2, build
call 14). These need no refusal. Under A9 v1 their E_max leaves the outside credit for good, and a positive lower
contribution counts as zero. Under my replacement their positive upper contributions also enter the straddle check and
their bank ranges enter the direction check. If those cells have unscored losses, each carries a +1 upper bound, and
these checks could block eligibility for those rules for the whole of Phase 2. I did not check the allocation for
this. Lever item 9's "only when" and "at most" permit this, and plan 7
asks for it when unknown mass can change a gate. Both seats should agree to it knowingly.

## What I did not prove

The replacement closes the three reproduced routes. I do not claim that no refusal can ever create eligibility. That
general claim also needs three facts I did not check in the code: a refusal cannot newly validate a cell, a refusal
only widens a cell's contribution bounds, and a refusal never lowers W. Each looks true from the plan (refused draws
go to -1 and +1; W counts every winner without a usable estimate as a full loss), but I did not test them.

## Item 1: DISAGREE. Replacement text, verbatim

> 1. **Direct-pilot eligibility over coverage cases** (amends A8 item 3's last bullet).
>    - A7 item 12's direct test keeps all its conditions: usable E, a yes plausibility answer, and the augmented lower
>      endpoint at least the floor, also after the frozen W bound is subtracted. This item adds conditions and removes
>      none.
>    - The test must hold for the validated cells and for every set formed by adding any subset of the coverage-case
>      cells. Each added cell enters with its own E contribution bounds in each bank, at the main conversion, and its
>      E_max leaves the outside credit. W is unchanged. This gives three checks, all required.
>    - **Lower endpoint.** E's lower bound, plus the sum of min(0, lower contribution) over the coverage-case cells,
>      plus the outside ceiling, minus the sum of the coverage-case cells' E_max, is at least the floor. The same
>      endpoint minus the frozen W bound is also at least the floor (A7 item 12). The outside ceiling is A7 item 12's,
>      clamped at zero as published. The subtraction comes after that clamp and is not clamped again. A cell's E_max is
>      computed as the validated E_max terms are: 100 x (weighted N / 3,000) x the main conversion. This check is
>      stricter than the subset worst case, because it counts a positive lower contribution as zero.
>    - **Upper endpoint.** E's upper bound, plus the sum of max(0, upper contribution) over the coverage-case cells, is
>      below the floor. Otherwise E could reach the floor once coverage resolves, and A7 item 12's straddle line
>      applies: coverage leaves the need for a horizon pilot unresolved.
>    - **Direction.** In each bank, the range runs from E's lower bound plus the sum of min(0, lower contribution) over
>      the coverage-case cells, to E's upper bound plus the sum of max(0, upper contribution) over them. Each bank's
>      range has a fixed sign, and the two banks' signs are equal (A7 item 4). This is A8 item 1's direction check. It
>      applies whether or not the rule clears the E floor.
>    - With no coverage-case cells, these checks equal A7 item 12's test.
>    - The published outside-reach ceiling and the plausibility answer are unchanged. They keep A7 item 12 and A8 item 3
>      as written. When the plausibility answer is yes but one of these checks fails, the row's note names the check
>      and the coverage-case cells.
>    - This makes eligibility harder and never easier. It changes no status.

If Sol wants the narrower scope, the minimum I can agree to is A9 v1 plus the **Direction** bullet. That route uses a
harmful cell, the exact case in the A8 item 3 sentence that A9 cites.

A9: DISAGREE (items 1)
