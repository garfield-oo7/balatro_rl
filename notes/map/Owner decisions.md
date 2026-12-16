---
tags: [hub]
---
# Owner decisions (v3 reset, 12-16 Dec 2026)

Each bullet up to 15 Dec is one row of [[notes/decisions/v3/decisions|decisions.md]], in its order, with the pages it affected. Quotes are the owner's words as recorded there. The 16 Dec decisions are one row of decisions.md, "v3.1 result, deep dive and what follows"; the bullets below also cite the files that record them. Back to [[notes/map/Home|Home]].

## 12 Dec: the reset

- **Direction (12 Dec).** Stop adding scripts that change what the agent does. New networks learn every decision, joker buying included. shop13c is kept only as a benchmark. Affects [[notes/map/Scripted-shop benchmark|Scripted-shop benchmark]], [[notes/map/v3-0|v3.0]].
- **D9 (12 Dec).** Path (b): Gemini Neon's full v3 reset. Affects [[notes/map/v3-0|v3.0]].
- **Plan (12 Dec).** Adopt Neon's `ADVICE.md` exactly as written, without the coordinator's amendments. Affects every v3 experiment.
- **D2, D3, D6, D7 (12 Dec).** Two tracks: explore with 3 copies on V3_DEV, confirm with 6 copies on V3_CONF_2. The v3 reward with a 30-move shop-visit cap. Swaps stay masked. 6 copies to confirm. Affects [[notes/map/Evaluation blocks|Evaluation blocks]], [[notes/map/v3 reward|v3 reward]], [[notes/map/January confirmatory run|January confirmatory run]].
- **D4 (12 Dec).** Network plus joker reorder only. Affects [[notes/map/Joker reorder AO1|Joker reorder AO1]].
- **D5 (12 Dec).** Close Round 34, because it is a script lever. Affects [[notes/map/Before v3 - learned shops|Before v3 - learned shops]].
- **AO (12 Dec).** The joker reorder stays in every arm. Affects [[notes/map/Joker reorder AO1|Joker reorder AO1]].
- **Reviews (12 Dec).** No Sol reviews; automated checks, then one blockers-only round by Opus 5.5 or Neon, plus the advisor. Affects [[notes/map/Councils and reviews|Councils and reviews]].
- **Compute (12 Dec).** MacBook only, 23:00-08:00 SGT. Affects [[notes/map/Compute window|Compute window]].
- **Approval (12 Dec).** One approval per night covers that night's listed jobs. Affects [[notes/map/Compute window|Compute window]].
- **Build reviews (12 Dec, about 21:40 SGT).** Code reviews by GPT-6.3 Astra; Neon sparingly; building mostly by subagents; train as soon as the checks pass. Affects [[notes/map/Councils and reviews|Councils and reviews]], [[notes/map/v3-0|v3.0]].

## 13 Dec: v3.0 and Ablation A

- **D-caps (13 Dec).** Option (a2), Astra's version: 2,304 actions and shop rows stored as references. Affects [[notes/map/Reference shop rows|Reference shop rows]], [[notes/map/Two-step Tarot targeting|Two-step Tarot targeting]].
- **After night 1 (13 Dec, about 11:00 SGT).** Finish v3.0's 30M steps and evaluate now ("don't wait"). Diagnose the s3 dead end. Merge, then work from the Mac. Affects [[notes/map/v3-0|v3.0]], [[notes/map/Dead ends and softlock-as-loss|Dead ends and softlock-as-loss]].
- **Stuck pack (13 Dec, about 12:10 SGT).** Neither cut short nor a loss: "check what is the bug that is causing this and how to fix it". Affects [[notes/map/Dead ends and softlock-as-loss|Dead ends and softlock-as-loss]].
- **Dead end under v3 (13 Dec).** Keep the real game's rule and count the stuck game as a loss. Affects [[notes/map/Dead ends and softlock-as-loss|Dead ends and softlock-as-loss]], [[notes/map/v3 reward|v3 reward]].
- **Blind skipping (13 Dec).** No reward change; log the tag taken at each skip. Affects [[notes/map/Blind skipping and skip tags|Blind skipping and skip tags]].
- **Balatro game files (13 Dec).** Rely on the simulator's copy of the skip rule for now. Affects [[notes/map/Blind skipping and skip tags|Blind skipping and skip tags]].
- **Model backups (13 Dec, 16:45 SGT).** New v3 models stay on the Mac only for now; treat each as the last copy. Affects [[notes/map/Ablation A|Ablation A]], [[notes/map/Ablation A2|Ablation A2]], [[notes/map/v3-1|v3.1]].
- **The three unexplained kills (13 Dec, 15:25, 15:58 and 16:12 SGT).** Cause not confirmed. Long jobs now run under launchd. Affects [[notes/map/Guard and supervisor|Guard and supervisor]].

