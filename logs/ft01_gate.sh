#!/bin/bash
# ft01 gate (b) (notes/decisions/ft01_preregistration.md, frozen): when runs/ft01_s1/ckpt/ppo_500000_steps.zip exists,
# plain rows of ft01_s1@500k, then its + C panel paired against gapw01_s1 + C; 2 workers, 1 if under 2.5 GB available
cd /home/lostcase/personal_projects/balatro_rl
P=.balatro/bin/python
stamp() { echo "$(date -u +%FT%TZ) $*"; }
until [ -f runs/ft01_s1/ckpt/ppo_500000_steps.zip ]; do sleep 120; done
sleep 30                                                   # let the checkpoint finish writing
avail=$(free -m | awk '/^Mem:/ {print $7}'); w=2; [ "$avail" -lt 2500 ] && w=1
stamp "gate start: available ${avail} MB, workers $w"; free -m
$P scripts/reevaluate.py --agents ft01_s1@500k --workers $w --note "ft01 (PPO fine-tune of gapw01 with shop C in the loop) @500k, own shop, greedy" > logs/reevaluate_ft01_s1_500k.log 2>&1; stamp "plain ft01_s1@500k exit $?"
$P scripts/scripted_shop.py --run ft01@500k --models ft01_s1@500k --arms A C --versus gapw01 --record --workers $w --entry "entry 36" --out runs/ft01_s1_500k_shopC_panel > logs/shop_panel_ft01_s1_500k.log 2>&1; stamp "+C ft01_s1@500k exit $?"
