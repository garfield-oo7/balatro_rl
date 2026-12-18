# Verdant Leaf can be worth playing with the cards debuffed

Astra independent review, 19 Dec 2026, `a81b4ef1`. Paths below use the filenames in
`scripts/`, `native/crates/balatro_native/src/`, `notes/decisions/v3/bu_bc_ppo/` and
`notes/decisions/advisor/`. Engine references use `core/` and `env/` for the pinned
`jd_src/crates/jackdaw-{core,env}/src/` at `02635fb9`. The clone and swarm brief paths are in
`verdant_council_brief.md:8-10,33-34`.

## 1. Keep judge as a provisional offline teacher

**Verdict.** I would use `judge` for exploration and would hold off freezing its labels for a clone.
Verdant Leaf debuffs playing cards while leaving joker scoring available. Selling any joker disables the boss
(`core/blind.rs:247-254,501-504`, `core/shop.rs:337-349`). Both choices can win.
I recounted 37 distinct deals with matching opening menu maxima across the four branches.
Judge won 25, never 22, if_needed 17 and always 13. Counting only games whose winner changed,
judge gained 12 and lost 0 against always, gained 8 and lost 0 against if_needed, and gained 4 and lost 1
against never (`verdant_branch.json:1-1345`, compare each row's `won` flags). Deal 1450362 shows why
I would keep both choices available. Only judge won, and it sold (`verdant_branch.json:299-331`).

**Strongest objection.** On fresh scratch deal 1452004 the teacher sold Card Sharp. The best play rose
from 13,050 to 18,810 chips, exactly as predicted. Then the teacher discarded. It lost the blind.
Keeping every joker won. In that branch the first Two Pair scored 21,060 and the second scored 65,520.
Card Sharp multiplies a repeated hand type (`core/joker/batch_b.rs:145-150`, scratch check below).
The branches also drew and played differently. This refutes the claim that a better immediate menu always
improves the outcome, without assigning the whole difference to one joker.

- **Timing and choice.** Every active hand decision gives judge another chance to sell, even after a discard.
  Waiting can reveal a better hand. The teacher also decides to sell before it considers planets, a winning play
  or a discard. It keeps on an equal score, and takes the first maximum among tied sales. A joker useful later can
  look worthless now. Judge ranks all held slots and then looks up the sale. If a protected joker ranked first
  while another could be sold, that lookup would fail. The mask excludes eternal jokers. I found no such failure
  in these rows (`bu_teacher.py:465-506,515-531`, `env/mask.rs:268-273`, `core/legal.rs:22-24`).
- **Sale accuracy.** The copy removes a joker, disables the blind and clears hand debuffs. It omits the
  payout and sale effects such as Campfire's multiplier (`bu_teacher.py:359-372`, `core/shop.rs:323-349`,
  `core/joker/batch_e.rs:170-178`). On scratch deal 1452011, selling Half Joker with Bull present gave
  8,864 chips on the actual menu against 8,520 predicted. Bull scores cash (`core/joker/batch_b.rs:165-170`).
  Keeping still led at 16,858. This supports checking sale estimates against real transitions. It gives no
  evidence for a higher win rate from a replacement rule.
- **Hidden information.** I found no use of future draws or random outcomes to choose the sale. After injecting
  the copy, `best_now` reads only the low menu, restricted to legal plays by the mask and action table.
  It resets score and target for the comparison. The scorer uses bounds for chance effects
  (`bu_teacher.py:359-372,387`, `bounds.rs:11-27,1054-1069`, `menus.rs:78-110`).
  The existing scramble test exercises the shop. I repeated that perturbation on both fresh Leaf openings.
  Every keep and drop score agreed to 0.01 chip (`tests/test_bu_teacher.py:23-28,58-70`, scratch check below).
  A separate risk is treating a suppressed menu as zero strength. With a Stone and Vampire or Midas Mask,
  dropping the suppressing joker can restore the menu and produce a false gain
  (`public.rs:29-30,390-409`, `native.rs:745-758`, `bu_teacher.py:525-526`).
- **What the pairing tests.** Each branch replays the same prefix and uses the environment win flag.
  The comparison changes which joker goes as well as when. Always and if_needed use a static ranking.
  The file records the opening menu and the menu just after selling, potentially on a later hand with fewer
  chips needed. It omits sale timing, slot and a same-hand score with every joker kept and debuffs lifted
  (`verdant_branch.py:22-56,62-79`, `bu_teacher.py:467-472,544-545`). I could not verify the separate
  7-9% and 35-75% costs in `teacher_dev.md:79-85` from these rows. The same development games helped
  select the rule (`verdant_council_brief.md:38-41`). Five disagreements with never are too few to
  claim a reliable advantage, especially after that selection.

## 2. Keep obs v3 and let PPO choose

**Verdict.** PPO, the learning algorithm that rewards actions associated with better outcomes, can learn
a conditional preference here. There is no evidence yet that it reliably identifies the best sale.

- Leaf is boss index 24. The ante bit is `v3[24]` and the live boss bit is `v3[52]`. The latter checks identity
  even after disabling the blind. Read the debuffed share in `global[232]` and the card flags alongside it.
  Hands left, discards, target and score are visible. Up to eight joker rows carry identity, position, sell
  value, edition and scoring fields (`public.rs:89-95,646-651,667-668,890-898`, `obscompat.rs:460-480`,
  `env/observation.rs:741-755,910-917,963-965,1007-1044`).