## 14-15 Dec: A2 and v3.1

- **Stop time and window for A2 (14 Dec, about 17:40 SGT).** Launch A2 now and run to 10:30 SGT. The go came at about 17:20 and A2 launched at 17:27 ([[notes/map/Where sources disagree|Where sources disagree]], item 9). Later runs get no built-in stop time. Affects [[notes/map/Ablation A2|Ablation A2]], [[notes/map/Compute window|Compute window]].
- **A2 guard stop, resume and DisplayLink (15 Dec, 01:36-03:30 SGT).** Resume after the transcription job; report guard stops at once. Affects [[notes/map/Guard and supervisor|Guard and supervisor]], [[notes/map/Ablation A2|Ablation A2]].
- **A2 result (15 Dec, about 07:30 SGT).** 408 of 3,000 wins (13.6%); the shorter horizon carries A's gain. Affects [[notes/map/Ablation A2|Ablation A2]], [[notes/map/Gamma and GAE lambda|Gamma and GAE lambda]].
- **After A2 (15 Dec, about 09:00 SGT).** v3.1 takes gamma 0.99 and lambda 0.95 now, with no separate confirmation. Publish the notebook and results page. Start a v3.1 thread that launches training as soon as it is ready, without waiting for 23:00, and a skip-watch thread. Affects [[notes/map/v3-1|v3.1]], [[notes/map/January confirmatory run|January confirmatory run]], [[notes/map/Blind skipping and skip tags|Blind skipping and skip tags]].
- **v3.1 scope (15 Dec, about 13:50 SGT).** Two-step Tarot targeting is built next, alongside v3.1. Hand-card slots: 32. Affects [[notes/map/Two-step Tarot targeting|Two-step Tarot targeting]], [[notes/map/Slot head and hand_refs|Slot head and hand_refs]], [[notes/map/v3-1|v3.1]].

## 16 Dec: after v3.1 lost

- **Keep A2 as the base (16 Dec).** v3.1's entity network is set aside as the live recipe, as the pre-registered rule says. Affects [[notes/map/Ablation A2|Ablation A2]], [[notes/map/v3-1|v3.1]], [[notes/map/Entity network|Entity network]].
- **Two single-change tests (16 Dec, about 16:55 SGT).** "just run and build that into entity tests now in the afternoon". One arm per design suspect, 3 copies each, stopped at 5M steps, launched the same afternoon rather than at 23:00. Affects [[notes/map/v3-1 tests L and S|v3.1 tests L and S]], [[notes/map/Latent growth|Latent growth]], [[notes/map/Shop context|Shop context]], [[notes/map/Compute window|Compute window]].
- **Tarot targeting moves onto A2 (16 Dec, about 16:55 SGT).** "then in the meantime we can work on A2 afterwards with all of the tarot card fixes as well". It runs in its own thread, against A2 rather than v3.1. Affects [[notes/map/Two-step Tarot targeting|Two-step Tarot targeting]].
- **Resume with a new schedule (16 Dec).** The trainer gained an opt-in flag, `--resume-new-schedule`, that lets a resumed run take a changed learning-rate or entropy schedule. No run uses it, and leaving it out keeps resume exact as before. Affects [[notes/map/Exact resume|Exact resume]].

The quotes come from [[notes/decisions/v3/v31_tests/hypothesis|the tests L and S hypothesis]], which records the owner's approval, and [[notes/decisions/v3/v31/readout|the v3.1 readout]] lists the same four decisions. The resume flag landed in `scripts/train_ppo_baseline.py`, with its own note at `notes/decisions/v3/resume_new_schedule.md`. The deep dive's proposed rule about which metric to compare is still open ([[notes/map/KL and PPO update size|KL and PPO update size]]).
