#!/bin/bash
# Install the A2 supervisor for one approved night under launchd. Usage: install_night.sh YYYY-MM-DD [HHMM] (the SGT
# date the night starts on and, only when the owner approved an earlier start, its SGT opening time; default 23:00). Run between 08:00 SGT that day and 07:30 next morning. Copies this folder's scripts to jobs/v3a2/
# (prints their sha256 for the launch log), writes the plist with absolute paths (launchd does not expand ~), boots out
# the previous night's job, bootstraps the new one and checks that the supervisor runs. The supervisor keeps the Mac
# awake itself (caffeinate -w) and waits for the opening time; the plist is Ablation A's (ProcessType Interactive). Refuses on battery power, while a supervisor or a copy runs, and after
# a guard stop (a human reads logs/guard.log first, then moves logs/guard.STOPPED aside).
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); . "$here/env.sh"
NIGHT=$1; OPEN_AT=${2:-}; L=balatro.v3a2.supervisor; P=$J/$L.plist; D=gui/$(id -u)
night_times "$NIGHT" $OPEN_AT
[ "$(now)" -ge $install_from ] && [ "$(now)" -lt $last_start ] || { echo "not the night of $NIGHT (install from 08:00 SGT that day)"; exit 1; }
[ -d "$J/run" ] || { echo "no job copy $J/run"; exit 1; }
on_ac || { echo "on battery power: plug in the Mac (and keep the lid open) first"; exit 1; }
pgrep -f "supervisor_v3a2[.]sh" >/dev/null && { echo "a supervisor is running; not installing"; exit 1; }
pgrep -f "$COPY" >/dev/null && { echo "a copy is running; not installing"; exit 1; }
[ -f "$J/run/logs/guard.STOPPED" ] && { echo "guard stopped the run: $(cat "$J/run/logs/guard.STOPPED")"; exit 1; }
for f in env.sh supervisor_v3a2.sh guard_v3a2.sh rss_sampler.sh hb.sh gate_a6.sh; do cp "$here/$f" "$J/$f"; done
(cd "$J" && shasum -a 256 env.sh supervisor_v3a2.sh guard_v3a2.sh rss_sampler.sh hb.sh gate_a6.sh)
mkdir -p "$J/run/logs"
cat > "$P" <<PL
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$L</string>
  <key>ProgramArguments</key><array><string>/bin/bash</string><string>$J/supervisor_v3a2.sh</string><string>$NIGHT</string>${OPEN_AT:+<string>$OPEN_AT</string>}</array>
  <key>EnvironmentVariables</key><dict><key>PATH</key><string>/usr/bin:/bin:/usr/sbin:/sbin:/opt/homebrew/bin</string></dict>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><false/>
  <key>AbandonProcessGroup</key><true/>
  <key>ProcessType</key><string>Interactive</string>
  <key>StandardOutPath</key><string>$J/run/logs/supervisor.out</string>
  <key>StandardErrorPath</key><string>$J/run/logs/supervisor.err</string>
</dict></plist>
PL
plutil -lint "$P"
if launchctl print $D/$L >/dev/null 2>&1; then
  launchctl bootout $D/$L || true
  for i in $(seq 20); do launchctl print $D/$L >/dev/null 2>&1 || break; sleep 0.5; done
  launchctl print $D/$L >/dev/null 2>&1 && { echo "old $L still loaded after bootout"; exit 1; }
  echo "booted out the previous $L"
fi
launchctl bootstrap $D "$P"
sleep 2
pgrep -f "supervisor_v3a2[.]sh $NIGHT" >/dev/null || { echo "supervisor not running after bootstrap; see $J/run/logs/supervisor.*"; exit 1; }
echo "installed $L for the night of $NIGHT at $(TZ=Asia/Singapore date '+%F %H:%M SGT'); $(pmset -g batt | grep -m1 drawing)"
