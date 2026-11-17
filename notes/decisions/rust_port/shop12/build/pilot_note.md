# shop12 pilot (14 Nov 2026, about 09:39-09:46 SGT, Mac `~/jru/shop12_work/pilot` at eb58384)

`lh_teacher.py record` with shop10v_s1/s2/s3+ov2 on deals 311900-311911, 312900-312911, 313900-313911 (12 per copy, LH2AO),
then `lh_teacher.py summary` -> `pilot_summary.json`.

Caveats:
- A first launch with 12 workers per copy (36 workers, more than the memory allows) was killed after a few seconds,
  but its ProcessPoolExecutor workers survived their parent (ppid 1, 39 processes including 3 resource trackers; found
  and killed at about 09:50 SGT). They shared the cores with the pilot and may have written some of its game files
  (the same deals: each game depends on its deal only, so the content is the same). The pilot's seconds per game
  (127 s mean) are therefore not a cost estimate; the plan uses shop11's measured rate. Production runs each job in its
  own process group and stops it by group.
- The pilot predates the slot action types in the record (`types`), so its files cannot train; the smoke records again.

Used for: label-kind rates, changed-label rates, menu coverage of LH's chosen slots (plays 295/392 scored, discards
6/98), bytes per decision.
