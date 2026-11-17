# shop22 plan: a boss-aware replacement scorer (fixed shop13c finals, obs v2, no training) — DRAFT, not frozen

Round 23 (`notes/decisions/owner_questions.md`, Round 23). Source: Sol's next-pass view after shop21
(`rust_port/advisor/shop21_eval_sol_r1.md:118-120`). Facts: `rust_port/shop22/facts/facts.md` (F1-F5). Baseline:
shop21's frozen rule R and arm LH2RAOa4 (`rust_port/shop21_plan.md`, sha256 da8d17bd, frozen at 992cc428).
Everything this plan does not change is as frozen in shop21 sections 3-7 and is cited, not repeated. Draft by the
owning Linux thread, 18 Nov 2026. Never a reward term: nothing is trained.

## 1. Question and why it matters for the win rate
**Question.** When R scores each board against the boss the player will actually meet in this ante (that boss's
one-hand rules), instead of a neutral Small Blind, do the fixed shop13c finals under LH2RAOa4 beat more blinds?

**Why.** R helps (+0.340 +/- 0.086, shop21), but its score ignores the encounter. In R-arm games, 505 of the 689
Ante 5-6 losses happen at the Boss Blind (F1). A board that looks strong against a neutral blind can be weak against
the coming boss: hearts jokers before The Head, spade-heavy scoring before The Goad, a five-card plan before The
Psychic, base chips halved by The Flint.

**What it can and cannot reach (F1, F3).** A one-hand score sees eight bosses: Flint, Psychic, Head, Goad, Club,
Window, Plant (through card debuffs and the blind record) and Manacle (hand size). They are about a third of Ante 5-6
boss encounters and a quarter of the boss losses (123 of 505). The deadliest bosses per encounter, Water, Needle and
Wall (65% lost), and the face-down bosses are invisible to a one-hand score: for them the new scorer gives exactly R's
numbers. So the change acts only where the upcoming boss is one of the eight, and only when that boss changes which
pair passes. Stage A measures how often that is; a low count stops the experiment before the long stage (section 4).

**No forecast.** Nothing here predicts an effect size. Stage B is sized for a minimum effect of interest of +0.15
blinds, as in shop21.