- The action mask allows selling each sellable joker during hand play. Action type 9 survives the idle filter
  (`env/mask.rs:193-211,268-273`, `core/legal.rs:22-24`, `obscompat.rs:43-44`, `table.rs:401-417,468-485`).
  The play menu scores the current board, including debuffs, as a fraction of chips still needed, capped at 3.
  Sell slots have no score preview. Shop rows are absent in hand play. The actor sees the menu, but its
  specialized hand scoring applies only to plays and discards. The critic, which estimates future reward,
  omits the five menu channels (`native.rs:704-754`, `menus.rs:4-5,78-110,120-144`, `shop.rs:41-42,1367-1370`,
  `v3_policy.py:11-23`, `slot_head.py:8-18`).
- Leaf is one of five showdown bosses. With all eligible and no reroll, about one in five Ante 8 boss draws
  is Leaf. Only surviving games supply hand decisions there (`core/run.rs:69`, `core/select.rs:163-201`,
  `jd_src/jackdaw/engine/data/blinds.json:91-198`). The replay found 37 openings in 2,000 teacher games,
  or 1.85%. PPO's training frequency is unknown (`teacher_dev.md:84-95`). A sale gives no immediate reward.
  The win bonus of 25 comes near the decision, but other plays and discards also contributed to the outcome
  (`obscompat.rs:90-92,622-652`).

**Strongest objection.** Rare visits and no per-joker preview can leave a legal sale practically unexplored.
If that persists, compare wins on matched boards where the decision could matter. An owner-approved
public score estimate for each sale would add information. A forced choice, action restriction or reward for
selling would dictate strategy. I recommend none of these changes now. Extending the v3 vector would invalidate
the fast trainer's fixed 185-value layout (`v3_amx.cpp:566,824,1239`, `v3_metal_train.mm:102,2724`,
`AGENTS.md:209-217,290-291`).

## 3. Keep option A

**Verdict.** I recommend the pure PPO control first, with three training seeds at 30 million steps each,
subject to the owner's decision and nightly launch approval. Leave the teacher paused. The swarm counted 78 no-sales among 80 Leaf
losses. It never established how many a sale would rescue (`bu_swarm_brief.md:334,428`,
`bu_bc_ppo_decision_brief.md:39-47`, `AGENTS.md:71-74`).

The two v7 scratch summaries give 22 + 42 = 64 wins in 2,000 games. Substituting the paired change of
12 wins would give 76/2,000, or 3.8%, assuming the same prefixes and all other outcomes unchanged.
Even winning all 37 would give only (64 - 13 + 37)/2,000 = 4.4%. These are development calculations.
The separate 30% teacher gate remains untested (`teacher_dev/dev_v7_summary.json:1-13`,
`teacher_dev/dev_v7_more_summary.json:1-13`, `teacher_dev.md:69,84-95`,
`bu_bc_ppo_decision_brief.md:17-22`).

**Strongest objection.** A weak teacher could still expose a clone to useful rare actions.
Only a matched comparison with a clone can test whether that head start helps. Option A supplies the
control needed for that comparison while leaving the question open (`bu_bc_ppo_decision_brief.md:19-22,42-47`).

## Scratch check

I checked the first active Leaf hand in deals 1452000 through 1452099 with one teacher process.
Only 1452004 and 1452011 reached it. I replayed those two examples separately. No trained network ran.
On 1452004 the first two judge actions were `verdant_sell` on slot 2 and `discard_to_improve`.
Keeping gave successive chip totals of 0, 21,060 and 86,580 with Two Pair played zero, once and twice.
To reproduce the two openings and branch outcomes, run this from the worktree root with
`.venvs/py-j130/bin/python -B`. For the hand trace, read `why`, the selected entity, `p.chips_scored`
and `snap["hands"]` at `verdant_branch.py:48-51` on each decision
(`bu_teacher_run.py:34-58,85-94`, `verdant_branch.py:22-56`).

```python
import json, random, sys
sys.path.insert(0, "notes/decisions/v3/bu_bc_ppo")
import verdant_branch as v
import bu_teacher_run as run
env = run.make_env("TEACH")
for deal in (1452004, 1452011):
    sc = v.bt.Scorer(run.make_env)
    g = run.play(env, deal, False, sc)
    obs = v.to_branch(env, g)
    snap = json.loads(env.native.snapshot())
    p = v.bt.public_state(snap)
    legal = v.bt.legal_actions(env.table_tuples(), env.action_masks())
    def scores(s):
        return [round(sc.best_now(s, i), 2) for i in [None, *range(len(p.jokers))]]
    alt = json.loads(json.dumps(snap))
    random.Random(7).shuffle(alt["areas"]["deck"])
    alt["rng"]["streams"] = {k: random.Random(8).random() for k in alt["rng"]["streams"]}
    alt["rng"]["hashed_seed"] = random.Random(9).random()
    print(deal, [j.key for j in p.jokers], scores(snap), scores(snap) == scores(alt))
    for a in legal:
        if a.type == v.bt.SELL_J:
            sc.env.inject_snapshot(json.dumps(snap))
            post = sc.env.step(a.index)[0]
            print(a.entity, round(v.top_menu(sc.env, post) * p.blind_target))
    for rule in ("judge", "never"):
        print(rule, v.finish(env, v.to_branch(env, g), rule))
```
