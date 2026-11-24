# Round 32 Phase 0 facts brief: archive joins (child D)

Read /home/lostcase/.claude/plugins/cache/cursor-plugins/pstack/0.15.44/skills/poteto-mode/worker.md before anything else.

## Goal

Round 32 is a spent-deal **shop-records facts pass** on the baseline LHF2RR78AOa4 (AO v1). It replays the baseline on
1,655 spent games and records every shop and pack decision with shelves, cash, board, deck and hand levels. Nothing new
acts in the games. The agreed text is `notes/decisions/rust_port/round32/lever_decision.md` (read all 12 items). Your
job is **Phase 0's archive joins** (item 6): what the existing Round 29 records answer before any new capture, the
frozen sample list, the per-cell numbers the gates use, and the data that lets the pre-registration freeze each
candidate's trigger. Facts with evidence and a rerunnable script, not a plan.

Repository root (branch `round32`): `/home/lostcase/.t3/worktrees/balatro_rl/round32`. Archive (git-ignored):
`/home/lostcase/personal_projects/balatro_rl/archive/round29/out/` (format and loaders:
`notes/decisions/rust_port/round31/facts/plan_facts_ops.md` section O1; reuse `scripts/round30_check.py` `world()`
rather than a new loader). Pairs: `data/round29_lhf_980000/pairs.csv` and its README. Python:
`/home/lostcase/.cache/jdvenvs/py-rust023/bin/python`. Earlier council recounts you may read and reuse (verify, do not
copy): `/tmp/round32_lever_sol/round2_check.py`, `round3_prefix.py`; `/tmp/round32_lever_opus/r2_sample.py`,
`r2_reach.py`, `r3_order.py`, `a1.py`-`a8.py`. Floor source: `notes/decisions/rust_port/round30/facts/trackS.md:168-185`.

Terms: a **copy** is one of the three shop13c finals (s1, s2, s3); a **deal** is a game seed; a **copy-deal** is one
game. The **world** is the Round 29 LHF2RR78AOa4 world on 980000-980999 (played treatment game where Round 29 played
one, the LH2RR78AOa4 control game elsewhere), 3,000 games, 105 wins. A **cell** is (ante, Small/Big/Boss).

## Tasks

D1. **The sample list.** Rebuild item 2's sample: every copy on the 500 deals with the smallest SHA-256 of the UTF-8
string `round32-shop-records-v1:<deal>` (decimal deal), plus every other copy-deal whose world game reached the Ante 8
Boss. Confirm 1,655 games on 599 deals (544 / 542 / 569 by copy) and 341 Ante 8 Boss arrivals (186 inside the 500).
Write the keyed list as `notes/decisions/rust_port/round32/lists/sample.tsv` with columns: run order index, copy, deal,
hash rank, in-500 flag, A8-Boss-arrival flag, world source type (played treatment / control fill), the archive file
(path relative to `archive/round29/out/`) holding that game, the world end cell, won flag, design weight (item 2:
arrival 1, other 2), and the sha256 of that archive file (the archive binding). Output must be deterministic: sorted by
run order, no timestamps, so two runs give the same sha256. `phase0_joins.py` takes `--archive-root` (default
`/home/lostcase/personal_projects/balatro_rl/archive`); the worktree has no `archive/`, so check how
`round30_check.world()` finds it and pass the root explicitly. Run order per item 10: all 341 Ante 8 Boss arrivals first (in hash order of their deal, copies
s1-s3 within a deal), then the remaining games of the 500 deals in hash order. Print its sha256.

D2. **World cells.** For every cell with losses: world losses, arrivals, clears, the fraction of that cell's clears
that went on to win, item 9's conversion (half that fraction; 1 at the Ante 8 Boss), and the per-cell ceiling
`100 x losses / 3,000 x conversion`. Reproduce Opus r3's numbers (Ante 8 Boss 7.87, Ante 7 Boss 1.48, ...) or explain
any difference. The same with the sample's design weights.

