"""Watch the copier-facts test: python3 watch.py JOB_DIR [--once]. Reads only and never stops a process.

Exits at the first thing that needs a person: a copy's training win rate over its latest 5M steps falls below 30% (prereg.md,
"Stop rules"), a log shows an error, memory passes 14 GiB, battery power, little disk, a silent log, or the job ends.
"""
import pathlib
import re
import shutil
import subprocess
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "half_lr"))
import watch as w  # noqa: E402

w.LABEL = "balatro.v3cf.supervisor"
FLOOR, FIRST = .30, 205_000_000


def last5(log):
    rows, _lr = w.curve(log)
    v = [x for s, x in rows if s > rows[-1][0] - 5 * w.M]
    return (rows[-1][0], sum(v) / len(v)) if v else (0, None)


if __name__ == "__main__":
    w.JOB = job = pathlib.Path(sys.argv[1])
    while True:
        running, bad = w.loaded(), []
        for log in sorted((job / "logs").glob("v3_cf250_s?.log")):
            step, win = last5(log)
            if "--once" in sys.argv: print(f"{log.stem}\t{step / w.M:.1f}M\twin {win or 0:.1%} over last 5M")
            if w.has(log, "final.zip") or w.has(log, "STOPPED"): continue
            now = w.parts(log)[-1]
            if re.search(r"Traceback|\w+Error:", now.read_text(errors="replace")): bad.append(f"ERROR in {now.name}")
            if step >= FIRST and win < FLOOR: bad.append(f"STOP RULE {log.stem}: {win:.1%} at {step / w.M:.0f}M")
            if running and time.time() - now.stat().st_mtime > 600: bad.append(f"SILENT for 10 min: {now.name}")
        if (m := w.memory()) > 14: bad.append(f"MEMORY {m:.1f} GiB")
        if "AC Power" not in subprocess.run(["pmset", "-g", "batt"], capture_output=True, text=True).stdout: bad.append("ON BATTERY")
        if (g := shutil.disk_usage(job).free / 2**30) < 30: bad.append(f"DISK {g:.0f} GiB free")
        if not running: bad.append("JOB ENDED")
        if "--once" in sys.argv: print(f"memory {m:.1f} GiB, job running: {running}"); break
        if bad: print("\n".join(bad), (job / "launch_log.tsv").read_text().splitlines()[-1], sep="\n", flush=True); break
        time.sleep(30)
