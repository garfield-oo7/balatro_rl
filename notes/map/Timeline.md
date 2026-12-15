---
tags: [hub, timeline]
---
# Timeline (Oct 2026 - Jan 2027)

Back to [[notes/map/Home|Home]] · See [[notes/map/Why chain|Why Chain]] and [[notes/map/Owner decisions|Owner Decisions]].

*Note on calendar drift:* [[notes/decisions/v3/ADVICE|ADVICE.md]] was written on 6 Dec 2026 assuming a v3.0 code freeze on 12 Dec and v3.1 training in Week 3 (23-26 Dec). Although [[notes/decisions/v3/decisions|decisions.md]] noted no v3 code existed on 12 Dec, parallel building finished v3.0, A, and A2 in three days, launching `v3.1` on 15 Dec, roughly a week ahead of `ADVICE.md`'s Week 3 schedule.

## Pre-v3 Era (Oct - Nov 2026)
- **15-20 Oct 2026:** Research pack (`01_rl_primer`-`05_recommended_roadmap`) and early runs `run01` (stalling) through `run06` ([[notes/map/Scored menu|Menu Scores]] jump to 7.84 blinds) and `run07` (honest view; scripted shop C proves the shop is the bottleneck, first real-game wins) ([[README|README.md]]).
- **Late Oct - 11 Nov 2026:** Hand-play cloning (`teacher01`, `slot01`, `gapw01`, `ft01`), own-shop learning (`shop01`-`shop04c`), Rust engine port (`jackdaw 0.2.3`), and [[notes/map/Joker reorder AO1|AO]] (+0.31 blinds in `shop07`). Blue Deck 50% bar set 31 Oct ([[AGENTS|AGENTS.md]], [[README|README.md]]).
- **13-14 Nov 2026:** `shop09` audits obs v1 leaks (L1-L7) and introduces honest obs v2; `shop13c` trained to 6M steps and frozen as the pre-v3 backbone; "minimum tests, then run" rule adopted ([[README|README.md]], [[AGENTS|AGENTS.md]]).
- **17-27 Nov 2026:** Disk-space cleanup (`~/personal_projects/balatro_rl`, gzipped CSVs), AO standing rule (22 Nov), and test-time script stacking (`LH2` → `R` → `RR` → `RR78` → `LHF` = `LHF2RR78AOa4` at 3.50% fresh wins). `shop26c` Stage C (30 copies) and Round 33 show the old MLP has plateaued ([[notes/decisions/v3/system_audit|system_audit.md]], [[notes/decisions/handoff|handoff.md]]).

## v3 Reset (Dec 2026)
- **6 Dec 2026:** Gemini Neon writes [[notes/decisions/v3/ADVICE|ADVICE.md]], [[notes/decisions/v3/REPORT|REPORT.md]] (468 Balatro University videos), and [[notes/decisions/v3/system_audit|system_audit.md]].
- **12 Dec 2026:** Owner accepts `ADVICE.md` as written, retires GPT-6.2-Sol reviews, restricts compute to MacBook nights, and closes Round 34. [[notes/decisions/v3/p0/report|P0 probe]] shows 192/640 overflow. v3.0 built in parallel ([[notes/decisions/v3/decisions|decisions.md]], [[notes/decisions/v3/build_plan|v3.0 build plan]]).
- **13 Dec 2026:**
  - Owner approves `D-caps` (Astra's [[notes/map/Reference shop rows|Reference Shop Rows]], 2,304 actions).
  - **01:02 SGT:** [[notes/map/v3-0|v3.0]] Night 1 launches on MacBook; hits 25.2M by 10:40 SGT (one 5 GB RSS pause/resume at 06:12; one `s3` dead end at 25.0M). Daytime resume finishes 30M; **V3_DEV = 8.3%** (249/3,000) ([[notes/decisions/v3/night1_report|night1_report.md]], v3.0 launch log (`notes/decisions/v3/launch_log.tsv`)).
  - Linux dev box retired (final); [[notes/map/Dead ends and softlock-as-loss|Immolate Softlock (Dead End)]] diagnosed and softlock-as-loss rule adopted; skip-tag logging requested.
  - **15:10 SGT:** [[notes/map/Ablation A|Ablation A]] (`v3.0-myopic`) launches; after three unexplained kills in agent shells, moves under [[notes/map/Guard and supervisor|launchd]] (`ProcessType Interactive`) (night2 launch log (`notes/decisions/v3/night2_launch_log.tsv`)).
- **14 Dec 2026:**
  - **~03:56 SGT:** [[notes/map/Ablation A|Ablation A]] finishes 30M + V3_DEV = **11.6%** (347/3,000), exposing [[notes/map/Replay loophole|Hieroglyph Replay Loophole]]; council (Astra/Neon/Opus) recommends [[notes/map/Ablation A2|Ablation A2]] ([[notes/decisions/v3/ablation_a/readout_draft|Ablation A readout]]).
  - **17:27 SGT:** [[notes/map/Ablation A2|Ablation A2]] (`v3.0-short`) launches early on owner's go; owner sets "no baked `--stop-at`" for future runs (A2 launch log (`notes/decisions/v3/ablation_a2/launch_log.tsv`)).
- **15 Dec 2026:**
  - **01:36-03:00 SGT:** Guard stops A2 on swap growth caused by another project's Whisper job (~17 GB); resumed at 03:00 SGT from verified 19M checkpoints; DisplayLink uninstalled.
  - **07:10-08:20 SGT:** [[notes/map/Ablation A2|Ablation A2]] finishes V3_DEV = **13.6%** (408/3,000); council clears readout (Astra 8, Opus 9, Neon 9). Owner adopts `gamma=0.99 / lambda=0.95` for `v3.1`, launches skip-watch thread, and approves immediate `v3.1` launch ([[notes/decisions/v3/ablation_a2/readout|A2 readout]], [[notes/decisions/v3/decisions|decisions.md]]).
  - **13:50 SGT:** Owner sets `v3.1` scope: `hand_cap=32` inside `v3.1`; [[notes/map/Two-step Tarot targeting|Two-Step Tarot Targeting]] built next alongside `v3.1`.
  - **14:21 SGT:** **[[notes/map/v3-1|v3.1]] launches** (3 copies, continuous run under launchd); gate S1 PASS at 401-443 steps/s/copy (ETA ~11:15 SGT 16 Dec). Early KL dip investigated and resolved (v3.1 launch log (`notes/decisions/v3/v31/launch_log.tsv`), [[notes/decisions/v3/v31/kl_analysis/README|KL analysis]]).

## Planned Milestones (Late Dec 2026 - Jan 2027)
- **Mid-to-late Dec 2026:** [[notes/map/v3-1|v3.1]] V3_DEV readout + skip watch (`after_eval.md`); build & test [[notes/map/Two-step Tarot targeting|Two-Step Tarot Targeting]] against `v3.1`.
- **3 Jan 2027 (Halfway Gate in `ADVICE.md`):** Interim notebook/dashboard checkpoint (original target 5-10% wins already surpassed by v3.0/A/A2).
- **Week 5-6 (Early-Mid Jan 2027):** [[notes/map/v3-2 late-ante curriculum|v3.2 Late-Ante Curriculum]] (Ablation C: 40% mixed Ante 4-7 starts) + failure-audit polish → freeze January Champion Recipe.
- **Weeks 7-8 (Target 31 Jan 2027):** [[notes/map/January confirmatory run|January Confirmatory Run]], 6 fresh copies on untouched `V3_CONF_2` + 300-seed panel (target 15-30% wins, bar > 3.50%).
