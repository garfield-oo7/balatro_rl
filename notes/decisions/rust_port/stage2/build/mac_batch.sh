#!/bin/bash
# Stage 2 steps 1-2 Mac batch (at most 8 processes at a time). Run on the Mac from ~/jru/port (an rsync copy of this
# worktree's scripts/, tests/ and notes/decisions/rust_port/; the commit and file hashes in ~/jru/port/COMMIT):
#   nohup bash notes/decisions/rust_port/stage2/build/mac_batch.sh > ~/jru/stage2_build/batch.log 2>&1 &
# Wave 1: the 2.1-2.3 exports and Part B (42404f6). Wave 2: the converter class data and the convert-and-load re-export
# of every Stage 1 tape (42404f6). Wave 3: the Rust load check per family and the seed check.
set -u
cd ~/jru/port
D=~/jru/stage2_testdata
L=~/jru/stage2_build/logs
B=notes/decisions/rust_port/stage2/build
P="$HOME/.cache/jdvenvs/py-42404f6/bin/python -I"
R="$HOME/.cache/jdvenvs/py-rust023/bin/python -I"
export OMP_NUM_THREADS=1
mkdir -p $D/golden $D/discard $D/fixtures $D/partb $D/classes $D/classes_p1 $D/s1plain/tapes $D/s1plain/deep $D/s1plain/tapes3 $L
date
# ---- wave 1 (8)
$P $B/golden_py.py $D/golden legacy > $L/golden_legacy.txt 2>&1 &
$P $B/golden_py.py $D/golden honest > $L/golden_honest.txt 2>&1 &
$P $B/discard_py.py $D/discard 640 fixture > $L/discard_640_fixture.txt 2>&1 &
$P $B/discard_py.py $D/discard 640 stage2 > $L/discard_640_stage2.txt 2>&1 &
$P $B/discard_py.py $D/discard 500 fixture > $L/discard_500_fixture.txt 2>&1 &
$P $B/discard_py.py $D/discard 500 stage2 > $L/discard_500_stage2.txt 2>&1 &
$P $B/fixtures_py.py $D/fixtures/fixtures.jsonl.gz > $L/fixtures.txt 2>&1 &
$P $B/partb_py.py $D/partb/partb_py.jsonl.gz > $L/partb.txt 2>&1 &
wait
date
# ---- wave 2 (8)
names() { ls $1 | grep '^w' | sed -e 's/^w//' -e 's/\.jsonl\.gz$//'; }
T1=~/jru/stage1_testdata/tapes; T2=~/jru/s7deep/tapes; T3=~/jru/stage2_inputs/tapes3
$P $B/gen_classes.py $D/classes stage0 > $L/classes_stage0.txt 2>&1 &
($P $B/gen_classes.py $D/classes_p1 p1 $T1 710020_b218_a500; $P $B/gen_classes.py $D/classes_p1 p1 $T2 710035_b218_a640) > $L/classes_p1.txt 2>&1 &
$P $B/gen_classes.py $D/s1plain/tapes p1plain $T1 $(names $T1 | head -60) > $L/s1plain_tapes_a.txt 2>&1 &
$P $B/gen_classes.py $D/s1plain/tapes p1plain $T1 $(names $T1 | tail -n +61) > $L/s1plain_tapes_b.txt 2>&1 &
$P $B/gen_classes.py $D/s1plain/deep p1plain $T2 $(names $T2 | head -60) > $L/s1plain_deep_a.txt 2>&1 &
$P $B/gen_classes.py $D/s1plain/deep p1plain $T2 $(names $T2 | tail -n +61) > $L/s1plain_deep_b.txt 2>&1 &
$P $B/gen_classes.py $D/s1plain/tapes3 p1plain $T3 $(names $T3 | head -60) > $L/s1plain_tapes3_a.txt 2>&1 &
$P $B/gen_classes.py $D/s1plain/tapes3 p1plain $T3 $(names $T3 | tail -n +61) > $L/s1plain_tapes3_b.txt 2>&1 &
wait
date
# ---- wave 3 (7 + 1)
for fam in golden discard fixtures partb classes classes_p1 s1plain; do
  $R $B/load_rs.py $D/$fam $L/load_$fam.json > $L/load_$fam.txt 2>&1 &
done
python3 $B/check_seeds.py $D > $L/check_seeds.txt 2>&1 &
wait
date
echo DONE
