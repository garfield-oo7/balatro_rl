"""Watch the half-rate run: python3 watch.py JOB_DIR [--once | --replay LOG...]. Reads only and never stops a process.

Exits with a message at the first thing that needs a person: a copy trips a stop rule (prereg.md), a log shows an
error, resident memory passes 14 GiB (cap 16), the Mac is on battery, free disk is under 30 GiB, a log is silent for
10 minutes, or the launchd job ends. `--once` prints one status table. `--replay` runs the stop rule over finished logs.
"""
import os, pathlib, re, shutil, subprocess, sys, time

LABEL, M = "balatro.v3halflr.supervisor", 1_000_000
ROW = re.compile(r"\|\s+(win_rate|total_timesteps|learning_rate)\s+\|\s+(\S+)")


def curve(log):
    """[(step, win rate)], learning rate"""
    rows, win, lr = [], None, None
    for k, v in ROW.findall(log.read_text(errors="replace")):
        if k == "win_rate": win = float(v)
        elif k == "learning_rate": lr = float(v)
        elif win is not None: rows.append((int(float(v)), win))
    return rows, lr


def windows(rows):
    """mean win rate of each full 5M steps: {5M: mean over 0-5M, 10M: ...}"""
    out, end = {}, rows[-1][0] if rows else 0
    for hi in range(5 * M, end + 1, 5 * M):
        w = [x for s, x in rows if hi - 5 * M < s <= hi]
        if w: out[hi] = sum(w) / len(w)
    return out


def trips(rows):
    """First stop-rule breach, or None. `broke`: from 50M on, under half of the copy's own best earlier 5M window.
    `never learned`: from 100M on, under 5%."""
    w = windows(rows)
    for hi, x in w.items():
        best = max((y for h, y in w.items() if h < hi), default=0)
        if hi >= 50 * M and x < best / 2: return f"broke: {x:.1%} at {hi // M}M, best {best:.1%}"
        if hi >= 100 * M and x < 0.05: return f"never learned: {x:.1%} at {hi // M}M"


def memory():
    out = subprocess.run(["ps", "-Ao", "rss=,command="], capture_output=True, text=True).stdout.splitlines()
    return sum(int(l.split()[0]) for l in out if "py-j130-fast" in l or "scripts/v3_eval.py" in l or "train_ppo_baseline.py" in l) / 2**20


def loaded():
    r = subprocess.run(["launchctl", "print", f"gui/{os.getuid()}/{LABEL}"], capture_output=True, text=True)
    return "state = running" in r.stdout


def logs(): return sorted((JOB / "logs").glob("v3_halflr_*_s*.log"))


def done(log): return (JOB / "run/runs/jackdaw_1.3.0" / log.stem / "final.zip").exists()


if __name__ == "__main__":
    JOB = pathlib.Path(sys.argv[1])
    if "--replay" in sys.argv:
        for p in map(pathlib.Path, sys.argv[3:]): print(p.name, trips(curve(p)[0]))
    elif "--once" in sys.argv:
        for p in logs():
            rows, lr = curve(p)
            if rows:
                last = [x for s, x in rows if s > rows[-1][0] - 5 * M]
                print(f"{p.stem}\t{rows[-1][0] / M:.1f}M\twin {sum(last) / len(last):.1%} over last 5M\tlr {lr}\tstop rule: {trips(rows)}")
        print(f"memory {memory():.1f} GiB, job running: {loaded()}")
    else:
        while True:
            running, bad = loaded(), []
            for p in (JOB / "logs").glob("v3_halflr_*.log"):
                if re.search(r"Traceback|\w+Error:|INVALID", p.read_text(errors="replace")): bad.append(f"ERROR in {p.name}")
            for p in logs():
                if (t := trips(curve(p)[0])) and not (JOB / "run/runs/jackdaw_1.3.0" / p.stem / "STOPPED").exists(): bad.append(f"STOP RULE {p.stem}: {t}")
                if running and not done(p) and time.time() - p.stat().st_mtime > 600: bad.append(f"SILENT for 10 min: {p.name}")
            if (m := memory()) > 14: bad.append(f"MEMORY {m:.1f} GiB")
            if "AC Power" not in subprocess.run(["pmset", "-g", "batt"], capture_output=True, text=True).stdout: bad.append("ON BATTERY")
            if (g := shutil.disk_usage(JOB).free / 2**30) < 30: bad.append(f"DISK {g:.0f} GiB free")
            if not running: bad.append("JOB ENDED")
            if bad: print("\n".join(bad), (JOB / "launch_log.tsv").read_text().splitlines()[-1], sep="\n", flush=True); break
            time.sleep(30)
