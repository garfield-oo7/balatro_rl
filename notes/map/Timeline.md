---
tags: [hub]
---
# Timeline (October 2026 to January 2027)

The project by date. Times are Singapore time (SGT). The launch logs record UTC, which is 8 hours behind. Hub: [[notes/map/Home|Home]]. See also [[notes/map/Why chain|Why chain]] and [[notes/map/Owner decisions|Owner decisions]].

Neon's plan, [[notes/decisions/v3/ADVICE|ADVICE.md]], was written on 6 Dec. It planned a v3.0 code freeze on 12 Dec and v3.1 training on the nights of 23-26 Dec. No v3 code existed when the owner accepted the plan on 12 Dec, but v3.0, Ablation A and Ablation A2 then ran in three days, and v3.1 launched on 15 Dec, about a week ahead of that plan ([[notes/map/Where sources disagree|Where sources disagree]], item 6).

## Before v3 (October and November 2026)

- 15-20 Oct: the research pack (primer, survey, roadmap) and the first runs, run01 to run07. run06 added the [[notes/map/Scored menu|Scored menu]] and averaged 7.84 blinds beaten. A scripted shop, shop C, followed on 17-18 Oct ([[README]], lab notebook).
- 28 Oct to 11 Nov: hand play copied from a teacher (teacher01, slot01, gapw01, ft01), then the agent's own shop (shop01 to shop04c), the move to the Rust engine and the [[notes/map/Joker reorder AO1|joker reorder]], worth +0.31 blinds per game. The Blue Deck bar was set on 31 Oct ([[notes/map/Blue Deck bar|Blue Deck bar]]).
- 13-14 Nov: shop09 found that observation v1 leaked hidden information and added observation v2, which shows only what a player can see. shop13c, the network later work built on, was trained on 14 Nov. The owner adopted the rule "the minimum tests, then run" on 14 Nov ([[notes/map/Before v3 - learned shops|Before v3]]).
- 17-27 Nov: the disk clean-up and the move to one project home, the standing joker-reorder rule (22 Nov), and scripts stacked on the frozen shop13c up to the 3.50% benchmark ([[notes/map/Scripted-shop benchmark|Scripted-shop benchmark]]). shop26 Stage C (25-26 Nov) and Round 33 (27 Nov) were the last rounds before the reset ([[notes/decisions/v3/system_audit|system audit]]).

## The v3 reset (December 2026)

- 6 Dec: Gemini Neon writes the reset plan ([[notes/decisions/v3/ADVICE|ADVICE.md]]). Its companions, a study of 468 strategy videos ([[notes/map/Expert strategy report|Expert strategy report]]) and the [[notes/decisions/v3/system_audit|system audit]], were added to the repository with it on 12 Dec.
- 12 Dec: the owner accepts the plan as written, drops GPT-6.2-Sol reviews, limits training to the MacBook at night and closes Round 34. A probe finds that the planned shop limits of 192 rows and 640 actions overflow ([[notes/decisions/v3/p0/report|P0 report]]). v3.0 is built the same day ([[notes/decisions/v3/decisions|decisions.md]]).
- 13 Dec:
  - The owner picks Astra's version of the shop limits, decision D-caps, with 2,304 actions and [[notes/map/Reference shop rows|reference shop rows]].
  - 01:02: [[notes/map/v3-0|v3.0]] launches on the MacBook. A memory rule stops it at 06:12 and it resumes a minute later. It stops for the morning at 10:40 at about 25.2M steps. One copy hit a dead end at 25.0M steps. The owner allows a daytime resume, and the copies finish 30M steps at 12:55. v3.0 wins 8.3% of V3_DEV games (249 of 3,000).
  - The owner retires the Linux dev box. The diagnosis traces the dead end to Immolate, and the owner adopts softlock-as-loss ([[notes/map/Dead ends and softlock-as-loss|Dead ends and softlock-as-loss]]). The owner agrees that the next run logs the tag taken at each skip.
  - 15:10: [[notes/map/Ablation A|Ablation A]] launches. Unexplained kills stop its training copies at 15:25 and 16:12 and a curve evaluation at 15:58, so the thread moves it under launchd ([[notes/map/Guard and supervisor|Guard and supervisor]]).
- 14 Dec:
  - 03:26: Ablation A finishes 30M steps. By 03:56 its evaluation is done. It wins 11.6% (347 of 3,000) and shows the [[notes/map/Replay loophole|Replay loophole]]. The readout, revised after the council at about 05:00, recommends [[notes/map/Ablation A2|Ablation A2]].
  - 17:27: Ablation A2 launches by day on the owner's go. The owner also says later runs get no fixed stop time.
