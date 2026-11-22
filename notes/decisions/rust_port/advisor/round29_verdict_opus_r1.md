# Round 29 Stage B verdict: Opus seat, council round 1

Reviewer: Opus 5.5 (claude-opus-5-5, high), read-only, 23 Nov 2026. The built-in advisor tool (Fable) was consulted twice,
before writing and on the draft; every point taken from it was checked against the files below.

Files read, in the checkout `round29-sched` at 1a9ea6368 unless named otherwise:
- `notes/decisions/rust_port/round29_plan.md` (sha256 e7e6a836..., equal to the freeze row, campaign log line 996)
- `notes/decisions/jackdaw_rust_upgrade_campaign.tsv`, Round 29 rows from 2026-11-21T15:27Z (lines 1004-1026)
- `round29/stageA/{sizing.json, stageA.json}`, `round29/stageB/{readoutB.json, readoutB.txt, readoutB.receipt.json,
  chunks.tsv, progress.tsv, lists/B??_chunk.txt, lists/B??_lists.txt}`, and outside the checkout
  `~/personal_projects/balatro_rl/jobs/round29/logs/stageB_linux_status.txt`
- `scripts/round29_check.py` (identical to the run head e1bb69cf9), the Round 29 panel admission and export in
  `scripts/rust_shop_panel.py` at e1bb69cf9, `scripts/boss_list.py`, `AGENTS.md` "Joker reorder:
  never drop it", `round29/build_report.md`
