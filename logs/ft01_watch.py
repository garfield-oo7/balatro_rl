"""ft01 watch: per seed, steps, last window steps/s, mean approx_kl / clip over the last 12 rollouts, dead ends,
truncations, training mean ante. Prints ALERT lines for gate (a) (first 500k), tracebacks, dead ends or truncations."""
import re, sys, subprocess
alerts = []
for k in (1, 2, 3):
    t = open(f"logs/ft01_s{k}.log").read()
    get = lambda key: [float(x) for x in re.findall(rf"\|\s+{key}\s+\|\s+([-\d.e]+)", t)]
    steps, kl, clip = get("total_timesteps"), get("approx_kl"), get("clip_fraction")
    win, ante, de, tr = get("steps_per_second_window"), get("mean_ante_reached"), get("dead_ends"), get("truncations")
    n = int(steps[-1]) if steps else 0
    mk = sum(kl[-12:]) / max(len(kl[-12:]), 1); mc = sum(clip[-12:]) / max(len(clip[-12:]), 1)
    print(f"s{k} {n} steps, {win[-1] if win else 0:.1f} steps/s, kl12 {mk:.4f}, clip12 {mc:.3f}, ante {ante[-1] if ante else 0:.2f}, dead {max(de or [0]):.0f}, trunc {max(tr or [0]):.0f}")
    if n <= 500_000 and len(kl) >= 12 and (mk > 0.02 or mc > 0.15): alerts.append(f"ALERT gate (a) s{k}")
    if "Traceback" in t: alerts.append(f"ALERT traceback s{k}")
    if max(de or [0]) > 0 or max(tr or [0]) > 0: alerts.append(f"ALERT dead ends/truncations s{k}")
    if subprocess.run(["systemctl", "--user", "is-active", "-q", f"ft01-s{k}"]).returncode and n < 1_000_000: alerts.append(f"ALERT unit ft01-s{k} not active at {n}")
print("\n".join(alerts))
sys.exit(1 if alerts else 0)
