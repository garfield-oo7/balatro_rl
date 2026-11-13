#!/bin/bash
# shop11 smoke (shop11_plan.md section 5.2): shop10v_s1+ov2 on arms A, AO, LH2 and LH2AO (A and AO so that the Ante 1-4 check runs on real games), 10 non-panel deals 900000-900009,
# in the production clone ~/jru/shop11_run, into a new scratch folder; then smoke-report prints per arm the LH counters
# (decisions, changed, stepped aside), AO's counters, the games with LH decisions and AO firings both above zero, the
# provenance and seconds per game, and runs the validity accounting on the 10 deals. Records nothing.
#   bash notes/decisions/rust_port/shop11/results/smoke.sh [workers, default 2]
R=~/jru/shop11_run; P=~/jru/venvs/py-rust023/bin/python; SRC=~/jru/shop10_run; WK=${1:-2}
cd $R || exit 1
F=runs/jackdaw_0.2.3+scoreapi.597d581; mkdir -p $F
for k in 1 2 3; do [ -e $F/shop10v_s$k ] || ln -s $SRC/$F/shop10v_s$k $F/shop10v_s$k; done
D=$R/out/smoke_$(date -u +%Y%m%dT%H%M%SZ); mkdir -p $R/out
echo "smoke out $D (head $(git rev-parse --short HEAD))"
/usr/bin/time -p $P scripts/rust_shop_panel.py --agents shop10v_s1+ov2 --arms A AO LH2 LH2AO --seed-offset 900000 --seeds 10 \
    --workers $WK --out $D --fresh > $D.log 2>&1; rc=$?
tail -5 $D.log; echo "panel exit=$rc"; [ $rc -eq 0 ] || exit 1
$P scripts/shop11_check.py smoke-report --results $D/results.json