- the raw outs `~/personal_projects/balatro_rl/jobs/round29/out/B{00..19}_{control,treatment}` (results.json.gz and
  ckpt/*.jsonl.gz), read with stdlib Python at nice 19. My scripts are throwaway files in the session scratchpad.

## Summary

The Stage B evidence is valid under the frozen plan, and HELPS follows from it. I recomputed P, its interval, the
per-copy values, exposure, the floor, Δ1, the wins and the sizing number from the raw games, and every one matches the
readout. All logged hashes match the files. The two pauses touched only control jobs, which resumed cleanly from whole
checkpoint lines. I found no blocking item. I AGREE with promoting LHF2RR78AOa4 and running the descriptive panel,
under the conditions in Q2.

Wins did not move: 104 of 3,000 control games won, 105 of 3,000 with the treatment filled in. The gain in blinds is real,
but this N cannot detect the size of win gain it could plausibly bring. The report must say this plainly (Q3). Three
declared secondaries are missing from the readout and must be added in a separate supplement file before close-out (Q4).

## Q1. Is the Stage B evidence valid, and does HELPS follow?

Yes on both counts.

**Recomputed from the raw outs** (20 chunks, 4,282 games, no game seen twice):

| Quantity | Readout (`readoutB.json`) | Recomputed |
|---|---|---|
| Control games | 3,000 (all 3 copies x 980000-980999) | 3,000, set equal to the full grid |
| Treatment games | 1,198 eligible + 84 skip check (`pair_stats`) | 1,282 |
| P | +0.1527 [+0.1083, +0.1970], sd 0.7159 | +0.1527 [+0.1083, +0.1970], sd 0.7159 |
| Non-zero deals | 236 | 236 |
| Per copy | +0.144 / +0.167 / +0.147 | +0.144 / +0.167 / +0.147 |
| Exposed pairs per copy | 391 / 376 / 373 (`measures.exposure`) | 391 / 376 / 373 (from `lh_log`: `lhf` 1, `changed` 1) |
| Δ1 | -0.0676 (`measures.delta1`) | (182 - 263) / 1,198 = -0.0676, from the first-F-fight table below |
| Wins gained / lost | 3/5, 2/0, 3/2 (`measures.wins.per_copy`) | 8 gained, 7 lost |
| Skip-check pairs with a different blinds count | 0 (gate `end_to_end`) | 0 of 84 |
| Games whose blinds differ from their beaten blind rows, or wins without 24 | 0 (gate `accounting`) | 0 |

**Gates.** All seven gates pass with empty failure lists (`readoutB.json` keys `gates` and `gate_failures`). All 20
`stageB/lists/B??_chunk.txt` end in PASS with 150 control games each, and their treatment counts sum to 1,282. All 20
`B??_lists.txt` end in a lists-b line with the list's sha256. The committer log records all 20 chunks as checked and
committed (`stageB_linux_status.txt`, last line 2026-11-22T16:50:43Z).

**Sizing record** (`stageA/sizing.json`, sha256 1384bb0d, equal to the log row of 2026-11-21T20:05Z; e_min 217 is
the lowest `measures.exposure` count in `stageA/stageA.json`, copy 1, 217 of 226):
- s_A 0.61539, s_plan 0.67693, so 7.85 x s_plan² / 0.06² = 999.2. Rounded up to a multiple of 50 that is 1,000, so
  N = 1,000 (plan line 399). It was close to the line, and the rule was applied exactly.
- N is at most 1,800, so no council confirmation was needed (`council_confirms` false, `approval_sha256` empty, which
  is correct).
- S1 to S5 are all false. The S5 figure is 1,000 x (3 x 93.88 + 1.1617 x 132.16 + 0.0933 x 131.92) x 1.42 / 43,200 =
  14.7 h, under 40 h. q = 0.1 x 560 / 600 as the plan defines it.
- The exposure floor is ceil(0.5 x 217 x 1,000 / 600) = ceil(180.8) = 181 (plan line 411). The lowest copy has 373,
  about twice the floor.

**The deal block.** The block is 980000-980999, the first 1,000 of the reserved 980000-982499 (plan line 381). The
freeze-time rescan found no earlier game in 980000-986999 (campaign log line 996). The handoff reserves the block
(`handoff.md` line 5).

**Schedule and machines.** `chunks.tsv` sha256 41a14432, equal to the schedule row and to its first commit de460a334.
All 20 chunks ran on the Mac, as amendment A1 schedules them, and `reassignments` is empty. Amendment A1 was logged
before any Round 29 job and changes no rule, gate or deal, so it is a valid dated amendment.

**Deadline.** The first launch was 2026-11-21T20:22:51Z (04:22 SGT 22 Nov) and the last chunk check
2026-11-22T16:50:43Z (00:50 SGT 23 Nov). That is about 20.5 h, well inside the seven days (plan line 422).

**The pauses and resumes.** Both pauses stopped a control job before its chunk's lists-b step:
- B11 control kept 96 checkpointed games.
- B16 control kept 139 checkpointed games.

In both chunks the treatment list was derived only after the full control finished, so no treatment job was
interrupted. Every game is seeded by its deal, so resuming from whole checkpoint lines cannot change any game's
outcome. In the raw checkpoints, B11_control and B16_control each have 150 lines, 150 unique (agent, seed) pairs,
no duplicates and no unreadable line. Their treatments (76 and 51 lines) are clean too. The only effect is on wall
time, which nothing in the verdict uses. The resume at 14:27Z lost one WAIT_BUSY cycle to a pgrep self-match (log
line 1025). That is cosmetic.

**No interim looks.** None of the 40 per-chunk logs prints blinds, wins or P: they report gates and game counts only,
as plan line 426 requires.

**Joker reorder.** Every one of the 40 outs has changed AO events (at least 25 per out), which agrees with the logged
`ao_check.py` PASS. Both arms carry `ao=True`.

**Verdict logic** (plan lines 406-414): there is no gate failure, the lower end +0.1083 is above 0, and every copy is
above 181. So the result is HELPS, and the route on plan line 418 applies.

## Q2. Promote LHF2RR78AOa4 and run the panel?

**AGREE.** The route was fixed before the data, the evidence is valid, and the effect is on fresh deals with all three
copies positive and similar. Conditions before the promotion is recorded in `notes/decisions/handoff.md`:

1. **Both council seats AGREE** on this verdict note pair. This is the protocol's result council.
2. **Launch the panel at the run head e1bb69cf9**, with the HELPS receipt (`readoutB.receipt.json`, sha256 d6ac05f9).
   The launch admission (`rust_shop_panel.py` at e1bb69cf9, lines 1464-1470) requires a readout with tool, verdict
   HELPS and build head equal to the head, the `helps` receipt bound to the readout's sha256, the arm LHF2RR78AOa4, all
   three copies and exactly 100000 + 300. It does not check the readout's `status` field (a deferred item in
   `build_report.md` line 341). Here status is PASS, so the operator confirms that by hand and logs it. The validity
   check `cmd_panel` (`round29_check.py:1741-1760`) and the export (`rust_shop_panel.py` lines 1528-1536, which needs
   the `panel` receipt) also refuse any other head. Do not regenerate `readoutB.json`: its sha256 is bound in the
   receipt.
3. **Check the reorder separately.** The never-drop refusal in `finalize_panel.py` was merged after the run head
   (eee066831 is not an ancestor of e1bb69cf9, and the run head's `finalize_panel.py` has no AO check). Run
   `scripts/ao_check.py` from a current checkout on the panel output, and log its PASS, before the panel row is
   exported.
4. **Validate the panel before export.** It must pass `round29_check.py panel` (validity only) before the row goes into
   `data/`. The row is labelled descriptive: the plan (line 527) says it cannot change the verdict.
5. **The handoff entry states the win result honestly** (Q3): "baseline by blinds; win rate unchanged within
   [-0.22, +0.29] points".

I would record the promotion once conditions 1 and 5 are met. The panel row itself waits for 2-4. The baseline change
also affects later work. Name that in the handoff: any running or planned experiment whose control is LH2RR78AOa4,
such as shop26 Stage C's pinned code, keeps its frozen control unless its own plan is amended. Also update the stale
handoff header ("Round 29 (LHF) to FACTS and PLAN", `handoff.md` line 3).

## Q3. Blinds went up and wins did not. What does it mean, and how should it be reported?

### The numbers

- **Stage B:** 8 wins gained and 7 lost in 3,000 paired games. The paired win difference is +0.0003
  [-0.0022, +0.0029] per game (`measures.wins`). The control won 104 of 3,000 (3.5%), the filled treatment 105.
  Only 15 of the 1,198 eligible pairs changed their win outcome. Every other pair was a zero by construction or did
  not change.
- **Stage A** (spent deals, descriptive): 7 gained and 2 lost.

### How the gain arises

**The F fight itself, first.** This is the unconditioned evidence, built from each pair's first F fight, which both
arms start from the same state:

| First F fight | Old rule won | Old rule lost |
|---|---|---|
| LHF won | 902 | 114 |
| LHF lost | 33 | 149 |

Losses fall from 263 to 182 of 1,198 (this is Δ1). By boss, as saves by LHF / new losses by LHF:

| Boss | Saves by LHF | New losses by LHF |
|---|---|---|
| Fish | 29 | 7 |
| Mark | 33 | 5 |
| Wheel | 29 | 8 |
| House | 23 | 13 |

The House is the weakest: LHF loses about one fight from an identical state for every two it saves. The F loss share
falls at every ante (`measures.loss_share`). Summed over the four bosses, losses go from 49 to 28 at Ante 4, 93 to 71
at Ante 5, 150 to 106 at Ante 6 and 87 to 60 at Ante 7.

**Where the gain shows up.** This split conditions on the control's outcome, so it is not causal. A pure re-roll of
the fight would also put saves in one group and losses in the other. Only the net, P, is causal.
- Pairs where the control died at an F boss at Ante 4-7 (379 pairs): +486 blinds, or +0.162 per deal. In 152 of them
  the treatment went further: on average +4.4 blinds after an Ante 4 death, +3.7 at Ante 5, +3.2 at Ante 6 and +2.8 at
  Ante 7.
- The other 819 eligible pairs: -28 blinds, -0.009 per deal. They split 73 up and 87 down. This group mixes noise
  after divergence (plan section 12, "The Wheel's stream after divergence") with 27 of the 33 same-state first-fight
  losses by LHF.

**Why the saves rarely become wins.** The 152 saved games mostly end soon after at the next scaling wall:
- 20 end at Ante 5, 36 at Ante 6, 52 at Ante 7 and 38 at Ante 8. Six won.
- The commonest deaths are an Ante 7 Big blind (28) and an Ante 8 Boss (31).
- A deck that nearly lost at an F boss is a weak deck. Getting it past one boss buys about three blinds, not the
  scoring needed for Antes 7-8.
- Saved games that reach Ante 8 won 6 of 44 (14%). Control games that reach Ante 8 won 104 of 334 (31%). Six of 44 is
  a small count, so treat this as descriptive.

**The seven lost wins** (the control won each of these games):
- Two are same-state LHF losses at the first F fight, each in a game the old rule went on to win: 980617 copy 3
  (Ante 7 House) and 980789 copy 1 (Ante 6 Fish).
- Two are losses at a later F fight, after a first F fight both arms won: 980051 and 980543 copy 1, both at the
  Ante 7 House.
- Three are post-divergence deaths at other blinds: two Ante 8 Acorn bosses and one Ante 7 Big blind.

**The eight gained wins.** Six are F-boss saves at Ante 6-7. Two are post-divergence (980579 copy 3 and 980817 copy 1,
where the control died at a Big blind).

### What it means for the goal, and how to report it

- **Wins: underpowered, not absent.** Six wins from 152 saves is about +0.2 points gross. That is below the win
  interval's half-width of about 0.25 points, so N = 1,000 could not have detected the win gain LHF can plausibly
  bring. The honest statement: "LHF raises blinds by 0.15 per game [0.11, 0.20]. The win rate is unchanged within
  [-0.22, +0.29] percentage points on a 3.5% base, so a gain above about 0.3 points is unlikely. LHF mainly turns
  Ante 4-7 deaths into Ante 6-8 deaths."
- **Pooling Stage A** (`stageA.json` `measures.wins.per_copy` 2/1, 3/1, 2/0; 15 gained and 9 lost over both stages) hints at a small positive. Stage A is spent deals and was
  never verdict evidence (plan section 7). Report it in the notebook as descriptive context, not as a combined test.
- **The route does not change.** I agree with the plan. Wins were declared a descriptive secondary before the data
  (plan line 415). The win difference is not negative. Blinds are the project's declared progress metric while wins
  are rare. LHF uses public information only (the `honesty` gate passed on every chunk). From identical
  states it wins more first F fights than it loses at all four bosses, by a wide margin at three and a narrow one at
  The House. Changing the route
  now because of a secondary would be choosing the rule after seeing the data.
- **The lesson for the next lever.** The binding constraint on wins is deck strength at Antes 7-8: the shop and
  economy, plus the Ante 8 bosses Acorn, Vessel and Heart, which kill 157 control games. Hand play at four bosses is
  not that constraint. The next choice-of-lever council should get this decomposition. A House-specific refinement is
  a candidate for later, since 13 same-state losses is the largest cost cell.

## Q4. Missing declared secondaries

Plan line 415-417 declares these. Status in `readoutB.json`:

| Secondary | Status |
|---|---|
| Paired win difference with interval; wins gained and lost per copy | present (`measures.wins`) |
| Δ1; F loss share by ante and boss | present (`measures.delta1`, `measures.loss_share`) |
| First-F-fight outcome by boss | present (`measures.first_f_by_boss`) |
| LHF step-asides by reason; guard drops | present. `measures.lhf.asides` is `{}`; I confirmed 0 aside rows and 0 `lhf_asides` in all treatment games. `guard_drops` present. |
| **Seconds per game** | **absent.** `measures.lhf.seconds_per_decision` only. The smoke readout has `seconds_per_game` (`round29_check.py:1417`); stage-b does not. |
| **Boss-list agreement count** (section 6) | **absent.** `cmd_boss_list` (`round29_check.py:1765`) reads `*/blinds.csv*` through `boss_list.recorded_bosses` (`boss_list.py:135`). The Stage B outs hold only `ckpt/*.jsonl.gz` and `results.json.gz`, so the tool cannot run on them as is. |
| **Obelisk line** (standing rule, `notes/design_ideas.md:148`) | **absent.** Defined in `scripts/shop16_check.py` (`obelisk_lines`). |

`build_report.md` lines 96 and 339 record all three as deferred should-fix items, so their absence was known. None
of them can change the verdict (plan line 415: descriptive). They must be computed **before close-out**, into a
separate supplement file (for example `round29/stageB/secondaries.json` with its own sha256 in a log row). Do not
regenerate `readoutB.json`.

For scale only (my numbers, not the record): the mean checkpoint `seconds` per game is 97.0 for control (3,000 games)
and 118.6 for treatment (1,282 games). The treatment plays only eligible pairs and skip checks, which are long games,
so the difference is not LHF's cost per game. The supplement should give the paired difference on the treatment's
games. The boss-list count needs either a small adapter from the blind rows in `results.json.gz` to the
`recorded_bosses` input, or a blinds.csv export, run by the Round 29 thread. The Obelisk line should reuse
`obelisk_lines` on both arms over the same deals. Do not count Obelisk purchases across 3,000 control games against
1,282 treatment games.

## Blocking items

None.

## Should-fix items

1. **The three missing secondaries** (Q4), in a supplement file before close-out.
2. **The win write-up** (Q3): put the win interval and the "Ante 4-7 deaths become Ante 6-8 deaths" decomposition in
   the notebook entry, the results page and the handoff, next to P. Do not report the blinds gain without them.
3. **The panel's reorder check** (Q2, item 3): run `ao_check.py` from a current checkout, because the run head's
   finalizer predates the never-drop refusal.
4. **A naming nit:** `readoutB.json` `inputs.chunks_tsv_sha256` (a8f804d3) is the hash of `progress.tsv`, the checker's
   `--chunks` input. The schedule `chunks.tsv` is `schedule_sha256` (41a14432). Both are correct, but say so in the
   write-up so a reader does not look for a mismatch.
5. **The House** as a named descriptive finding: 23 saves against 13 same-state losses at the first F fight, and 3 of
   the 7 lost wins ended at The House (one, 980617, from an identical state). Carry it to the next choice-of-lever council as a candidate refinement, not as a change to this verdict.

VERDICT: AGREE. No open blocking objections; should-fix items 1-3 are conditions on close-out and the panel export, not on the promotion decision.
