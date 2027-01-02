"""Watch the two back-to-back runs: python3 watch.py JOB_DIR [--once]. Reads only and never stops a process.

Exits at the first thing that needs a person: a copy trips the stop rule (prereg.md), a log shows an error, memory passes 14 GiB,
battery power, little disk, a silent log, or the job ends. The stop rule is the half-rate run's, unchanged.
"""
import importlib.util
import pathlib
import re
import shutil
import subprocess
import sys
import time

spec = importlib.util.spec_from_file_location("half_lr_watch", pathlib.Path(__file__).resolve().parents[1] / "half_lr/watch.py")
w = importlib.util.module_from_spec(spec)
spec.loader.exec_module(w)
w.LABEL = "balatro.v3nexttwo.supervisor"


if __name__ == "__main__":
    w.JOB = job = pathlib.Path(sys.argv[1])
    while True:
        running, bad = w.loaded(), []
        for log in sorted((job / "logs").glob("v3_gamma99*_s??.log")):
            rows, _lr = w.curve(log)
            if "--once" in sys.argv and rows:
                last = [x for s, x in rows if s > rows[-1][0] - 5 * w.M]
                print(f"{log.stem}\t{rows[-1][0] / w.M:.1f}M\twin {sum(last) / len(last):.1%} over last 5M\tstop rule: {w.trips(rows)}")
            if w.has(log, "final.zip") or w.has(log, "STOPPED"): continue
            now = w.parts(log)[-1]
            if re.search(r"Traceback|\w+Error:", now.read_text(errors="replace")): bad.append(f"ERROR in {now.name}")
            if t := w.trips(rows): bad.append(f"STOP RULE {log.stem}: {t}")
            if running and time.time() - now.stat().st_mtime > 600: bad.append(f"SILENT for 10 min: {now.name}")
        if (m := w.memory()) > 14: bad.append(f"MEMORY {m:.1f} GiB")
        if "AC Power" not in subprocess.run(["pmset", "-g", "batt"], capture_output=True, text=True).stdout: bad.append("ON BATTERY")
        if (g := shutil.disk_usage(job).free / 2**30) < 30: bad.append(f"DISK {g:.0f} GiB free")
        if not running: bad.append("JOB ENDED")
        if "--once" in sys.argv: print(f"memory {m:.1f} GiB, job running: {running}"); break
        if bad: print("\n".join(bad), (job / "launch_log.tsv").read_text().splitlines()[-1], sep="\n", flush=True); break
        time.sleep(30)
