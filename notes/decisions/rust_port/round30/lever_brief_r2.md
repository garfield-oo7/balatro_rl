# Round 30 choice-of-lever council: round 2 brief (both seats)

Written 23 Nov 2026 by the Round 30 thread. Round 1 used `round30/lever_brief.md` (sha256 5eca343d...); read it again
for the goal, the hard constraints, the files and your limits, which all still apply. Repository root:
`/home/lostcase/.t3/worktrees/balatro_rl/round30-notes`; raw data under
`/home/lostcase/personal_projects/balatro_rl/archive/round29/`.

## Round 1: the seats disagree

- **Sol** (`notes/decisions/rust_port/advisor/round30_lever_sol_r1.md`): Round 30 = a no-games records study of the
  Ante 7-8 losses and the shop decisions before them (Ante 7 Big Blind first). A pilot follows only if the records
  show a repeatable, affordable scoring upgrade. Direct win effect 0; a later shop intervention planned at +0.1 to
  +0.3 points.
- **Opus** (`notes/decisions/rust_port/advisor/round30_lever_opus_r1.md`): Round 30 = DC, a scripted rule that buys
  the Director's Cut voucher when offered and uses its $10 boss reroll against a frozen short list of deadly bosses
  (Wall, Needle, Water at Antes 5-7; Vessel, Acorn, Heart at Ante 8), as LHF2RR78DCAOa4 vs LHF2RR78AOa4, primary the
  deal-paired win difference. First a no-play voucher list (F1), a RerollBoss path check, and a spent-deal Stage A
  that can stop it. Forecast +0.5 points (range +0.3 to +0.8).

Read both notes in full.

## What the thread checked (against the raw records; verify anything you rely on)

1. **Ante 8 Boss win rates (control world, 3,000 Stage B control games, deduplicated by copy and deal):** Leaf 38/57,
   Bell 35/55, Heart 16/62, Acorn 12/71, Vessel 3/55. This matches the Opus note exactly.
2. **Ante 7 Big Blind:** in the control world, 209 losses among 878 entrants. Sol's 241 of 947 is the LHF world
   (treatment game where played, control for the zero fills). Both are correct for their world; say which world
   each number comes from.
3. **No voucher rows in the event stream.** In the B00-B04 control checkpoints, `events` holds only NextRound,
   Reroll, BuyCard, SellJoker, OpenBooster, PickPackCard, UseConsumable and SkipPack. No RedeemVoucher row and no
   `v_` key appear. Whether that means the network never redeems a voucher, or that the recorder does not log
   redemptions on this route, is not settled.
4. **Director's Cut availability:** the 341 of 5,412 in `rust_port/shop19/facts/out/money.txt:65` counts unbought,
   surplus-affordable voucher offers at Ante 4+ shop **visits**. A voucher stays for the whole ante, so it repeats
   across that ante's visits. It is a share of offer-visits, not of games or antes. The 35% "games that would own
   it" is an estimate until F1 exists.
5. **Earlier voucher work:** `scripts/voucher_rule.py:36` excluded `v_directors_cut` from shop19's AOV whitelist, and
   `scripts/compat_env.py:11` notes that action type 21 (RerollBoss) is skipped in that wrapper. The Opus note's
   statement that the agents have never had a RerollBoss path is consistent with this; the path check is still
   open.
6. **Loophole question (Opus's own flag):** DC wins more by choosing an easier final boss through a paid in-game
   feature. AGENTS.md calls loopholes failures (stalling, reward hacking). The council should state whether it judges
   DC honest. If the council picks DC, the thread tells the owner before any fresh game.

## The question for round 2

Having read both notes, answer:
1. Do you AGREE with the other seat's recommendation, or with a merged definition of Round 30? If you DISAGREE, name
   each blocking objection, with the evidence.
2. Specifically: Opus's DC begins with facts too (F1 voucher list, RerollBoss path, Stage A that can stop it). Sol's
   study is open-ended. Is the better Round 30 (a) Sol's records study, (b) DC with its facts and stop rules, or
   (c) a merged facts stage that checks DC's feasibility and Sol's Ante 7-8 trace together, with a frozen rule for
   what goes forward? Say which, and why, in terms of the expected win gain per Mac hour and the risk of another
   null round.
3. Check the other seat's key numbers you rely on (recompute at least the two that matter most to your answer), and
   say which you confirmed and which you could not.
4. Rule on DC's honesty (item 6).

## Output

- Sol: `/home/lostcase/.t3/worktrees/balatro_rl/round30-notes/notes/decisions/rust_port/advisor/round30_lever_sol_r2.md`
- Opus: `/home/lostcase/.t3/worktrees/balatro_rl/round30-notes/notes/decisions/rust_port/advisor/round30_lever_opus_r2.md`

Shorter than round 1. Same limits as round 1 (read-only, no games, no commits, at most 2 cores; scratch under
`/tmp/round30_lever_<seat>/`). End with exactly two lines: `VERDICT: AGREE` or `VERDICT: DISAGREE`, then
`RECOMMENDATION:` naming the Round 30 definition you support in one sentence.
