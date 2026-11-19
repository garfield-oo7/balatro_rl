# shop25 Stage B readout notes (disclosures required by A2 and A4)

- **Readout:** `readoutB.txt` / `readoutB.json`, produced by `final_stageB.sh` at 06:20 SGT 20 Nov (22:20Z 19 Nov) on the
  26 `done` rows of `../chunks.tsv` (B25's first Linux attempt `out/B25_linux_965150` is `excluded`: no game played,
  wrong Python path). Validity `VB.json` / `validityB.txt`: PASS, all six gates.
- **Interim looks (A4, owner-directed, non-binding).** The owner saw every one; none was acted on (no stop, no change
  to N, block, arms, dispatch or gate). Naive intervals, not corrected for repeated looks; never quoted as the result.

  | Look | Time (SGT, 20 Nov) | Deals | P | File |
  |---|---|---|---|---|
  | 1 | 01:50 | 950 | +0.358 | `../interim/interim_20261119T1750Z.txt` |
  | 2 | 02:42 | 1,000 | +0.345 | `../interim/interim_20261119T1842Z.txt` |
  | 3 | 04:42 | 1,150 | +0.364 | `../interim/interim_20261119T2042Z.txt` |

  Reviews of the looks: `advisor/shop25_A4_sol_r1.md` (AGREE), `advisor/shop25_A4_interim1_fable.md`.
- **Paused chunks' recorded seconds include their pause** (worker s/game is not a speed measure for them): B11
  (paused 14:46-18:47 SGT 19 Nov, then the owner's freeze) and B12 (paused 20:05-21:43 SGT); both also ran partly on
  battery with the owner's permission. The pause changes no game (A2 review: no timing steers a choice).
- **Machines:** Mac B01-B22 (B22 was Linux's reserve, returned under A3 item 3), Linux B23-B26; the cross-machine
  identity check (`../stageA/ID.json`) covers the split.
- **Where the gain sits (descriptive only; groups chosen by what happened after the rule acted, so not a causal split;
  Opus result review):** RR games with no reroll equal their control exactly (972 games, difference 0); rerolled games
  without an RR-only swap +0.02; games with at least one RR-only swap +0.92. All 26,733 RR rerolls charged their price,
  none left the agent below the interest floor, all in Antes 4-6; the money gap at shop entry (about $43 vs $68 at Ante 5, all
  visits, three copies) is about the size of the reroll spending (about $41 per game), and also reflects which games
  reach each shop. The split shows where the gain was observed, not what caused it (trail review). Agents keep RR-bought jokers more often than R's (6% sold within one
  blind vs 12%).
- **Spot checks of B04-B06** were logged at the time: campaign rows 2026-11-19T02:35Z-03:07Z (B04, B05, the handover row)
  and the A3 r1 decision row (B06); a recheck on 20 Nov about 02:50 SGT (sha256 OK, clean) is logged too. (Corrected
  after the trail review: an earlier version said they were first logged on 20 Nov.)
- **Council:** result council PASS, Sol r1 AGREE + Opus r1 AGREE (`advisor/shop25_result_{sol,opus}_r1.md`). A2 was
  adopted as the conservative option, not a council pass; A4 was reviewed by Sol (AGREE) and analysed by Fable 5.2 (the
  owner's council for that window), not by Opus.
- **Interim files' label:** the three saved looks print "P = RRAO - RAO", the Stage A arm names; the values are the
  Stage B contrast LH2RRAOa4 - LH2RAOa4 (Sol's replay and the arm means confirm it). The script label is fixed for any
  later use. The 20 Nov log row's "every chunk positive" summarised Fable's "every 50-deal chunk"; the 10-deal chunk B09
  was negative (-0.800). Fable's interim analysis went beyond A4 item 1's list (copy comparisons, subgroups, trimmed
  mean, wins) at the owner's broad request; none of it was acted on.
- **Launch-record gaps (trail review):** the smoke launched while the minimum tests were still running (their results
  are in the smoke pass row); no separate minimum-test row at the A1 launch head; the original Mac runner (B01-B05) had
  no fresh pmset check between chunks (the launch row records AC; the A2 dispatcher checked every chunk from B06 on);
  Linux B26 ran with W=8 while machine.py suggested 7, with no reason logged. None changes which games were played.
