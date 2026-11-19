# shop25 amendment A3 (PROPOSED, 19 Nov 2026): Linux takes chunks while the Mac cannot run

Status: **PROPOSED**, revision r1. Changes only A2 items 2 and 4 (who may take an unstarted chunk, and the no-answer
default on battery). Everything else in A1 and A2 stays: the dispatcher, its pause, the battery permission, the chunk
command, the manifest and the checks. Takes effect from the campaign-log row `amendment` that names this file's sha256,
after the council (Sol + Opus) passes it or after 3 rounds as the more conservative option.

## Why
The thread asked the owner (12:20 SGT): "While the Mac is away after about 16:00 SGT, should Linux work on chunks?
A (default): Linux takes nothing; the leftover work waits for the Mac on charge. B (recommended): Linux takes one whole
chunk at a time from the top (B25 down) only while the Mac is unplugged; the Mac resumes from the bottom on AC."
Owner, 19 Nov 2026 about 12:35 SGT (voice-typed, verbatim): "Yeah, the MacBook is away and connected to the AC power
then use Linux and let's say that the MacBook is available but not on charge to see my permission first before running
on my MacBook." The thread reads this as option B plus the standing ask-first rule: when the Mac is away, Linux works;
when the Mac is at hand but not on charge, ask the owner before it runs on battery. Which machine works is the owner's
decision; the council reviews only whether the mechanics keep Stage B valid and follow the standing rules.

## Facts (12:40 SGT, 04:40Z)
- Done and checked: B01-B06 (Mac, pulled, sha256 OK, spot checks clean) and B26 (Linux). B07 running on the Mac under
  `dispatcher.sh` (on AC). Unstarted: B08-B25, all in the Mac queue `logs/queue_mac_A2.tsv`, all owner `mac` in
  `round25/chunks.tsv`.
- Speed: Mac (W=12) about 44 min per 50-deal chunk; Linux (W=8) 3 h 07 min for B26.
- The dispatcher reads its queue file again before each launch and runs the first row whose out folder does not exist.
  On battery without a permission it pauses its running chunk (SIGSTOP to the group) or holds between chunks; it never
  moves a chunk. The Linux job copy is at the launch head (d02654fca) that played B26; `runner.sh` is unchanged.
- The watcher (`watch3.sh`) wakes the thread on a BATTERY event, MAC UNREACHABLE (3 failed probes, suppressed while
  `logs/mac_away` exists) and MAC BACK.

## Change
1. **When Linux may take a chunk.** Linux takes a chunk only when, at that moment, the Mac cannot run Stage B work:
   (a) the owner has said the Mac is away (the thread then touches `logs/mac_away` on Linux), or (b) the watcher has
   reported MAC UNREACHABLE, or (c) the Mac is on battery (a BATTERY event) and the owner has said no, or has not
   answered when the 5-minute timer fires. In case (c) the thread asks first, as the MacBook power rule says; a yes
   gives the Mac a `PERMIT_BATTERY` for that episode (A2 item 4) and Linux takes nothing. The Mac on AC, wherever it
   is, keeps running its queue as under A2.
2. **Which chunk.** The highest-numbered chunk that no machine has started (B25 first, then down). One Linux chunk at a
   time. A chunk that has started on either machine never moves (A1); the Mac's paused chunk stays with the Mac.
3. **Order of records for each Linux chunk** (before its launch):
   1. Manifest: that row's owner becomes `linux`, out `out/B<k>_linux_<start>`; commit and push.
   2. If the Mac answers ssh: remove the row from `logs/queue_mac_A2.tsv` (write a new file, then `mv` over it) and
      read it back. If the Mac does not answer, go on; step 4 handles it.
   3. Launch on Linux: `systemd-run --user --unit shop25-<chunk>-linux` running the unchanged
      `runner.sh` (W=8) over a one-row queue `logs/queue_linux_<chunk>.tsv`, so the chunk command is the same as B26's.
      A background wait on the chunk's `DONE`/`FAILED` wakes the thread. A launch row goes in the campaign log.
   4. When the Mac answers again after being unreachable, the thread removes any Linux-owned row from its queue before
      anything else. If the Mac had already started a chunk Linux owns, the manifest owner (Linux, written first)
      counts and the Mac's copy is `excluded`; the rule names the counted copy before either finishes and uses no game
      results.
4. **When Linux stops taking chunks.** When a Linux chunk ends, Linux takes the next one only if 1(a), (b) or (c) still
   holds then. The thread removes `logs/mac_away` when the owner says the Mac is back or the watcher reports MAC BACK
   with the Mac on AC. A running Linux chunk always finishes on Linux.
5. **A failed Linux chunk** reruns whole on Linux as `out/B<k>_linux2_<start>` (manifest row first), its partial output
   kept and marked `excluded`, as A2 item 7 does for the Mac.
6. **Checks unchanged.** Linux outputs stay on Linux under `out/`, finalized with `finalize_panel.py` and spot-checked
   as B26 was. Validity reads the reconciled manifest (`shop25_check.py validity --manifest round25/chunks.tsv`), which
   still needs every deal 964000-965249 exactly once. Dispatch uses only availability, power and completion.

## Questions for the council
- Q1: Do items 1-6 keep Stage B valid and follow the MacBook power rule and A1/A2?
- Q2: Is the collision rule in 3.4 (manifest owner counts, written before launch) sound if both machines start the
  same chunk while the Mac is unreachable?
