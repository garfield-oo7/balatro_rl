"""Watch the low-rate tail: python3 watch.py JOB_DIR [--once]. Reads logs only and never stops a process.

Stop rule (prereg.md): the plain mean of the logged `win_rate` rows over the latest 5M steps of a copy is below 30%.
Prints a line when a copy trips the rule, a log shows an error, resident memory passes 14 GB (cap 16), a launch-log row
is added, or the launchd job ends. `--once` prints one status table and exits.
"""
import os, pathlib, re, subprocess, sys, time

JOB, SPAN, LABEL = pathlib.Path(sys.argv[1]), 5_000_000, "balatro.v3tail.supervisor"
ROW = re.compile(r"\|\s+(win_rate|total_timesteps|learning_rate)\s+\|\s+(\S+)")


def copy(log):
    rows, win, lr = [], None, None
    for k, v in ROW.findall(log.read_text(errors="replace")):
        if k == "win_rate": win = float(v)
        elif k == "learning_rate": lr = float(v)
        elif win is not None: rows.append((int(float(v)), win))
    if not rows: return None
    end = rows[-1][0]
    last = [w for s, w in rows if s > end - SPAN]
    return end, sum(last) / len(last), end - rows[0][0] >= SPAN, lr


def memory():
    out = subprocess.run(["ps", "-Ao", "rss=,command="], capture_output=True, text=True).stdout.splitlines()
    mine = [l for l in out if "scripts/train_ppo_baseline.py" in l or "scripts/v3_eval.py" in l or "py-j130-fast" in l]
    return sum(int(l.split()[0]) for l in mine) / 2**20


def loaded():
    r = subprocess.run(["launchctl", "print", f"gui/{os.getuid()}/{LABEL}"], capture_output=True, text=True)
    return "state = running" in r.stdout


def logs(): return sorted(p for p in (JOB / "logs").glob("*.log") if "smoke" not in p.name)


if "--once" in sys.argv:
    for p in logs():
        c = copy(p) if p.name.startswith("v3_tail250_s") else None
        if c: print(f"{p.stem}\t{c[0] / 1e6:.1f}M\twin {c[1]:.1%} over last {SPAN // 10**6}M\tlr {c[3]}")
    print(f"memory {memory():.1f} GiB, job running: {loaded()}")
    sys.exit()

told, seen = set(), len((JOB / "launch_log.tsv").read_text().splitlines())


def tell(key, text):
    if key not in told: told.add(key); print(text, flush=True)


while True:
    running = loaded()
    for p in logs():
        text = p.read_text(errors="replace")
        if re.search(r"Traceback|\w+Error:|FloatingPoint|INVALID", text): tell((p, "err"), f"ERROR in {p.name}")
        c = copy(p)
        if c and c[2] and c[1] < 0.30: tell((p, "stop"), f"STOP RULE {p.stem}: {c[1]:.1%} at {c[0]}")
    if (m := memory()) > 14: tell("mem", f"MEMORY {m:.1f} GiB")
    rows = (JOB / "launch_log.tsv").read_text().splitlines()
    for r in rows[seen:]: print(r, flush=True)
    seen = len(rows)
    if not running: print("JOB ENDED", flush=True); break
    time.sleep(20)
