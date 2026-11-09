"""Run a script with the score API oracle tap installed. Usage: python -I tap_run.py TAP.jsonl SCRIPT [ARGS...]"""
import runpy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scorer_tap  # noqa: E402

scorer_tap.install(sys.argv[1])
script = sys.argv[2]
sys.argv = [script, *sys.argv[3:]]
runpy.run_path(script, run_name="__main__")
