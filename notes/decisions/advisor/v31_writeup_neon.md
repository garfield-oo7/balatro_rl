# v3.1 write-up review (Gemini 4 Neon, 16 Dec 2026)

Read-only review of the v3.1 write-up on branch `v3.1-build` (HEAD `f064ea7d`, diff since `a5e89a44`) and `/Users/garfield007/scratch/visuals/balatro_rl/v31-network-explained.html`, checked against the raw evaluation summaries, curves, `results.json`, `heartbeats.tsv`, `rss_samples.tsv`, `supervisor.log`, launch logs, deep-dive data files, and both council reviews.

## Verdict: FIX FIRST

The earlier 33 fact-check corrections made the core numbers solid: `data/v3/v3_dev_eval.csv` (rows 14–17) is byte-identical to `export_rows.py`, `v3_1_30M_V3_DEV_summary.json` is byte-identical to `jobs/v31`, all three `final.zip` sha256 hashes match disk, and the headline win rates, Wilson CIs, Boss-clear shares, speed medians, and RSS ranges all check out.

Fix these items before publishing:

1. **`notes/map/v3-1 deep dive.md:21`** — Misattributes Opus council's `"restatement of the update-size ratio"` remark to Opus T's `"6 to 19 times"` sensitivity figure (Opus said that about `"effective step 3x"`, not 6–19×).
2. **`notes/decisions/v3/v31/readout.md:188, 210–227` and `site/lab_notebook.html:3791–3798`** — Flatten or omit key council disagreements: hand play is placed under `"What they agree on"` in the readout (hiding Neon's track report ruling it out); the saturation cause-vs-symptom split is omitted from both; and Neon's `"one coupled suspect"` framing is presented as both reviewers' view.
3. **`/Users/garfield007/scratch/visuals/balatro_rl/v31-network-explained.html:66, 77, 84–98, 176, 211`** — Calls 436 play+discard slots `"436 plays"`; dates both agents' headline evals to `"16 Dec 12:16 SGT"` (curve end, not v3.1 eval 12:00 SGT or A2 15 Dec 07:10 SGT); omits the Boss hand-play deficit completely; and places `"first clear warning sign sat unread ... for a day"` above the noisy 5M win counts (1 vs 2 of 600, ~18h gap).
4. **Cross-file status contradictions on this branch:**
   - `notes/map/Owner decisions.md:6` still claims the 16 Dec decisions are `"not in decisions.md yet"` (`decisions.md:38` has them).
   - `notes/decisions/v3/v31/kl_analysis/README.md:99` says arm L launched at 17:14 SGT without noting the owner paused it at 17:57 SGT.
   - `readout.md:305`, `site/lab_notebook.html:3821`, and `decisions.md:38` say `--resume-new-schedule` `"is being built"`, while `notes/map/Owner decisions.md:46–48` and this branch already landed and tested it.
   - `notes/map/Timeline.md:46` still says Tarot targeting starts `"with a count of the targeting chances"`, contradicting `Two-step Tarot targeting.md:9` and `Why chain.md:60` (the Neon reviewer already ran that count).
5. **Specific factual / wording slips:**
   - `site/lab_notebook.html:3782`: `"At Ante 5"` should be **Ante 5–6 Bosses** entered with 5+ jokers (and note strata omit `xMult`).
   - `site/lab_notebook.html:3794`: punctuation typo (`at 10M, The clip fraction`).
   - `notes/map/Shop context.md:12`: `"reached Ante 5 with ... multiplier and Polychrome jokers, 0.74 against 1.50"` is actually **`xMult` + Polychrome on Ante 5+ final boards**.
   - `notes/map/Entity network.md:12` and `notes/map/v3-1.md:32`: `"389 to 391 steps per second over process time"` is **wall-clock time including ~63 min of `SIGSTOP` pauses**, not process/CPU time.
   - `notes/map/Timeline.md:35`: puts the `220–310 steps/s` Low Power Mode battery stretch in `"part of the night"`; `launch_log.tsv` row B12 puts that stretch at **18:58–20:43 SGT (evening)** (a separate ~50-min battery stretch occurred 04:36–05:27 SGT).

---

## Must-fix findings

### 1. Misattributed council quote on "6 to 19 times" sensitivity
- **File & line:** `notes/map/v3-1 deep dive.md:21`
- **Claim:** Under `"How sensitive are the heads?"` (Opus T's 6 to 19 times figure): `"The Opus reviewer called the figure a restatement of the update-size ratio."`
- **Problem:** The Opus reviewer never said that about the 6–19× sensitivity figure, and did not catch the relative-noise scaling artifact (only the Neon reviewer did). Opus made that remark about Opus T's **`"effective step 3x"` (`KL per squared parameter step`)**.
- **Correct value & source:** Opus council (`notes/decisions/advisor/v3_31_deepdive_council_opus.md:52–53, 130`): `"Both runs' raw parameter steps are about equal (0.53 against 0.51 at 10M), so 'KL per squared parameter step' is close to the KL ratio itself, not an independent finding"` and `"'Effective step 3x' (Opus) reads like a second finding. It is close to the KL ratio restated."`

### 2. Council disagreements flattened or omitted in `readout.md` and Entry 78
- **File & line:** `notes/decisions/v3/v31/readout.md:188, 210–227`; `site/lab_notebook.html:3791–3798`
- **Claim:**
  - `readout.md:188, 210` places `"In play, v3.1 loses at the shared Bosses earlier, and fits its discards to the Boss rule worse... The Needle"` under `"What they agree on:"` (where `"they"` in lines 183–186 is the four tracks plus both reviewers).
  - Neither `readout.md` nor entry 78 mentions the **saturation cause-vs-symptom** disagreement (beyond listing gradient starvation as ruled out).
  - Both `readout.md:225` and `site/lab_notebook.html:3798` conclude `"The growing latent and the missing direct shop context remain/stand, as one coupled suspect."`
- **Problem:**
  1. **Hand play:** `notes/decisions/v3/v31/deep_dive/neon/REPORT.md:14, 231` explicitly disagreed (`"v3.1 did not fail at playing poker hands"`, hand play `"Ruled out"`). Both council reviewers backed Opus B/C over Neon's report (`v3_31_deepdive_council_opus.md:64–68`, `v3_31_deepdive_council_neon.md:31–34`). Presenting this under `"What they agree on"` in `readout.md` (and omitting the disagreement in entry 78) hides an important correction.
  2. **Saturation cause vs symptom:** Opus C (`code/README.md:41–47, 232–242`) called saturation a symptom with `"no consequence found"`; Neon's report (`neon/REPORT.md:16, 148`) called it the primary cause with gradient starvation. Both councils ruled out gradient starvation, then split: **Opus council** (`v3_31_deepdive_council_opus.md:55–62`) called saturation a side effect of latent growth (while noting `"no consequence"` is too strong because only 7–9 of 64 units carry the signal), whereas **Neon council** (`v3_31_deepdive_council_neon.md:28–29`) called it a real capacity collapse (`7–8/64` units) that halved strong-vs-weak joker-ranking contrast (`+4.9..+9.0` vs `+13.1..+16.8`, accuracy `72.9%` vs `85.9%`).
  3. **Coupled suspect & next-step split:** Calling the two suspects `"one coupled suspect"` states only **Neon council's** view (`v3_31_deepdive_council_neon.md:29, 61`, `85–90%`, proposing a trimmed 4-fix bundle behind a 15M gate). **Opus council** (`v3_31_deepdive_council_opus.md:19–33, 97–108`) kept them separate (shop context #1 ~45%, latent growth #2 ~35%) and proposed the two single-change 5M arms L and S that the owner chose.
- **Correct value & source:** `notes/decisions/advisor/v3_31_deepdive_council_opus.md:19–33, 49–68, 97–113` and `notes/decisions/advisor/v3_31_deepdive_council_neon.md:20–35, 61–63, 79–89`. (`notes/map/v3-1 deep dive.md:17–28` already gets most of this right; `readout.md` and entry 78 should match that honesty.)

### 3. Explainer page: "436 plays" error, imprecise eval timestamps, missing hand-play deficit, and noisy 5M warning claim
- **File & line:** `/Users/garfield007/scratch/visuals/balatro_rl/v31-network-explained.html:66, 77, 84–98, 176, 211`
- **Claims & problems:**
  - **Line 176:** `"scoring up to 436 plays card by card"` — **Wrong.** The 436 hand-action slots are **218 plays and 218 discards**, not 436 plays.
    - *Source:* `scripts/v31_policy.py:11` (`hand_refs (436, 6) row i describes action i: [kind (1 play, 2 discard, 0 other), c1..c5]`).
  - **Lines 66 & 211:** `"13.6% against 2.7%. Measured 16 Dec 2026, 12:16 SGT."` and `"Judged, 16 Dec 12:16 SGT"`.
    - *Problem:* v3.1's 3,000-game V3_DEV evaluation finished at **12:00 SGT** (`2026-12-16T04:00:55Z`, `evaluated_utc = 2026-12-16T04:00Z`); `12:16 SGT` (`04:16:11Z`) was when the six 200-deal curve points finished. A2's `13.6%` was measured on **15 Dec at 07:10 SGT** (`2026-12-14T23:10:33Z`).
    - *Source:* `jobs/v31/run/logs/supervisor.log`, `jobs/v3a2/run/logs/supervisor.log`, `data/v3/v3_dev_eval.csv:13, 17`.
  - **Lines 84–98:** Under `"What the deep dive found"` and `"What v3.1 did better"`, highlights clearing hands (`97–98%` vs `90–93%`) and never mentions the late-ante Boss hand-play deficit (The Needle `0.25` vs `1.34` discards at Antes 4–6, 99% of Needle deaths holding unused discards, The Serpent `45%` vs `17%` death rate). A newcomer reading this page is left thinking hand play was purely stronger in v3.1 — the exact mistake both councils overruled in Neon's report.
    - *Source:* `behaviour/tables/q4_boss_discards_A4_6.csv`, `q4_unused_discards_at_death.csv`, `q2_boss_death_rate.csv`, `v3_31_deepdive_council_{opus,neon}.md`.
  - **Line 77:** `"the first clear warning sign sat unread in the saved files for a day."` placed directly above the **wins** table (`5M: 1 vs 2` of 600, `10M: 2 vs 8`).
    - *Problem:* (a) All three copies crossed 5M steps around **18:05 SGT on 15 Dec** (`jobs/v31/run/logs/heartbeats.tsv`), which is **~18 hours** before the 5M curve finished at 12:03 SGT on 16 Dec, not a full day; (b) `1 vs 2` wins at 5M was noise (`kl_analysis/README.md:80–81`) — the clear 5M warning sign in the saved curve files was the **Ante 5 Boss clear share** (`24.3%` vs `35.3%`), alongside training KL (2M) and ante reached (4M).

### 4. Stale / contradictory status across files on this branch
- **`notes/map/Owner decisions.md:6`**
  - *Claim:* `"The 16 Dec decisions are not in decisions.md yet, so they are cited from the files that record them."`
  - *Problem:* False on this branch — `notes/decisions/v3/decisions.md:38` already contains the 16 Dec row (`v3.1 result, deep dive and what follows`).
- **`notes/decisions/v3/v31/kl_analysis/README.md:99`**
  - *Claim:* `"Arm L, launched at 17:14 SGT on 16 Dec, puts a LayerNorm on the trunk output and tests that rise directly."`
  - *Problem:* Omits that the owner paused arm L at **17:57 SGT** (`notes/decisions/v3/v31_tests/launch_log.tsv` row T8), contradicting `readout.md:302`, `site/lab_notebook.html:3822`, `decisions.md:38`, the map pages, and `v31-network-explained.html:213`.
- **`notes/decisions/v3/v31/readout.md:305`, `site/lab_notebook.html:3821`, `notes/decisions/v3/decisions.md:38`**
  - *Claim:* `"An opt-in resume with a new schedule is being built"` / `"is being built and was not used here"`.
  - *Problem:* Contradicts `notes/map/Owner decisions.md:46–48` (`"The trainer gained an opt-in flag, --resume-new-schedule ... The resume flag landed in scripts/train_ppo_baseline.py"`) and this branch itself (`scripts/train_ppo_baseline.py`, `tests/test_v3_trainer.py`, `notes/decisions/v3/resume_new_schedule.md`). Say `"was built on 16 Dec (opt-in --resume-new-schedule); v3.1 did not use it."`
- **`notes/map/Timeline.md:46`**
  - *Claim:* `"Two-step Tarot targeting is built against A2, starting with a count of the targeting chances in A2's games."`
  - *Problem:* Written as future work, contradicting `notes/map/Two-step Tarot targeting.md:9` and `notes/map/Why chain.md:60`, which report that the Neon reviewer already ran that count (`405` Arcana packs, `560` targeting Tarots in A2's 3,000 games; `v3_31_deepdive_council_neon.md:74`).

### 5. Scope, metric, and timing slips in Entry 78 and Map pages
- **`site/lab_notebook.html:3782`**
  - *Claim:* `"At Ante 5, on boards with equal joker, rarity and edition counts, v3.1’s hands of the same type score 8% to 14% less than A2’s."`
  - *Problem:* Scope narrowed from **Ante 5–6 Bosses** entered with 5+ jokers (`behaviour/README.md:26, 212`, `tables/q4_same_type_score_A5_6_boss.csv`) to `"At Ante 5"`, and omits the Opus council caveat (`v3_31_deepdive_council_opus.md:67–68`) that the strata omit `xMult` jokers (so the 8–14% gap may partly reflect board strength not captured by those counts).
- **`site/lab_notebook.html:3794`**
  - *Claim:* `"reads 0.034 against 0.012 at 10M, The clip fraction"`
  - *Problem:* Typo — comma followed by capital `The` instead of a period.
- **`notes/map/Shop context.md:12`**
  - *Claim:* `"It reached Ante 5 with half as many multiplier and Polychrome jokers, 0.74 against 1.50."`
  - *Problem:* Two slips against the source (`neon/REPORT.md:121`, `deep_dive/neon/analyze_logs_and_eval.py:368–380`): (1) `"multiplier"` in Balatro ambiguously includes `+Mult` jokers, whereas the script counts **`xMult` (multiplicative Mult) + Polychrome** jokers; (2) it measures the **final board of games that reached Ante 5+**, not the board upon entering Ante 5.
- **`notes/map/Entity network.md:12` and `notes/map/v3-1.md:32`**
  - *Claim:* `"389 to 391 steps per second over process time"`
  - *Problem:* `scripts/train_ppo_baseline.py:1292–1316` computes `dt = time.perf_counter() - t0` (`1285.6 / 1279.5 / 1279.1 min` = `21.43 h`), which is **wall-clock elapsed time including the ~63 minutes of `SIGSTOP` pauses**, not CPU/process time (`v31-network-explained.html:182` describes this accurately). (Inherited from `launch_log.tsv` row B14.)
- **`notes/map/Timeline.md:35`**
  - *Claim:* `"18:35 and 20:43: the owner pauses v3.1, and resumes at 18:58 and 21:24. The run spends part of the night on battery in Low Power Mode, at 220-310 steps per second."`
  - *Problem:* In `notes/decisions/v3/v31/launch_log.tsv` row B12 (`12:44:01Z` = `20:44 SGT`), the `220–310 steps/s` Low Power Mode battery stretch was **B11 to B12 (18:58–20:43 SGT, evening between the two pauses)**, not `"part of the night"`. (`jobs/v31/run/logs/heartbeats.tsv` also shows a separate ~50-min battery stretch in the early morning of 16 Dec, `04:36–05:27 SGT` / `20:36–21:27Z`, at 244–307 steps/s plus one 60–73 steps/s dip.)

---

## Secondary / polish findings (worth fixing in the same pass)

- **Mid-blind sells "138 vs 154" scope (`readout.md:206–208`, `skip_watch.md:48–49`):**
  - *Claim:* `"The Neon review counts 138 mid-blind sells for s1 in one place and 154 in another"` / `"(the Neon review counts 138 and 154 for s1 in two places)"`.
  - *Check against `jobs/v31/run/eval/v3_1_30M_dev/results.json` and `jobs/v3a2/run/eval/v3_0_short_30M_dev/results.json`:* There is no contradiction — **138** is s1's **Ante 4–6** mid-blind sells (`s1 138, s2 99, s3 121` vs A2 `10, 1, 16`), and **154** is s1's **all-antes** mid-blind sells (`s1 154, s2 182, s3 156` vs A2 `39, 10, 22`). State both scopes directly instead of implying an inconsistency in the Neon review.
- **A2 s2 skips/game rounding (`readout.md:43`, `site/lab_notebook.html:3766` vs `skip_watch.md:29`):**
  - Exact value in `jobs/v3a2/run/eval/v3_0_short_30M_dev/summary.json` is `5.015`. `readout.md:43` and entry 78 write `5.02`; `skip_watch.md:29` and `q5_skip_watch_row.csv` write `5.01` (IEEE-754 float `5.014999...`). Pick one across the write-up or note `5.015`.
- **Minor range & citation slips in `notes/decisions/v3/v31/kl_analysis/README.md:73, 78–80`:**
  - *Line 73:* `"The mean stayed between 8.0 and 8.4 from 4M to 11M"` — in `deep_dive/training/data/log_1m.csv`, 4M–11M is `7.98–8.29` (`8.40` is the **12M** bin, `8.3977`). Change `"4M to 11M"` to `"4M to 12M"` (or `"8.0 and 8.3"`).
  - *Lines 78–80:* `"more than 15 hours after the copies passed 5M steps on the evening of 15 Dec (launch log rows B12 and B15)"` — row `B12` (`20:43 SGT`) is at `7.4M` steps; row `B10` (`18:35 SGT`) was already at `5.7M`, and `jobs/v31/run/logs/heartbeats.tsv` shows all three copies crossed 5M around **`18:05 SGT`** (`10:05Z`), **~18 hours** before `12:03 SGT` on 16 Dec.
- **Mechanism wording in `notes/map/Latent growth.md:12`:**
  - *Claim:* `"The heads multiply the latent by their own weights. When the latent is large, a small change in the trunk's weights makes a large change in what every head scores."`
  - *Nuance:* Per `v3_31_deepdive_council_neon.md:24–27`, saturated `tanh` heads are actually *less* sensitive per unit `Δz` (`1.7×–6.6×` less). The large policy step happens because large hidden activations inside the trunk multiply Adam's fixed per-weight step into a ~3.8× larger `||Δz||` per update (and `shop_head` gets all its context from `z`).
- **Explainer minor omissions (`v31-network-explained.html:170, 230`):**
  - *Line 170:* `"Blanking A2's menus changes up to 37% of its hand choices"` — specify `"A2's trunk menus"` (`code/README.md:189–190`: blanking *all* menus changes 80–84% in A2 and 70–75% in v3.1; 29–37% is trunk menus only).
  - *Line 230:* `"v3.1 has a hand head and a shop head"` — omits `action_net` (blind select and other actions, 592k of v3.1's 1.64M weights, `code/data/config.json`).
- **Missing readout link in `notes/map/Home.md:15`:** Lists v3.1's `2.7%` win rate and cites `data/v3/v3_dev_eval.csv` and `the A2 readout`, omitting `[[notes/decisions/v3/v31/readout|the v3.1 readout]]`.
- **Plain language in `site/lab_notebook.html:3794, 3798`:** Clarify `"measures 30"` as vector length (norm) so the `1.4` width factor (`√2`) makes sense to a newcomer, and briefly define `tanh` on first use in entry 78.
- **Publish-time housekeeping:**
  - `README.md:13` already says `"Lab notebook (entries through 78)"` for the claude.ai artifact link while `site/lab_notebook.html:3757` says `"for the notebook's next republish"` — ensure the claude.ai page is actually republished with entry 78 before merging.
  - `readout.md:279` and `site/lab_notebook.html:3757` say `"No separate review round was run on this readout"` — update those lines once this review's fixes are incorporated.