D3. **Shop decisions in the archive** (sample games, by ante 1-8 and copy, losses vs clears vs wins where useful): shop
visits; network purchases by card set (Joker, Planet, Tarot, Spectral, playing card, each pack kind, voucher);
consumables used, by set and target; sells; rerolls split into network vs RR78 and their dollars; R trades; pack opens
and picks by pack kind; cash at shop entry and exit; interest paid. State which event stream each count comes from.

D4. **What the archive cannot answer.** Confirm whether any shelf, offer or pack-content information exists in the
Round 29 records (and in the Round 31 pilot records at
`/home/lostcase/balatro_backup/from_mac/round31/out/`), and list which item 4 fields are absent. One line per field.

D5. **The mask check from data.** Count every shop-phase action type taken in the sample (by its action-table name),
and list engine shop actions that never occur (for example voucher redemption). This feeds the code-side mask check.

D6. **Inputs for freezing triggers.** For each candidate class family in item 7's priority (Planets / Celestial packs;
Tarots / Arcana packs; Standard packs; Spectral packs; vouchers; the reroll economy; economy obstacles such as cash
below the interest cap; joker trades), compute the **largest exposure any trigger in that family could have** from
archive fields alone, as a function of the earliest point at which the trigger may act, keyed to the next actual blind
(item 3: the blind the shop leads into, across ante changes and skips), for each earliest ante A = 1..8: the weighted
count of losing sample games that visit a shop leading into a blind of ante >= A before their loss, by loss cell, and the resulting E_max upper
bound (item 9 formula, every later loss cell, and separately within horizon "through the next ante's Boss"). This says
which ante conditions leave a class any room to reach the 0.363 floor; it is not the class's exposure (offers are
unknown until capture). Also give, **as descriptive context only** (outcome-conditioned; a trigger may use only public decision-time fields),
for the losing games at each named cell, the cash at the last shop before the loss
(quantiles) and how often the hand type played most in the losing blind had been levelled.

D6b. **The identity-pair list (item 5b).** Build the 30 on/off pairs from the sample in hash order: walk the sample's
deals in hash order and take the first game covering each required feature (network buy, network reroll, RR78 reroll
without a trade, RR78 reroll followed by a trade, pack open and pick, a real AO swap, an Ante 8 loss, a win, a played
treatment source game, a control-fill source game), then fill to 30 in hash order. Name the feature(s) each game
covers and report any required feature the archive streams cannot detect. Write it as
`notes/decisions/rust_port/round32/lists/identity30.tsv` (deterministic, with sha256).

D6c. **Decision counts.** Per sampled game: shop visits, network shop decisions (steps in the shop phase), pack
decisions, RR78 helper steps, R trade checks, AO steps. Mean and p95 per game; total for the sample. This times the
artifact size per decision for the disk estimate.

D7. **Timing of the archived games** for the cost forecast: worker-seconds per game (the `seconds` field) for the
sample vs all games, by copy and end ante, and the projected replay hours for the sample in item 10's run order at the
Round 29 rate (cumulative hours at the point the 341 arrivals are done, and at 100/250/400/500 deals).

## Limits

Read-only for the repository except your outputs: do not edit or commit tracked files. Outputs:
`notes/decisions/rust_port/round32/facts/phase0_data.md`, `notes/decisions/rust_port/round32/facts/phase0_joins.py`
(rerunnable, reads only the archive and pairs, prints every number the note uses),
`notes/decisions/rust_port/round32/facts/phase0_joins.out`, and `notes/decisions/rust_port/round32/lists/sample.tsv`.
Also `notes/decisions/rust_port/round32/lists/identity30.tsv`. Scratch under `/tmp/round32_phase0_data/`. No games,
no Mac access, at most 2 cores (`nice -n 10 taskset -c 0-1`).

## Output

The note: one-paragraph summary, then D1-D7 (with D6b, D6c), ending with a "Files read" list for the disclosure
section; every number traced to the script output line. Plain language; mark
anything inferred. Your final message: the paths, the sample.tsv and identity30.tsv sha256, and a 10-line summary.