- 15 Dec:
  - 01:36: the guard stops A2, because another project's transcription job filled the Mac's swap. A2 resumes at 03:00 from checkpoints at about 19M steps. At the owner's request the thread removes DisplayLink Manager at about 03:40.
  - 07:25: A2's training and evaluation finish. It wins 13.6% (408 of 3,000). The council clears the readout (Astra 8, Opus 9, Neon 9).
  - About 09:00: the owner adopts gamma 0.99 and GAE lambda 0.95 for v3.1, starts a thread to watch skips, and asks for v3.1 to launch as soon as it is ready.
  - About 13:50: the owner sets v3.1's scope. v3.1 takes hands of up to 32 cards, and [[notes/map/Two-step Tarot targeting|Two-step Tarot targeting]] built next, alongside v3.1.
  - 14:21: [[notes/map/v3-1|v3.1]] launches, with no stop time. Ten minutes later the speed check passes at 401-443 steps per second per copy. A study explains its small early updates ([[notes/map/KL and PPO update size|KL and PPO update size]]).
  - 18:35 and 20:43: the owner pauses v3.1, and resumes at 18:58 and 21:24. Between the pauses, 18:58 to 20:43, the run is on battery in Low Power Mode, at 220-310 steps per second.
- 16 Dec:
  - 05:11 to 05:26: a second, shorter battery stretch at 244-307 steps per second, after one slow 5-minute window at 04:36.
  - 11:47: v3.1 finishes 30M steps on all three copies, at 389-391 steps per second over the run. By 12:16 its evaluation, joker-reorder check and learning curves are done. It wins 2.7% (80 of 3,000) against A2's 13.6%, and every copy loses to its twin. The pre-registered reading is to keep A2's network and diagnose.
  - 14:10: a correction to the launch log. Row B15 had listed A2's twins in the wrong order; the files give s1 133, s2 149, s3 126 ([[notes/map/Where sources disagree|Where sources disagree]], item 11).
  - Through the day: four read-only investigations and two council reviews ([[notes/map/v3-1 deep dive|v3.1 deep dive]]). They find no bug and two design suspects, [[notes/map/Shop context|Shop context]] and [[notes/map/Latent growth|Latent growth]].
  - About 16:55: the owner keeps A2 as the base, approves two single-change 5M tests, and moves [[notes/map/Two-step Tarot targeting|Two-step Tarot targeting]] onto A2 in its own thread ([[notes/map/Owner decisions|Owner decisions]]).
  - 17:14: arm L of [[notes/map/v3-1 tests L and S|v3.1 tests L and S]] launches, 3 copies to 5M steps. Arm S follows when L finishes.
  - 17:57: the owner pauses arm L at about 0.97M steps, after asking at about 17:53. As of 19:00 SGT its three copies are still paused.

## Planned (late December 2026 to January 2027)

- From 16 Dec: the two 5M arms read against their bars, then the owner's choice. Two-step Tarot targeting moves onto A2 in its own thread, which is counting the targeting chances in A2's games and has not reported yet. The Neon reviewer's earlier count found 405 Arcana packs opened and 560 targeting Tarots picked or used in A2's 3,000 games.
- 3 Jan: the plan's halfway checkpoint, with an interim notebook entry and a choice of the next step. Its target of 5-10% wins was already met by v3.0 and passed by A and A2.
- 4-17 Jan (plan weeks 5 and 6): the [[notes/map/v3-2 late-ante curriculum|v3.2 late-ante curriculum]], which starts 40% of training games at Antes 4-7, then a failure audit and a frozen January recipe.
- 18-31 Jan (plan weeks 7 and 8): the [[notes/map/January confirmatory run|January confirmatory run]]. Six fresh copies are judged on the untouched V3_CONF_2 deals and the 300-seed panel. The plan hopes for 15-30% wins. To pass, the lower end of the win rate's 95% interval, and each of the 6 copies, must be above 3.50%.

Sources: launch logs `notes/decisions/v3/launch_log.tsv`, `night2_launch_log.tsv`, `ablation_a2/launch_log.tsv` and `v31/launch_log.tsv` (UTC), [[notes/decisions/v3/night1_report|night 1 report]], [[notes/decisions/v3/decisions|decisions.md]], [[notes/decisions/v3/ablation_a/readout_draft|A readout]], [[notes/decisions/v3/ablation_a2/readout|A2 readout]], [[notes/decisions/v3/ADVICE|ADVICE.md]] (week-by-week plan), [[README]], [[AGENTS|AGENTS.md]].
