"""Read-only pre-launch check for a training or evaluation job (ops audit, owner 26 Nov 2026).

Usage:  python3 scripts/preflight.py EXPECT.json

EXPECT.json is one small JSON object frozen with the plan. Only `job` is required; every other check runs only when
its key is present (`mac_power` defaults to true on macOS). Relative paths resolve against `job`; a relative `job`
resolves against the current folder; `python` must be absolute.
  job (the job copy); python (the launch interpreter, whose engine_provenance() runs in the job copy); evaluation
  (true: python sits in a venv folder named py-rust023, reports official True, and must be given); host or host_from
  (a host, bare "Mac.lan" or prefixed "mac:Mac.lan", or a record file with a "host" key; equals gethostname());
  pins ({path: sha256}: models, the native module); models (each with manifest.json in its run folder, the parent
  of ckpt/); notes (present in the job copy); workers (at most the physical cores); out, min_free_gb (free GB on the
  output's filesystem); mac_power (`pmset -g batt` says Now drawing from 'AC Power').

Prints `PASS <check>: ...` or `FAIL <check>: <path>: expected <x>, found <y>`, then one summary line for the campaign
log launch row. Exit 0 when all pass, 1 when any fails, 2 for a bad expectation file. It writes nothing.

Incidents it covers:
  Round 31, 23 Nov: the Mac test copy's model came from a folder without manifest.json (`models`).
  Round 32, 24 Nov: the Mac identity copy had no manifest.json, and the capture copy lacked amendment_A1.md (`notes`).
  shop26 C1, 24 Nov: an evaluation ran on a training venv whose jackdaw is a local build (`python`).
  Round 32, 25 Nov: the Mac's hostname became Mac.lan while the receipt said Agamjyots-MacBook-Pro.local (`host`).
It does not replace the one smoke of the real job per pass (notes/minimum_tests.md).
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import shutil
import socket
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

OFFICIAL_VENV = "py-rust023"
AC = "Now drawing from 'AC Power'"
PROVENANCE = ("import json,sys; sys.path.insert(0,'scripts'); import balatro_wrappers as b; "
              "print(json.dumps(b.engine_provenance()))")
KEYS = {"job": str, "python": str, "evaluation": bool, "host": str, "host_from": str, "pins": dict, "models": list,
        "notes": list, "workers": int, "out": str, "min_free_gb": (int, float), "mac_power": bool}


def _pmset() -> str:
    try:
        return subprocess.run(["pmset", "-g", "batt"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              universal_newlines=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError) as x:
        return "pmset failed: {}".format(x)


def _physical_cores() -> int:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import machine
    return machine.physical_cores()


def _provenance(python: str, job: Path) -> dict:
    """engine_provenance() as the target interpreter sees it from the job copy (-B: no bytecode written)."""
    r = subprocess.run([python, "-B", "-c", PROVENANCE], cwd=str(job), stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, universal_newlines=True, timeout=180)
    lines = r.stdout.strip().splitlines()
    if r.returncode != 0 or not lines:
        raise RuntimeError("exit {}: {}".format(r.returncode, (r.stderr.strip().splitlines() or [""])[-1]))
    return json.loads(lines[-1])


@dataclass
class Env:
    """The side-effect inputs, injectable for tests."""
    hostname: Callable[[], str] = socket.gethostname
    system: Callable[[], str] = platform.system
    pmset: Callable[[], str] = _pmset
    cores: Callable[[], int] = _physical_cores
    free_gb: Callable[[Path], float] = lambda path: shutil.disk_usage(str(path)).free / 1e9
    provenance: Callable[[str, Path], dict] = _provenance


def rel(job: Path, p: str) -> Path:
    return Path(p) if os.path.isabs(p) else job / p


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(str(p), "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def check_job(e, job, env):
    return str(job), ([] if job.is_dir() else ["{}: expected the job copy, found no folder".format(job)])


def check_python(e, job, env):
    py, ev = e["python"], e.get("evaluation", False)
    if not os.path.isabs(py) or not os.access(py, os.X_OK):
        return "", ["{}: expected an absolute path to an executable interpreter, found none".format(py)]
    venv = Path(py).parent.parent.name          # never resolve(): a venv's bin/python links to the base Python
    bad = [] if not ev or venv == OFFICIAL_VENV else [
        "{}: expected the official venv {} for evaluation, found {}".format(py, OFFICIAL_VENV, venv)]
    try:
        prov = env.provenance(py, job)
    except Exception as x:                    # an ImportError here is itself the wrong-interpreter case
        return "", bad + ["{}: expected engine_provenance() from {}, found {}: {}".format(py, job, type(x).__name__, x)]
    if ev and prov.get("official") is not True:
        bad.append("{}: expected engine_provenance() official True for evaluation, found {!r} (wheel {})".format(
            py, prov.get("official"), prov.get("wheel")))
    return "{} wheel {} official {}".format(py, prov.get("wheel"), prov.get("official")), bad


def check_host(e, job, env):
    now, wants, bad = env.hostname(), [], []
    if "host" in e:
        wants.append(("the expectation file", e["host"]))
    if "host_from" in e:
        p = rel(job, e["host_from"])
        try:
            wants.append((str(p), json.loads(p.read_text())["host"]))
        except (OSError, ValueError, KeyError, TypeError) as x:
            bad.append("{}: expected a JSON record with a host key, found {}".format(p, type(x).__name__))
    for src, want in wants:
        if str(want).split(":", 1)[-1] != now:
            bad.append("{}: expected host {!r}, found {} (hostname drift: write a fresh write-once record under {}; "
                       "never bypass the check or rename the system)".format(src, want, now, now))
    return "{} matches {}".format(now, ", ".join(repr(w) for _, w in wants)), bad


def check_pins(e, job, env):
    bad = []
    for p, want in sorted(e["pins"].items()):
        path = rel(job, p)
        found = sha256(path) if path.is_file() else "no file"
        if found != want:
            bad.append("{}: expected sha256 {}, found {}".format(path, want, found))
    return "{} files match".format(len(e["pins"])), bad


def check_models(e, job, env):
    bad = []
    for m in e["models"]:
        p = rel(job, m)
        run = p.parent.parent if p.parent.name == "ckpt" else p.parent
        if not p.is_file():
            bad.append("{}: expected the model, found no file".format(p))
        elif not (run / "manifest.json").is_file():
            bad.append("{}: expected training manifest {}, found none".format(p, run / "manifest.json"))
    return "{} models with training manifests".format(len(e["models"])), bad


def check_notes(e, job, env):
    bad = ["{}: expected the note in the job copy, found none".format(rel(job, n))
           for n in e["notes"] if not rel(job, n).is_file()]
    return "{} notes present".format(len(e["notes"])), bad


def check_workers(e, job, env):
    n, cores = e["workers"], env.cores()
    ok = 1 <= n <= cores
    return "{} workers on {} physical cores".format(n, cores), [] if ok else [
        "workers: expected 1 to {} (physical cores), found {}".format(cores, n)]


def check_disk(e, job, env):
    p = rel(job, e.get("out", "."))
    while not p.exists() and p.parent != p:   # the output folder may not exist yet; never create it
        p = p.parent
    free, need = env.free_gb(p), e.get("min_free_gb", 0)
    return "{:.1f} GB free at {}".format(free, p), [] if free >= need else [
        "{}: expected at least {} GB free, found {:.1f} GB".format(p, need, free)]


def check_mac_power(e, job, env):
    text = env.pmset()
    line = next((ln.strip() for ln in text.splitlines() if "drawing from" in ln), (text.strip() + "\n").split("\n")[0])
    return line, [] if AC in text else ["pmset -g batt: expected {}, found {}".format(AC, line)]


CHECKS = [  # (name, runs when, check)
    ("job", lambda e, env: True, check_job),
    ("python", lambda e, env: "python" in e, check_python),
    ("host", lambda e, env: "host" in e or "host_from" in e, check_host),
    ("pins", lambda e, env: "pins" in e, check_pins),
    ("models", lambda e, env: "models" in e, check_models),
    ("notes", lambda e, env: "notes" in e, check_notes),
    ("workers", lambda e, env: "workers" in e, check_workers),
    ("disk", lambda e, env: "out" in e or "min_free_gb" in e, check_disk),
    ("mac_power", lambda e, env: e.get("mac_power", env.system() == "Darwin"), check_mac_power),
]


def load(path: str) -> dict:
    """The expectation file, or ValueError: unknown keys and wrong types refuse, so a typo never skips a check."""
    e = json.loads(Path(path).read_text())
    if not isinstance(e, dict) or "job" not in e:
        raise ValueError("expected a JSON object with a job key")
    for k, v in e.items():
        t = KEYS.get(k)
        if t is None:
            raise ValueError("unknown key {!r}".format(k))
        if not isinstance(v, t) or (isinstance(v, bool) and t is not bool):
            raise ValueError("{} must be {}, found {!r}".format(k, t, v))
    if not all(isinstance(x, str) for k in ("models", "notes") for x in e.get(k, [])) or \
            not all(isinstance(x, str) for x in e.get("pins", {}).values()):
        raise ValueError("models, notes and pins values must be strings")
    if e.get("evaluation") and "python" not in e:
        raise ValueError("evaluation needs python: the interpreter check is what catches a non-official engine")
    return e


def main(argv=None, env: Env | None = None) -> int:
    env, args = env or Env(), sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("usage: preflight.py EXPECT.json")
        return 2
    try:
        e = load(args[0])
    except (OSError, ValueError) as x:
        print("BAD expectation file {}: {}".format(args[0], x))
        return 2
    job, ran, failed, power = Path(e["job"]).absolute(), [], [], ""
    for name, applies, check in CHECKS:
        if not applies(e, env):
            continue
        detail, bad = check(e, job, env)
        ran.append(name)
        failed += [name] if bad else []
        power = detail if name == "mac_power" else power
        for line in bad or [detail]:
            print("{} {}: {}".format("FAIL" if bad else "PASS", name, line))
    print("preflight {} {}/{} ({}) expect={} host={}{}".format(
        "FAIL" if failed else "PASS", len(ran) - len(failed), len(ran), " ".join(failed or ran), args[0],
        env.hostname(), " power=" + power if power else "").replace("\t", " "))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.dont_write_bytecode = True            # importing machine.py must not leave scripts/__pycache__ behind
    sys.exit(main())
