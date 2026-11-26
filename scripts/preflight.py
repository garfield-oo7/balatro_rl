"""Read-only pre-launch check for a training or evaluation job (ops audit, owner 26 Nov 2026).

Usage:  python3 scripts/preflight.py EXPECT.json

EXPECT.json is one small JSON object frozen with the plan. Every key is required except `resume` and `mac_power`, so
leaving a check out is a bad expectation file, not a pass; a stage with no models or notes writes an empty list.
Relative paths resolve against `job`; `python` must be absolute.
  job: the job copy. kind: "training" or "evaluation".
  python: the launch interpreter; its engine_provenance() runs in the job copy. engine_wheel_sha256: the wheel sha256
    that provenance must report. packages: {distribution: version} the interpreter must have, at least python (the
    interpreter version), torch, numpy, stable-baselines3, sb3-contrib and gymnasium, as the plan pins them. Evaluation also needs a venv folder named py-rust023 and official True.
  host or host_from: a host, bare "Mac.lan" or prefixed "mac:Mac.lan", or a record file with a "host" key; equals
    gethostname(). After a drift, the fresh write-once record is named in host_from by a logged amendment.
  pins: {path: sha256}; every model must have a pin, and the native module goes here too.
  models: each needs a readable JSON manifest.json in its run folder (the parent of ckpt/).
  notes: relative paths inside the job copy that must exist there.
  workers: at most the physical cores. out, min_free_gb: the output must be absent (a fresh run; trainers and panels
    create it themselves), or, with resume naming the launcher's receipt in it (manifest.json, binding.json), hold
    that receipt; the launcher still compares the identity. Free GB on its filesystem.
  mac_power (required on macOS): "ac" (`pmset -g batt` says Now drawing from 'AC Power') or "owner:<log row ts>",
    the owner's battery permission for this launch.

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
PROVENANCE = ("import json,sys,platform,importlib.metadata as md; sys.path.insert(0,'scripts'); "
              "import balatro_wrappers as b\n"
              "def v(n):\n try: return platform.python_version() if n == 'python' else md.version(n)\n"
              " except md.PackageNotFoundError: return None\n"
              "print(json.dumps(dict(b.engine_provenance(), packages={n: v(n) for n in sys.argv[1:]})))")
KEYS = {"job": str, "kind": str, "python": str, "engine_wheel_sha256": str, "host": str, "host_from": str,
        "pins": dict, "models": list, "notes": list, "workers": int, "out": str, "min_free_gb": (int, float),
        "packages": dict, "resume": str, "mac_power": str}
PACKAGES = {"python", "torch", "numpy", "stable-baselines3", "sb3-contrib", "gymnasium"}
REQUIRED = {"job", "kind", "python", "engine_wheel_sha256", "packages", "pins", "models", "notes", "workers", "out",
            "min_free_gb"}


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


def _provenance(python: str, job: Path, names=()) -> dict:
    """engine_provenance() and the named package versions as the target interpreter sees them from the job copy (-B:
    no bytecode written)."""
    r = subprocess.run([python, "-B", "-c", PROVENANCE, *names], cwd=str(job), stdout=subprocess.PIPE,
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
    py, ev = e["python"], e["kind"] == "evaluation"
    if not os.path.isabs(py) or not os.access(py, os.X_OK):
        return "", ["{}: expected an absolute path to an executable interpreter, found none".format(py)]
    venv = Path(py).parent.parent.name          # never resolve(): a venv's bin/python links to the base Python
    bad = [] if not ev or venv == OFFICIAL_VENV else [
        "{}: expected the official venv {} for evaluation, found {}".format(py, OFFICIAL_VENV, venv)]
    try:
        prov = env.provenance(py, job, sorted(e["packages"]))
    except Exception as x:                    # an ImportError here is itself the wrong-interpreter case
        return "", bad + ["{}: expected engine_provenance() from {}, found {}: {}".format(py, job, type(x).__name__, x)]
    if prov.get("wheel_sha256") != e["engine_wheel_sha256"]:
        bad.append("{}: expected engine wheel sha256 {}, found {} (wheel {})".format(
            py, e["engine_wheel_sha256"], prov.get("wheel_sha256"), prov.get("wheel")))
    got = prov.get("packages") or {}
    bad += ["{}: expected {} {}, found {}".format(py, n, want, got.get(n))
            for n, want in sorted(e["packages"].items()) if got.get(n) != want]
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
    bad, pinned = [], {rel(job, p) for p in e["pins"]}
    for m in e["models"]:
        p = rel(job, m)
        run = p.parent.parent if p.parent.name == "ckpt" else p.parent
        mf = run / "manifest.json"
        if not p.is_file():
            bad.append("{}: expected the model, found no file".format(p))
            continue
        if p not in pinned:
            bad.append("{}: expected a sha256 pin for the model in pins, found none".format(p))
        try:
            ok = isinstance(json.loads(mf.read_text()), dict)
        except (OSError, ValueError):
            ok = False
        if not ok:
            bad.append("{}: expected a readable JSON training manifest {}, found {}".format(
                p, mf, "an unreadable file" if mf.exists() else "none"))
    return "{} models pinned, with training manifests".format(len(e["models"])), bad


def check_notes(e, job, env):
    outside = [n for n in e["notes"] if os.path.isabs(n) or ".." in Path(n).parts]
    bad = ["{}: expected a note inside the job copy, found a path outside it".format(n) for n in outside] + [
        "{}: expected the note in the job copy, found none".format(job / n)
        for n in e["notes"] if n not in outside and not (job / n).is_file()]
    return "{} notes present".format(len(e["notes"])), bad


def check_workers(e, job, env):
    n, cores = e["workers"], env.cores()
    ok = 1 <= n <= cores
    return "{} workers on {} physical cores".format(n, cores), [] if ok else [
        "workers: expected 1 to {} (physical cores), found {}".format(cores, n)]


def check_out(e, job, env):
    out, bad = rel(job, e["out"]), []
    if "resume" in e:
        if not (out / e["resume"]).is_file():
            bad.append("{}: expected a resume folder holding its receipt {}, found {}".format(
                out, e["resume"], "a folder without it" if out.is_dir() else "none"))
    elif os.path.lexists(str(out)):
        bad.append("{}: expected a fresh output (absent), found {}".format(out, "a folder" if out.is_dir() else "a file"))
    p = out
    while not p.exists() and p.parent != p:   # the output folder may not exist yet; never create it
        p = p.parent
    free, need = env.free_gb(p), e["min_free_gb"]
    if free < need:
        bad.append("{}: expected at least {} GB free, found {:.1f} GB".format(p, need, free))
    return "{} {}, {:.1f} GB free".format(out, "resume from " + e["resume"] if "resume" in e else "fresh", free), bad


def check_mac_power(e, job, env):
    text, want = env.pmset(), e.get("mac_power")
    line = next((ln.strip() for ln in text.splitlines() if "drawing from" in ln), (text.strip() + "\n").split("\n")[0])
    if want is None:
        return line, ['mac_power: expected "ac" or "owner:<log row ts>" in the expectation file, found none']
    if want.startswith("owner:"):
        return "{} (battery allowed by the owner, {})".format(line, want), []
    return line, [] if AC in text else ["pmset -g batt: expected {}, found {}".format(AC, line)]


CHECKS = [  # (name, runs when, check)
    ("job", lambda e, env: True, check_job),
    ("python", lambda e, env: True, check_python),
    ("host", lambda e, env: True, check_host),
    ("pins", lambda e, env: True, check_pins),
    ("models", lambda e, env: True, check_models),
    ("notes", lambda e, env: True, check_notes),
    ("workers", lambda e, env: True, check_workers),
    ("out", lambda e, env: True, check_out),
    ("mac_power", lambda e, env: env.system() == "Darwin", check_mac_power),
]


def load(path: str) -> dict:
    """The expectation file, or ValueError: unknown keys and wrong types refuse, so a typo never skips a check."""
    e = json.loads(Path(path).read_text())
    if not isinstance(e, dict):
        raise ValueError("expected a JSON object")
    missing = sorted(REQUIRED - set(e)) + ([] if "host" in e or "host_from" in e else ["host or host_from"])
    if missing:
        raise ValueError("missing keys {}: every check is required (an empty list where nothing applies)".format(missing))
    for k, v in e.items():
        t = KEYS.get(k)
        if t is None:
            raise ValueError("unknown key {!r}".format(k))
        if not isinstance(v, t) or (isinstance(v, bool) and t is not bool):
            raise ValueError("{} must be {}, found {!r}".format(k, t, v))
    if not all(isinstance(x, str) for k in ("models", "notes") for x in e.get(k, [])) or \
            not all(isinstance(x, str) for k in ("pins", "packages") for x in e.get(k, {}).values()):
        raise ValueError("models, notes, pins and packages values must be strings")
    if not PACKAGES <= set(e["packages"]):
        raise ValueError("packages must pin {}, missing {}".format(sorted(PACKAGES), sorted(PACKAGES - set(e["packages"]))))
    if e["kind"] not in ("training", "evaluation"):
        raise ValueError("kind must be training or evaluation, found {!r}".format(e["kind"]))
    if "mac_power" in e and e["mac_power"] != "ac" and not e["mac_power"].startswith("owner:"):
        raise ValueError('mac_power must be "ac" or "owner:<log row ts>", found {!r}'.format(e["mac_power"]))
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
