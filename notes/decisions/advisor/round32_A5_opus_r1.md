# Round 32 amendment A5, council round 1: Opus seat

**Verdict: DISAGREE (replacement).** The gate should decide this on merit, so A3 should not stand. But option B
also changes scoring, and nothing checks that part. My replacement is a narrower reading of B:
- Check 2 compares an R trial on a Fortune Teller board on merit.
- Scoring keeps A3 v3's trial clause unchanged.
- It closes the readings the draft leaves open, which A3 forbids revising after the gate runs.

**Read.**
- `round32/A5_council_brief.md`, `amendment_A5.md`, `amendment_A3.md` (items 2 and 3).
- `round32_plan.md` sections 6.1-6.2.
- `facts/phase2_build_facts.md` section 12 and its private-history table (section 8).
- `facts/phase2/ft_clause_probe.py` and `.out`.
- `scripts/replacement_rule.py` (`Estimator`, `preflight`, `evaluate`).
- `scripts/joker_order_rule.py` (where AO reads the Tarot count).
- The engine's Fortune Teller, `jackdaw-core/src/joker/batch_e.rs:80-89`. I read the jd023 source copy at
  `/tmp/round31_f3ab/jd023/`; the facts note cites the same lines.
- `disclosure_addendum.md` item 4.

**Diagnostic run (Round 24 development states only, 2 cores, no simulation).** I read `r_row` in
`archive/round24/replay_{952000,c2,c3}/exits/`, covering 1,350 games and 8,764 R evaluations. The scripts are in the
appendix.
- R chose 455 swaps, and none of them bought Fortune Teller.
- In 94 evaluations, the best scored pair (logged on a `no_pass`) buys Fortune Teller: 86 with no Tarot used, 8 with
  a Tarot used.
- The highest r among those 94 is 0.0, against a margin of 0.15.
- Among the 8 with a Tarot used, the highest r is -0.062. That r was computed on the raw state with the true usage.
- I opened no Phase 1 production, smoke or fixture record, no `rr78_replay20.tsv` firing record, and no other
  file under `facts/phase2/`.

## The mechanism

`fortune_teller` adds +Mult equal to `consumeable_usage.totals["tarot"]` when that count is above 0
(`batch_e.rs:80-89`). With usage empty, the engine gives Fortune Teller +0.

AO also reads the count: `joker_order_rule.py:141,186` values Fortune Teller at its Tarot count. `Estimator.scores`
puts each board in AO order. So with usage empty, Fortune Teller contributes nothing and may sit in a different
place. That makes the empty-usage score a floor on Fortune Teller's own engine contribution. Under AO's reordering I
do not claim it is a sample-by-sample floor on the whole board score.

Two things are established:
- **Only pairs that buy Fortune Teller move when Fortune Teller is not already on the board.** The probe shows this:
  13 of 13 differences were in those pairs, and none in `mean_old` or in any other pair. In those 13 the true scores
  were the higher ones.
- **Eligibility does not depend on usage.** `ineligible` reads class, cost and reserve.

So the R decision can change only in two ways:
- **The true choice buys Fortune Teller and the reconstruction does not.** In scoring, that draw is then scored on a
  path RR78 never took. In Check 2 it is a mismatch.
- **The reconstruction chooses a Fortune Teller trade and the true R does not.** This can happen through the `sd`
  term in `lb`, or through AO's placement. In scoring, the acquisition rule then stops the draw. In Check 2 it is a
  mismatch.

## Q1. Is option B faithful to the plan's public-only and fail-closed rules?

**Public-only: yes.** Under B the scorer uses a fixed default (empty usage), not a hidden value. The condition B
keeps, a committed trade that buys Fortune Teller, is read from the worker's own simulated state.

**Fail-closed: yes in Check 2, no in scoring.**
- **Check 2.** The archived decision was made with the true usage. A decision that the approximation changes shows
  up as a mismatch under A3 item 3 and fails the gate.
- **Scoring.** There is no record to compare against, so the first case above stays open. True RR78 would buy
  Fortune Teller, the reconstructed R does not, and the draw stays scored. Under A3 that draw would be missing,
  through the trial clause.
- **B contradicts its own text.** B keeps A3's sentence "Check these conditions before a decision can depend on the
  fabricated value". In that case R's decision does depend on the fabricated value, and no check runs first.
- **Plan 6.1** makes "a state whose required effect depends on ... private history" unscorable. The control is
  required to execute RR78, so R's choice is a required effect. Reading "required effect" as engine effects in the
  simulated horizon only is arguable, but it is the looser of the two readings.

**The leak is small, but the evidence is thin.** Round 24 has 0 Fortune Teller swaps in 455, and no best pair that
buys Fortune Teller came near the margin. But:
- The "227 of 227" is in effect 13 informative evaluations. A and B are identical by construction when no Tarot was
  used.
