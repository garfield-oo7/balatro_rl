#!/bin/bash
# Install the A2 supervisor for one approved night under launchd. Usage: install_night.sh YYYY-MM-DD (the SGT date the
# night starts on). Copies this folder's scripts to jobs/v3a2/ (prints their sha256 for the launch log), writes the
# plist with absolute paths (launchd does not expand ~), boots out last night's job, and bootstraps the new one. The
# supervisor itself waits for 23:00 SGT. Refuses while a supervisor or a copy runs, or after a guard STOPPED
# (a human reads logs/guard.log first, then moves logs/guard.status aside).
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); . "$here/env.sh"
NIGHT=$1; L=balatro.v3a2.supervisor; P=$J/$L.plist
[ -d "$J/run" ] || { echo "no job copy $J/run"; exit 1; }
pgrep -f "supervisor_v3a2[.]sh" >/dev/null && { echo "a supervisor is running; not installing"; exit 1; }
pgrep -f "run-name ${RUN}_[s]" >/dev/null && { echo "a copy is running; not installing"; exit 1; }
grep -q "^STOPPED" "$J/run/logs/guard.status" 2>/dev/null && { echo "guard STOPPED last time: $(cat "$J/run/logs/guard.status")"; exit 1; }
for f in env.sh supervisor_v3a2.sh guard_v3a2.sh rss_sampler.sh hb.sh gate_a6.sh; do cp "$here/$f" "$J/$f"; done
(cd "$J" && shasum -a 256 env.sh supervisor_v3a2.sh guard_v3a2.sh rss_sampler.sh hb.sh gate_a6.sh)
mkdir -p "$J/run/logs"
cat > "$P" <<PL
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$L</string>
  <key>ProgramArguments</key><array><string>/bin/bash</string><string>$J/supervisor_v3a2.sh</string><string>$NIGHT</string></array>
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
launchctl bootout gui/$(id -u)/$L 2>/dev/null && echo "booted out the previous $L" || true
launchctl bootstrap gui/$(id -u) "$P"
launchctl print gui/$(id -u)/$L | grep -E "state|program|arguments" -A0 | head -5
echo "installed $L for the night of $NIGHT at $(TZ=Asia/Singapore date '+%F %H:%M SGT'); $(pmset -g batt | head -1)"
