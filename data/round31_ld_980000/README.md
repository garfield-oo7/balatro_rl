# data/round31_ld_980000

Round 31 (LD, the last-hand dig) Stage P, the pilot on spent deals 980000-980999, recorded by
`scripts/round31_closeout.py` from the raw Mac pilot out (`jobs/round31/out/pilot`, read through its accepted ledger with
every record's sha256 checked). The control side of each pair is the archived Round 29 LHF world
(LHF2RR78AOa4, `data/round29_lhf_980000/pairs.csv`). Lab-notebook entry 71 (`round31-ld-pilot`). The raw out is archived
in Mac `archive/round31/out/` with a second copy in Linux `~/balatro_backup/from_mac/round31/` (see
`notes/decisions/rust_port/round31/retention.md`).

**One row per played (copy, deal) pair, 1,305 rows.** These are the pairs of the pinned pilot lists
`notes/decisions/rust_port/round31/lists/screen.txt` and `pilot_01..14*.txt`: the three shop13c finals (`copy` 1-3),
greedy, obs v2, jackdaw 0.2.3 Rust (Mac wheel), run head c236e8c12, arm LHF2RR78LDAOa4. The deals were played before
by Round 29 and Round 30, so every number here is descriptive.

| Column | Meaning |
|---|---|
| `kind` | `trigger` (1,245): the archived game ended on a last hand where every searched play had a value of zero with a discard left, outside the LHF hidden path. `none` (40) and `hidden_only` (20): screen checks that LD should leave alone |
| `cell`, `trigger_blind_key` | the trigger blind (for example `a8_boss`) and its key; empty for screen checks |
| `world_blinds`, `world_won`, `ld_blinds`, `ld_won` | blinds beaten and win (1 at 24 blinds) in the archived control and in the LD replay |
| `blinds_diff`, `win_diff` | LD minus control |
| `ld_actions`, `ld_discards` | LD's executed actions in the game (every one a discard) |
| `saved` | 1 when the replay cleared the trigger blind |
| `first_u`, `first_need`, `first_u_route`, `first_u_over_need` | at the first executed LD discard, the bound on the control's chosen play, the chips still needed, the route used to compute U (`preview` = that play's static preview, `high` = that play scored with favorable rolls), and their ratio. These fields are empty if LD never discarded |
| `a8_boss_ld_actions` | LD actions at the Ante 8 Boss (a game saved earlier can reach it too) |
| `world_end_*`, `ld_end_*` | the ante, slot and key of the blind each game ended in |

**Zero fill.** Each of the 1,695 pairs (of the 3,000) not listed here is a difference of 0 by design (plan section 4, pairing).
The deal-level blinds difference is the mean over the 1,000 deals of the per-deal mean of the three copies.

**Check.** Before it writes the CSV, `round31_closeout.py` recomputes from these rows each copy's games, saves, blinds
and wins gained, LD actions and discards, games with LD and paired losses, and the deal-level mean and sd. Each must
equal the committed checker readout `round31/facts/pilot_check.json` (to 1e-12), or the script refuses. At commit: PASS.
Saves 9 (5 / 1 / 3), blinds gained 26 (10 / 3 / 13), wins gained 0, paired losses 0; deal-level mean +0.008667, sd
0.117117. The script also writes the close-out facts (`round31/closeout/closeout_facts.json`).