Alternative not chosen by this draft (Round 23 Q1): a clear-the-target objective (score each board by whether its
best hands, with the boss's hands, discards and target, reach the target). It would also see Water, Needle and Wall,
but it is a new estimator with its own design measurement and runtime, not a one-line change to R.

## 2. Design
- **Agents:** shop13c_s1-s3 finals (+ov2), sha256 164f0d2c / e0a25f7e / 68de30e4 (full pins in
  `shop20/results/out/pins.txt`), copied into each job and re-pinned at launch.
- **One change:** rule **RB** = R with one difference, the blind each board is scored against (section 3). Margin,
  samples, seeds, classes, reserve, pre-flight, executor, logs: all as R.
- **Stage A arms (AO hand player, cheap):** `RAO` (frozen, shop21) and `RBAO` (RB then AO).
- **Stage B arms:** `LH2RAOa4` (frozen, shop21) and `LH2RBAOa4` (identical plus the change).
- **Order:** this draft -> Sol plan review (council, at most 3 rounds) -> owner approval -> freeze -> build and minimum
  tests -> smoke -> cross-machine identity check -> Stage A -> stop rules -> Stage B sized from Stage A -> verdict.

## 3. Rule RB: R scored against the upcoming boss (to FREEZE)
**Which blind (Round 23 Q3).** At every R firing (same scope, Antes 4-6 exits), both the current board and every
replacement board are scored against **B = `round_resets.blind_choices.Boss` at the exit** (F2: the current ante's
boss; after a Boss exit, the new ante's boss, rolled at cash-out). A later Director's Cut reroll is not foreseen;
`rb_log` records B and the boss actually met.

**How the board changes (and nothing else).** `ShopBoard.board_dict` today sets `blind = small_blind_dict(...)` with
debuffs cleared. RB's board instead:
1. **Blind record:** the engine's own blind record for B at this ante (key, chips at the ante's scaling, `boss: True`,
   all flags as at the start of the boss round). Built once per firing from the engine, never typed by hand: on a
   throwaway `Game` from the snapshot, with the blind states set so B is on deck, step SelectBlind and read
   `to_dict()["blind"]` (the probe's route, `facts/boss_probe.py`). The throwaway's cards, RNG and draws are never
   used. This carries The Flint and The Psychic (F3).
2. **Card debuffs:** each sampled hand card gets the debuff flag B's public rule gives it: Head hearts, Goad spades,
   Club clubs, Window diamonds, Plant face cards; suit tests use the card's public suit with Wild cards and Smeared
   Joker as the engine's `is_suit` treats them, face tests include Pareidolia; Stone cards have no suit or rank.
   For every other boss, no flag is set. Test 2 pins this table to the engine's `debuff_card` on real boss rounds
   (F3: `from_dict` does not re-apply cleared debuffs, so the scorer must set them).
3. **Hand size:** The Manacle's -1 reaches the board through the round-start hand size taken from the same
   throwaway (`game.hand_size` after SelectBlind); for every other boss the snapshot's hand size, as R.
4. Everything else as R: the neutral round counters (full hands and discards), pool, samples, board RNG, AO order,
   pre-flight, post-trade states, cash term.

**Consequence used as a check.** For a boss outside the eight, RB's board equals R's board except the blind record
(chips and key), which the probe shows does not change any preview total (F3). The build test asserts it: on those
bosses RB's per-pair scores equal R's exactly, so RB's decision equals R's.

**Decision, execution, accounting:** as R (shop21 section 3): r >= 0.15, paired lower bound > 0, a >= 25; highest
mean(new) executed; atomic sell-then-buy; R steps = 2 x swaps.

**Log (`rb_log`, one row per firing, as `rao_log` plus):** B, B's group (one-hand / none), whether B changed any
score, and **R's shadow decision** at the same state (R's best passing pair or `no_pass`), scored in the same firing
with the same samples. A firing is **divergent** when RB's executed outcome (swap pair, or none) differs from R's
shadow outcome. The first divergent firing of a game is where the two arms can first part.

**Retention (`rb_track`):** as `rao_track`.

## 4. Stage A: AO diagnostic (no verdict)
- **Block:** fresh deals **961100-961249** (150 deals) x 3 copies x {RAO, RBAO} = **900 games**, greedy, Linux, W=8.
- **Measures:** firings by B group; firings where B changed a score; divergent firings; **games with at least one
  divergent firing** (per copy and pooled); swaps per arm; RB-only swaps and R-only (blocked) swaps, with keys; R/RB
  failures; runtime of RB per game; blinds per arm and RBAO - RAO deal-paired with a 95% interval, descriptive only.
- **Evidence gates first:** as shop21 section 4 (completeness, pins, validity, step accounting), plus **prefix identity
  at the first divergence**: an RBAO game with no divergent firing must equal its RAO game end to end (runs row
  without rule fields, every blind row, step count); a game with one must equal it up to the blind after the first
  divergent firing. A failure: INVALID EVIDENCE, no Stage B, diagnosis to the owner.
- **Stop rules (on valid evidence; any one stops shop22 before Stage B and goes to the owner):**
  1. *Negligible exposure:* fewer than **45 of 450** RBAO games pooled (10%) with a divergent firing, or any copy
     under **8 of 150** (5%). Equality passes. Why: if only a tenth of games can change, +0.15 on average already needs
     +1.5 blinds in each changed game.
  2. *Scorer failure:* RB's failure share above 1% of attempts, as shop21 rule 2, counting the boss-record build as an
     attempt.
  3. *Upgrades undone:* as shop21 rule 3, on RB-only swaps (at least 30 with a completed blind after; else
     descriptive).
- **Cost:** AO games about 5.5-6 worker-s (shop21 Stage A: 900 games in 413 s at W=11); RB scores the same pairs
  with one extra throwaway per firing and the shadow R. Estimate under 15 minutes on Linux W=8; the smoke re-measures.

## 5. Stage B: confirmation under the reference hand player
- **Block:** fresh deals **962000-962999** reserved; the first N are played (N from below).
- **Arms:** LH2RAOa4 vs LH2RBAOa4, all three copies, greedy.
- **Primary P = LH2RBAOa4 - LH2RAOa4**, mean blinds beaten, deal-paired: per deal, the mean over the three copies of
  the arm difference; P is the mean over N deals; 95% half-width 1.96 x sd / sqrt(N).
- **Verdict, in this order:** (1) evidence gates (as Stage A, prefix at the first divergence, loophole review): a
  failure is INVALID EVIDENCE; (2) exposure gate: in every copy at least ceil(0.10 x N) games with a divergent
  firing, else INSUFFICIENT EXPOSURE; (3) HELPS = lower end above 0, HURTS = upper end below 0, else NO MEASURED
  READING; strict. Per-copy differences beside. Scope: test-time change on three fixed copies; deal is the unit; mean
  blinds beaten; wins descriptive.
- **Sizing (fixed before Stage A data):** s_A = sd over the 150 Stage A deals of the deal-mean RBAO - RAO difference;
  s_plan = max(s_A x 1.0533, 0.933) (0.933 = shop21 Stage B's per-deal sd of P, the same kind of contrast under LH);
  N = ceil(7.85 x s_plan^2 / 0.15^2), rounded up to a multiple of 50, minimum 400. At the floor: 304 -> **N = 400**.
  Above s_plan 1.693 (N > 1,000) the owner decides first. N and the range are written to a logged sizing record
  before any Stage B game; no extension.
- **Cost:** LH arms about 100 worker-s per game on the Mac (shop20/21); Linux per-game time is measured in the smoke.
  N = 400: 2,400 games. With the split below, about 3.7 h on the Mac (1,600 games, W=12) and, if Linux runs at
  130 s per game, about 3.6 h on Linux (800 games, W=8).
- **Routes (fixed before data):** HELPS: RB replaces R in the reference shop rule (LH2RBAOa4). HURTS or NMR with the
  upper end below +0.15: boss-awareness of the one-hand scorer is bounded on these finals; board work moves on (for
  example the clear-the-target objective). NMR otherwise: recorded, not rerun without a new reason. INVALID EVIDENCE
  or INSUFFICIENT EXPOSURE: no route; diagnosis to the owner.

## 6. Two machines (owner, 18 Nov 2026)
Linux owns the experiment: plan, reviews, decisions, Stage A, recording, write-up. The Mac runs a share of Stage B.
- **Code:** only through GitHub, branch `jackdaw-rust-upgrade`; both job copies at the same committed, pushed head
  (sha in the launch row). No bundles.
- **Setups:** Linux `~/.cache/jdvenvs/py-rust023`; Mac `~/personal_projects/balatro_rl/.venvs/py-rust023`. Both are
  official jackdaw 0.2.3 wheels for their platform (F5). Never copied between machines.
- **Job copies:** Mac `jobs/shop22/run` by the APFS clone recipe (`notes/decisions/disk/move_home.md`). Linux has ext4,
  no clones: `git worktree add --detach jobs/shop22/run <sha>` from the home (shares .git; about 3.7 GB of files),
  Round 23 Q5. Models copied in from the pinned paths (Linux: `~/balatro_backup/from_mac/jru/shop19_work/aov/runs/
  jackdaw_0.2.3+scoreapi.597d581/shop13c_s{1,2,3}/final.zip`; Mac: `archive/jru/shop20_work/run/runs/
  jackdaw_0.2.3+scoreapi.597d581/shop13c_s{1,2,3}/final.zip`), sha256 checked against the pins, never linked.
- **Provenance:** `engine_provenance()` and `scripts/machine.py` printed on both machines into the launch row. The
  wheels differ by platform; the identity check below is what licenses combining their games.
- **Identity check (before Stage A and B):** deals **961010-961019**, all three copies, both Stage B arms (60 LH games)
  run on each machine with its own `--out`. Pass = every game row byte-identical after removing timing fields
  (`seconds` and any wall-clock column, listed in `shop22_check.py identity`), and every recorder stream
  (`blinds`, `hands`, `events`, `visits`, `rb_log`, `rb_track`, `lh_decisions`, AO streams) identical under the same
  rule. Also yields each machine's worker-seconds per game for the split. **Fail: stop, diagnose, owner**; no
  cross-machine panel. (Stage A runs on Linux only and needs no cross-machine identity.)
- **Split of Stage B, by agent copy (Round 23 Q6):** Mac s1 + s2 at W=12, Linux s3 at W=8, each a resumable job with
  its own `--out` (`jobs/shop22/out_B_mac_s12/`, `jobs/shop22/out_B_linux_s3/`) and `--shop22-production B`. If the
  identity check's timings put the two finishes more than 30% apart, the split is changed by a logged amendment before
  launch (for example s3's deals divided), never after.
- **Mac power rule (owner, 18 Nov 2026; AGENTS.md):** before each Mac launch (identity check, Stage B share),
  `ssh mac 'pmset -g batt'`. On AC power: launch. On battery: ask the owner and start a 5-minute wake timer; yes:
  launch on the Mac; no, or no answer when the timer fires: the Mac's share runs on Linux after the Linux share
  (copies s1-s3 all on Linux; the identity check is then not needed), logged as an amendment.
- **Launch:** Linux: systemd user unit (`systemd-run --user --unit=shop22-B-linux --same-dir ...`). Mac: `nohup perl -e
  'setpgrp(0,0); exec @ARGV' caffeinate -i bash <script> > <log> 2>&1 &` (shop20/21 pattern), started over `ssh mac`;
  the script writes `DONE` (or `FAILED` with the exit code) into its `--out`.
- **Wake signals:** a Monitor until-loop in this thread on the Mac's marker over ssh, and on the Linux unit's state;
  plus the protocol heartbeat (T3 `schedule_task`, about 2 h, bound to this thread) armed before the first long job.
- **Combine:** after the Mac share ends: `scripts/finalize_panel.py OUT` on the Mac, then `rsync` from an explicit file
  list (`results.json.gz`, `ckpt/*.jsonl.gz`, logs) into `jobs/shop22/from_mac/` on Linux, `sha256sum -c` on arrival
  against a list written on the Mac. `shop22_check.py` reads both `--out` folders, checks each (copy, deal, arm) once
  across them, then the verdict. Records written on Linux only.

## 7. Controls and validity
As shop21 section 6, with RB for R and the first divergent firing for the first swap. Pins add the RB config hash
(R's config + the boss-rule table digest). Obelisk tracking line in every readout (standing owner item). Wins
descriptive.

## 8. Build and tests (minimum list)
- **Code** (no `native/`, no observation change, so no clean-clone regression): RB in `scripts/replacement_rule.py`
  as a variant of R (one switch: the blind builder), the shadow-R decision and `rb_log` / `rb_track`; arms `RBAO`,
  `LH2RBAOa4`; a `--shop22-production A|B` guard for 961100-961249 and 962000-962999; `scripts/shop22_check.py`
  (identity, Stage A measures and stop rules, multi-`--out` combine, Stage B verdict).
- **Tests** (once, at the final code, on Linux):
  1. RB with its blind builder switched off gives games identical to RAO on 3 deals (null control).
  2. Boss rule table vs the engine: for each of the eight bosses, on real boss rounds built through SelectBlind
     (several deals, plus fixtures with Wild, Stone, Smeared Joker, Pareidolia), RB's debuff flags equal the engine's.
  3. For each boss outside the eight, RB's per-pair scores equal R's at the same state.
  4. Flint and Psychic: RB's board scores equal the engine's `preview_play` on the real boss round for the same
     cards and jokers.
  5. Shadow R in RB's log equals what RAO did at the same state on games without divergence.
  6. Checker fixture: identity pass and fail (a timing field differs only: pass; a blind row differs: fail);
     multi-`--out` duplicates and gaps refused; the shop21 fixture cases with divergence in place of swaps.
- **Smoke:** RBAO and LH2RBAOa4 on deals **961000-961009**, copy s1, Linux, through the production script, with
  timing.

## 9. Deals
Smoke 961000-961009; identity check 961010-961019; reviewers may use 961020-961029 (games only if needed); Stage A
961100-961249; Stage B 962000-962999 (first N). All from the unseen 961000-969999 range; none in 976000-976099 (the
disk thread's test panel deals are unrecorded).

## 10. Disk (expected)
Linux: the job worktree about 3.7 GB (removed at close-out); models 3 x 7 MB; Stage A output under 10 MB; identity and
smoke under 10 MB; Stage B Linux share about 10 MB compressed, Mac share about 20 MB (shop21 Stage B: 27 MB for 2,700
games). Mac: the clone shares blocks; outputs about 25 MB. Close-out per protocol step 7.

## 11. Risks
- Low exposure is the main risk (F1, F3): the change acts only before eight bosses. Stage A's stop rule 1 is the gate.
- The boss's debuffs move during a round (Plant on newly drawn face cards is static; Pillar is not in the eight).
  RB scores round-start hands only, as R.
- RB scores against the boss even at exits where the next blind is Small or Big (Q3). This can buy for the boss at a
  cost in Small or Big; Stage A prints RB-only swaps by exit position.
- Cross-platform wheels could differ in floating point; the identity check is the gate.
