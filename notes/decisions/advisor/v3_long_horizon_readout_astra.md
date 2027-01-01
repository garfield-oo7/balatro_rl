# Does the longer-horizon result stand?

**Yes. Both frozen bars pass.** I found no blocker to using 0.995 as the proposed base. Performance on fresh deals remains unknown.

## Independent recount

I used a separate Python script on the compressed game records and training logs. The plan at `43fbfda2` matches the SHA-256 recorded before training (`logs/launch_log.tsv:9-12`).
Each copy played game seeds 1,100,000 through 1,100,999 exactly once. The extra s1 to s3 records in the anneal archive match by deal, outcome, steps and actions. I counted them once.
All 156 new archive files passed their hashes. All 12 final models matched their training ledgers and evaluation records. Each passed 200M steps. Every training deal had its copy's TRAIN prefix.

| Training seeds | Wins per 1,000 deals, in order | Total |
|---|---|---:|
| Compact s1 to s3 | 481, 429, 434 | 1,344 |
| Anneal s7 to s9 | 441, 392, 464 | 1,297 |
| Gamma s19 to s24 | 535, 555, 516, 516, 525, 526 | 3,173 |

| Measure | Old six | New six | Gain in points | 95% t interval | Bar |
|---|---:|---:|---:|---:|---:|
| V3_DEV | 2,641/6,000 = 44.0167% | 3,173/6,000 = 52.8833% | +8.87 | +5.66 to +12.07 | +4 |
| Training after 190M | 43.2081% | 51.4932% | +8.29 | +6.29 to +10.28 | +3 |

I averaged logged win rates within each copy, then weighted copies equally. The intervals use variation within the three recipes and nine degrees of freedom. The point estimates decide (`prereg.md:47-65`).
Against s7 to s9 alone, the gains are +9.65 points on V3_DEV and +8.77 in training. The weakest new copy beat the strongest old copy by 3.5 points.

## Did the agents earn the wins?

Every win ended at Ante 9 after eight beaten bosses and 24 blind positions including skips. Every loss ended in game over. Hand totals matched recorded chips on all 206,312 fights.
The 225 old and 255 new wins below the final boss target all had Mr. Bones, at least 25% of target and no hands left. That explains the apparent exceptions.

| Check | Old | New |
|---|---:|---:|
| Truncations, forced exits, dead ends, masked actions, move cap hits | All zero | All zero |
| Longest game, 1,000-step cap | 302 | 360 |
| Score predictions outside bounds with a known visibility exception | 682/99,732 | 525/90,024 |
| Unexplained mismatches or failed joker-order checks | 0 | 0 |
| Hand-card moves | 0 | 808 |

`behaviour.py:18-21` silently reads missing truncation and forced-exit fields as zero. I checked `mech[0]` directly (`scripts/v3_eval.py:167`). The zero dead-end count applies to evaluation. Training recorded 11 old and 17 new.
Every step reconciled with actions and targeting or move decisions. Illegal actions raise errors (`engine.rs:66-71`). Only s21 and s23 moved hand cards. The other four new copies won 2,132/4,000.
The policy chose before offer logging and joker-order analysis. Both passed its action through unchanged (`scripts/v3_play.py:291-304,417-438`, `scripts/joker_order_check.py:265-285`).
I found no new hidden input. Both sides used the same public observation rules. The score check flags The Hook or face-down cards as possible causes (`public.rs:516-582`, `obscompat.rs:793-843`). The records cannot prove every observation was leak-free.

## Could code changes explain the gain?

Only gamma changed the effective learning recipe against s7 to s9. It also changes reward scaling (`scripts/train_ppo_baseline.py:1150-1172`). The compact copies lacked the fading sell floor.
The commits differ, `7d7c4467` and `43fbfda2`. The native engine hash was identical (`e1001479297e` prefix), as were the observation flags and both pinned evaluator hashes. Those hashes omit the policy and AMX code.
I checked the diff. Copier features stayed off (`scripts/v3_policy.py:596,671-681`, `scripts/v3_metal_train.py:715`). Recovery saves changed, the log interval remained 10, and evaluation split the work differently and logged offers.
The s7 control matched all 1,314 non-clock log values I compared through step 953,418, its last logged update. All 30 summary fields matched for each rescored parent (`logs/control_g99_s7.log:1517-1536`, `logs/parents_again.log:3-5`).
Together these checks make code drift an unlikely explanation. The smoke alone cannot establish identical 200M training trajectories or per-deal replay.

## Corrections to the readout

- `readout.md:18` reports s24 at 3M because `curves.py:21-22` starts there. It already averaged 1.122 sales per game in the block ending at 2M (`logs/v3_gamma995_s24.log:1557-3169`).
- `readout.md:35` rounds twice. 72,298 packs over 6,000 games is 12.0497, or 12.0 to one decimal. At 150M, a strict preceding 5M window gives 45.5%. The extra 100,000 steps allowed by `curves.py:20` give 45.4%.
- `readout.md:38-44` correctly reports late conversion rising from 57.2% to 66.5%. Violet Vessel losses were 458/776 and 486/848. Those rates do not establish equal difficulty.
- `readout.md:57-63` needs a source for the 53% start rule. `decisions.md:93` specifies the confirmation panels but gives no such cutoff. The data cannot predict how little the result will fall on fresh deals. The 50% milestone remains open.
