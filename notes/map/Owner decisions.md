---
tags: [hub]
---
# Owner decisions (v3 reset, 12-15 Dec 2026)

Each bullet is one row of [[notes/decisions/v3/decisions|decisions.md]], in its order, with the pages it affected. Quotes are the owner's words as recorded there. Back to [[Home]].

## 12 Dec: the reset

- **Direction (12 Dec).** Stop adding scripts that change what the agent does. New networks learn every decision, joker buying included. shop13c is kept only as a benchmark. Affects [[Scripted-shop benchmark]], [[v3-0|v3.0]].
- **D9 (12 Dec).** Path (b): Gemini Neon's full v3 reset. Affects [[v3-0|v3.0]].
- **Plan (12 Dec).** Adopt Neon's `ADVICE.md` exactly as written, without the coordinator's amendments. Affects every v3 experiment.
- **D2, D3, D6, D7 (12 Dec).** Two tracks: explore with 3 copies on V3_DEV, confirm with 6 copies on V3_CONF_2. The v3 reward with a 30-move shop-visit cap. Swaps stay masked. 6 copies to confirm. Affects [[Evaluation blocks]], [[v3 reward]], [[January confirmatory run]].
- **D4 (12 Dec).** Network plus joker reorder only. Affects [[Joker reorder AO1]].
- **D5 (12 Dec).** Close Round 34, because it is a script lever. Affects [[Before v3 - learned shops]].
- **AO (12 Dec).** The joker reorder stays in every arm. Affects [[Joker reorder AO1]].
- **Reviews (12 Dec).** No Sol reviews; automated checks, then one blockers-only round by Opus 5.5 or Neon, plus the advisor. Affects [[Councils and reviews]].
- **Compute (12 Dec).** MacBook only, 23:00-08:00 SGT. Affects [[Compute window]].
- **Approval (12 Dec).** One approval per night covers that night's listed jobs. Affects [[Compute window]].
- **Build reviews (12 Dec, about 21:40 SGT).** Code reviews by GPT-6.3 Astra; Neon sparingly; building mostly by subagents; train as soon as the checks pass. Affects [[Councils and reviews]], [[v3-0|v3.0]].

## 13 Dec: v3.0 and Ablation A

- **D-caps (13 Dec).** Option (a2), Astra's version: 2,304 actions and shop rows stored as references. Affects [[Reference shop rows]], [[Two-step Tarot targeting]].
- **After night 1 (13 Dec, about 11:00 SGT).** Finish v3.0's 30M steps and evaluate now ("don't wait"). Diagnose the s3 dead end. Merge, then work from the Mac. Affects [[v3-0|v3.0]], [[Dead ends and softlock-as-loss]].
- **Stuck pack (13 Dec, about 12:10 SGT).** Neither cut short nor a loss: "check what is the bug that is causing this and how to fix it". Affects [[Dead ends and softlock-as-loss]].
- **Dead end under v3 (13 Dec).** Keep the real game's rule and count the stuck game as a loss. Affects [[Dead ends and softlock-as-loss]], [[v3 reward]].
- **Blind skipping (13 Dec).** No reward change; log the tag taken at each skip. Affects [[Blind skipping and skip tags]].
- **Balatro game files (13 Dec).** Rely on the simulator's copy of the skip rule for now. Affects [[Blind skipping and skip tags]].
- **Model backups (13 Dec, 16:45 SGT).** New v3 models stay on the Mac only for now; treat each as the last copy. Affects [[Ablation A]], [[Ablation A2]], [[v3-1|v3.1]].
- **The three unexplained kills (13 Dec).** Cause not confirmed; long jobs now run under launchd. Affects [[Guard and supervisor]].

## 14-15 Dec: A2 and v3.1

- **Stop time and window for A2 (14 Dec, about 17:40 SGT).** Launch A2 now and run to 10:30 SGT; later runs get no built-in stop time. Affects [[Ablation A2]], [[Compute window]].
- **A2 guard stop, resume and DisplayLink (15 Dec, 01:36-03:30 SGT).** Resume after the transcription job; report guard stops at once. Affects [[Guard and supervisor]], [[Ablation A2]].
- **A2 result (15 Dec, about 07:30 SGT).** 408 of 3,000 wins (13.6%); the shorter horizon carries A's gain. Affects [[Ablation A2]], [[Gamma and GAE lambda]].
- **After A2 (15 Dec, about 09:00 SGT).** v3.1 takes gamma 0.99 and lambda 0.95 now, with no separate confirmation. Publish the notebook and results page. Start a v3.1 thread and a skip-watch thread. Affects [[v3-1|v3.1]], [[January confirmatory run]], [[Blind skipping and skip tags]].
- **v3.1 scope (15 Dec, about 13:50 SGT).** Two-step Tarot targeting is built next, alongside v3.1. Hand-card slots: 32. Affects [[Two-step Tarot targeting]], [[Slot head and hand_refs]], [[v3-1|v3.1]].