- None of the 13 is near the case that matters, a Fortune Teller trade that truly passes.
- The facts note itself warns that the Phase 1 baseline uses more Tarots.

Weighing the two:
- B buys back about 1.4% missing weight per R evaluation.
- In exchange, it accepts an approximation in scoring that nothing checks.
- Missing weight widens the bounds A3 froze, but it does not bias them.

Scoring should keep A3's clause.

## Q2. Is the development evidence enough to justify changing a frozen text before the gate runs?

**It is enough for the Check 2 change.** Three grounds support it, and none of them uses the firing's statistics:
1. **The structural fact.** A gate member trial-scores pairs that buy Fortune Teller. Under A3 the gate therefore
   cannot pass, whatever the adapter's fidelity.
2. **The unsized clause.** Before any gate data, the clause makes the gate incomplete with probability about
   40-50% (section 12.3). Nobody sized this when A3 froze.
3. **The comparison is a test, not an exclusion.** The archive was made with the true usage, so comparing against it
   tests the approximation directly. The change turns a guaranteed "incomplete" into a comparison that can still
   fail. It removes no comparison and loosens no threshold.

**One fact weighs against the timing and must stay in the record.** The coordinator saw that firing's five pair
statistics for trades buying Fortune Teller (status, means, r, lb; disclosure item 4) before drafting A5. From those,
the coordinator may know whether the approximation can flip that firing's decision. My case does not rest on them,
and I did not ask for them. The replacement requires the gate report to say so, and to show every evaluation the
exception covers separately.

**It is not enough for the scoring change.** No scoring outcome triggered it. The 13 informative development cases
are far from the margin and come from a low-Tarot arm. They say little about a Fortune Teller trade that passes with
a Tarot used.

## Q3. Is there a more conservative reading than B that still lets the gate decide on merit?

Yes. Keep A3 v3 item 2's scoring rules, the trial clause included, and scope them to scoring. Add an explicit Check 2
paragraph that runs and compares a trial on a Fortune Teller board.
- **Compared with B:** strictly more conservative in scoring, where every case B would score stays missing.
  Identical to B in Check 2.
- **Code:** like B, it needs one small switch. The adapter refuses the trial in scoring, detecting it from the
  public eligible pair set before any pair is scored. The replay checker runs it.

The readings it closes:
- **A Check 2 decision state that already holds Fortune Teller or Satellite.**
  - The draft covers "a hypothetical trade whose resulting board holds Fortune Teller", which includes trades from a
    board that already holds it. There `mean_old` and every pair move.
  - There is no evidence for this case: Round 24 has 0 of 98 such boards with a Tarot used.
  - My text keeps A3's treatment explicitly: unscorable, reason "private history".
  - The size of the risk kept: Fortune Teller or Satellite is held in 1.15% of Round 24 k = 0 evaluations. Over 20
    independent firings that gives about 21% before any gate data; over 49 independent evaluations, about 43%. The
    evaluations within a firing are correlated, so the real figure is nearer the lower end. This is A3's accepted
    risk: nothing has been triggered there, and the gate finds it if it is there.
- **A chosen pair in Check 2, recorded or reconstructed, that buys Fortune Teller or Satellite.**
  - The acquisition rule concerns a draw's horizon, and a Check 2 evaluation ends at its next resolved action. So
    such a choice is compared like any other.
  - Satellite does not enter R's hand scores. Under A3 a trial on a Satellite board was never unscorable, and naming
    it here only removes a reading in which "acquires either joker" could apply.
- **The Fool in Check 2.** My text mirrors A3's list of operations (test the legality of, select, preview, or
  execute).

## Q4. Would B let a hidden value reach the scorer, or let the gate pass without being earned?

- **A hidden value: no**, under B or my replacement. The scorer reads the fixed empty default. The trial condition is
  computed from the public eligible pair set.
- **An unearned gate pass: no** for the Check 2 part. Every evaluation is compared on outcome, eligible pairs, chosen
  pair and next action, and pair statistics stay diagnostics, as A3 item 3 already says.
- **The real risk sits outside the gate.** Under B, a gate pass would be read as validating a scoring control whose
  Fortune Teller trials the gate tests at most a few times, at evaluations of unknown Tarot use. My replacement
  removes that reading, because scoring never relies on such a trial.

## Replacement text (replaces A3 v3 item 2's first paragraph in full)

