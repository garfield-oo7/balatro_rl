P=~/jru/venvs/py-rust023/bin/python
for k in 1 2 3; do $P scripts/lh_teacher.py record --agent shop10v_s$k+ov2 --first 31${k}900 --games 12 --workers 3 --chunk 1 --out runs/shop12_pilot/s$k > pilot_s$k.log 2>&1 & done
wait
$P scripts/lh_teacher.py summary --dirs runs/shop12_pilot/s1 runs/shop12_pilot/s2 runs/shop12_pilot/s3 --out pilot_summary.json > pilot_summary.log 2>&1
echo DONE $? > pilot.status
