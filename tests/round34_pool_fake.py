"""A stand-in for round33_run.play_chunk in the Round 34 pool tests (no engine): after a pause it appends each of the
chunk's games to its checkpoint file from a stash of lines, so the real pool, sampler and line watch run around it.
Imported by reference in the spawned workers (tests/ is on the path they inherit)."""
import json
import os
import time
from pathlib import Path


def play_chunk(args: tuple) -> tuple[dict, float, int]:
    job, ckpt, tag, _ = args
    stash = json.loads(Path(os.environ["R34_FAKE_STASH"]).read_text())
    t0 = time.perf_counter()
    time.sleep(float(os.environ.get("R34_FAKE_SLEEP", "0.5")))
    with open(Path(ckpt) / f"{job[0]}_{job[1]}{tag}.jsonl", "a") as f:
        for d in job[3]:
            f.write(stash[f"{job[0]} {d}"])
    rows = [{"seed": d} for d in job[3]]
    return {"agent": job[0], "arm": job[1], "identity": {}, "rows": rows, "seconds": 0.0}, time.perf_counter() - t0, \
        len(job[3])


def run_job(job, ckpt, tag, _chunks=False) -> dict:
    """rust_shop_panel.run_job's stand-in: the chunk's games appended from the stash at once (no pause)."""
    stash = json.loads(Path(os.environ["R34_FAKE_STASH"]).read_text())
    with open(Path(ckpt) / f"{job[0]}_{job[1]}{tag}.jsonl", "a") as f:
        for d in job[3]:
            f.write(stash[f"{job[0]} {d}"])
    return {"agent": job[0], "arm": job[1], "identity": {}, "rows": [{"seed": d} for d in job[3]], "seconds": 0.0}


def play_chunk_real(args: tuple) -> tuple[dict, float, int]:
    """The real round33_run.play_chunk (its stop flag and its check) around the stand-in run_job."""
    import rust_shop_panel
    import round33_run
    rust_shop_panel.run_job = run_job
    return round33_run.play_chunk(args)
