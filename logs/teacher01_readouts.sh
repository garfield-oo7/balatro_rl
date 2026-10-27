#!/bin/bash
# teacher01 remaining readouts (owner, 28 Oct: all of them) and the second TEACH recording; at most 6 workers at a time.
cd /home/lostcase/personal_projects/balatro_rl
P=.balatro/bin/python
stamp() { echo "$(date -u +%FT%TZ) $*" >> logs/teacher01_readouts.log; }
STUDENTS="teacher01bc_s1 teacher01bc_s2 teacher01bc_s3 teacher01bca_s1"
HP=data/jackdaw_ca0c061/hand_play_teacher01
stamp "start"
# readout 9: sampled plain rows (torch seeded per row)
$P scripts/reevaluate.py --agents $STUDENTS --modes sampled --workers 6 --note "teacher01 clones, own shop, sampled" > logs/reevaluate_teacher01_sampled.log 2>&1; stamp "sampled rows exit $?"
# readout 8: hand-play diagnostics on panel seeds 100000-100049, own shop (lookahead: 1 core, alongside the failure analysis below)
( $P scripts/diagnose_hand_play.py --player lookahead --seeds 50 --out $HP/lookahead.csv > notes/decisions/hand_play_ca0c061_lookahead.txt 2>&1; stamp "diag lookahead exit $?"
  for a in $STUDENTS; do $P scripts/diagnose_hand_play.py --model runs/$a/final.zip --discard-menu --actions 640 --seeds 50 --out $HP/$a.csv > notes/decisions/hand_play_ca0c061_$a.txt 2>&1; stamp "diag $a exit $?"; done ) &
DIAG=$!
# readouts 4, 5, 10: failure analysis of the frozen clones + C (5 workers beside the diagnostics)
$P scripts/failure_analysis.py --run teacher01bc --workers 5 > logs/failure_analysis_teacher01bc.log 2>&1; stamp "failure analysis teacher01bc exit $?"
wait $DIAG
# readout 2: teacher labels on each frozen clone's own panel states (50 panel games with shop C, the student acts)
for k in 1 2 3; do
  $P scripts/record_teacher.py --teacher lookahead --student runs/teacher01bc_s$k/final.zip --beta 0 --prefix EVAL --games 50 --first-seed 100000 \
     --workers 2 --out runs/teacher01_matched_s$k > logs/teacher01_matched_s$k.log 2>&1 &
done
wait; stamp "matched states exit (see logs/teacher01_matched_s*.log)"
$P scripts/failure_analysis.py --run teacher01bca --models teacher01bca_s1 --workers 6 > logs/failure_analysis_teacher01bca.log 2>&1; stamp "failure analysis teacher01bca exit $?"
# owner decision 3: second TEACH recording for the next experiment (seeds 435-869)
$P scripts/record_teacher.py --teacher lookahead --games 435 --first-seed 435 --workers 6 --out runs/teacher01_data2 > logs/teacher01_record2.log 2>&1; stamp "recording batch 2 exit $?"
# readout 10 for the teacher: failure analysis of lookahead + C (longest; not resumable)
$P scripts/failure_analysis.py --run lookahead --workers 6 > logs/failure_analysis_lookahead.log 2>&1; stamp "failure analysis lookahead exit $?"
stamp "done"