> An anchor holding Fortune Teller or Satellite is unscorable with reason "private history". In scoring, within a
> draw, the same reason applies if either arm acquires either joker, or if an R trial evaluates a resulting board
> holding Fortune Teller; stop both arms of that draw and retain its full draw weight as missing. A recorded first
> decision that attempts to use The Fool, including BuyAndUse or a pack pick that uses it, makes the anchor
> unscorable with the same reason. Apply the same rule if either arm needs to test the legality of, select, preview,
> or execute a use of The Fool later in the horizon. In scoring, check these conditions before a decision can depend
> on the fabricated value.
>
> For Check 2, an evaluation is unscorable with reason "private history" under item 3 if its decision state holds
> Fortune Teller or Satellite, or if it needs to test the legality of, select, preview, or execute a use of The Fool.
> As an explicit exception to the scoring rules above, an R trial in a Check 2 evaluation that evaluates a resulting
> board holding Fortune Teller or Satellite does not make that evaluation unscorable. The replay checker runs the
> trial with `consumeable_usage` and `last_tarot_planet` initialized as in the next paragraph. It compares the
> evaluation's outcome, eligible pairs, chosen pair and next resolved action with the record under item 3, including
> a recorded or reconstructed chosen pair that buys Fortune Teller or Satellite. A mismatch fails the gate. This
> exception tests the approximation; it does not license the approximation in scoring. Report the pair statistics of
> such trials as diagnostics. The gate report lists every Check 2 evaluation this exception applies to separately. It
> names firing `1:980607:16:111` as the case known before the gate ran, and states that A5 was adopted after that
> trigger was seen and after the coordinator had seen that firing's Fortune Teller pair statistics.

The second paragraph of A3 v3 item 2 (`consumeable_usage` empty, `last_tarot_planet` unset, recorded as an
approximation, L_T and L_S unchanged) is unchanged. Check 2 still requires all 49 evaluations under A3 item 3.

## Fallback for rounds 2-3

I prefer the replacement above. I would accept B in round 2 only if it does all four of these:
1. It scopes "Check these conditions before a decision can depend on the fabricated value" so the sentence does not
   contradict B.
2. It keeps a Check 2 decision state holding Fortune Teller or Satellite unscorable.
3. It states that a chosen pair buying Fortune Teller or Satellite is compared in Check 2.
4. It mirrors A3's list of The Fool operations.

Either text is better than the default "A3 stands". Under the default the gate cannot pass, for a reason a
comparison would test directly, and nearly every Phase 2 state is left unscorable.

## Appendix: the two diagnostic scripts (run with `taskset -c 0,1 python3 -I`)

`ft_swaps.py`. Output: `{'swap': 455, 'best_pair_buys_ft:no_pass:tarot=0': 86,
'best_pair_buys_ft:no_pass:tarot>0': 8}`, with no swap that buys or sells Fortune Teller.

```python
import glob, gzip, json
from collections import Counter
ROOT = "/home/lostcase/personal_projects/balatro_rl/archive/round24"
c = Counter(); ex_list = []
for src in ("replay_952000", "replay_c2", "replay_c3"):
    for f in sorted(glob.glob(f"{ROOT}/{src}/exits/*.json.gz")):
        D = json.load(gzip.open(f))
        for ex in D["exits"]:
            r = ex.get("r_row") or {}
            d = ex["snapshot"]
            tar = (((d.get("consumeable_usage") or {}).get("totals") or {}).get("tarot") or 0)
            if r.get("outcome") == "swap":
                c["swap"] += 1
                if r.get("buy_key") == "j_fortune_teller":
                    c[f"swap_buy_ft_tarot{'>0' if tar>0 else '=0'}"] += 1; ex_list.append((src, D["deal"], ex["visit"], tar, r.get("r"), r.get("lb")))
                if r.get("sell_key") == "j_fortune_teller":
                    c["swap_sell_ft"] += 1
            if r.get("buy_key") == "j_fortune_teller":
                c[f"best_pair_buys_ft:{r.get('outcome')}:tarot{'>0' if tar>0 else '=0'}"] += 1
print(dict(c)); print(ex_list)
```

`ft_best.py`. Output: n 94, the highest r 0.0, 2 with r >= 0, 0 with r >= 0.15. The r values with a Tarot used are
-0.062, -0.064, -0.101, -0.114, -0.161, -0.214, -0.230 and -0.336.

```python
import glob, gzip, json
ROOT = "/home/lostcase/personal_projects/balatro_rl/archive/round24"
rs=[]
for src in ("replay_952000", "replay_c2", "replay_c3"):
    for f in sorted(glob.glob(f"{ROOT}/{src}/exits/*.json.gz")):
        D = json.load(gzip.open(f))
        for ex in D["exits"]:
            r = ex.get("r_row") or {}
            if r.get("buy_key") == "j_fortune_teller":
                tar = (((ex["snapshot"].get("consumeable_usage") or {}).get("totals") or {}).get("tarot") or 0)
                rs.append((float(r["r"]), tar))
rs.sort(reverse=True)
print("n", len(rs), "max r", rs[:5], "r>=0:", sum(x>=0 for x,_ in rs), "r>=0.15:", sum(x>=0.15 for x,_ in rs))
print("tarot>0:", sorted([x for x,t in rs if t>0], reverse=True))
```

A5: DISAGREE (replacement)
