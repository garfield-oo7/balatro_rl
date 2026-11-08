#!/bin/bash
# amendment 2 guard: once run09_s1 is done, stop the old launcher (it would start run09_s2) and restart the
# campaign unit on the amended scripts/campaign_launch.sh, which skips finished seeds and starts run10_s1.
cd /home/lostcase/personal_projects/balatro_rl
until grep -q "done run09_s1" logs/campaign_launch.log; do sleep 10; done
systemctl --user stop balatro-campaign.service
echo "$(date -u +%FT%TZ) note: amendment 2, old launcher stopped after run09_s1; run09_s2 start aborted" >> logs/campaign_launch.log
[ -d runs/run09_s2 ] && mv runs/run09_s2 runs/run09_s2.aborted-amendment2
[ -f logs/run09_s2.log ] && mv logs/run09_s2.log logs/run09_s2.aborted-amendment2.log
sleep 5
systemctl --user reset-failed balatro-campaign.service 2>/dev/null
systemd-run --user --unit=balatro-campaign --same-dir /bin/sh -c "exec bash scripts/campaign_launch.sh >> logs/campaign_launch.log 2>&1"
echo "$(date -u +%FT%TZ) guard: relaunched"
