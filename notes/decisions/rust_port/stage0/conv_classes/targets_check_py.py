"""PROTOTYPE (42404f6 venv, 1 core, writes nothing): the round-targets mapping without the tape.
For every round_eval state of the walks, replay the tape to it, run 42404f6's own reset_round_targets
(round_lifecycle.py:177) on a deep copy, convert the copy, and compare its idol/mail/ancient/castle cards and
their streams with conv(state after the CashOut). Equal everywhere = the converter can apply this at round_eval.
Usage: ~/.cache/jdvenvs/py-42404f6/bin/python -I targets_check_py.py [first_seed last_seed]"""
import copy, dataclasses, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, ".."), os.path.join(HERE, "..", "upstream_0ca1802")]
import convert, canon
from jackdaw.env import BalatroGymnasiumEnv, DirectAdapter
from jackdaw.engine import actions as A
from jackdaw.engine.game import step as py_step
from jackdaw.engine.round_lifecycle import reset_round_targets

STREAM = re.compile(r"^(idol|mail|anc|cas)\d+$")
def act(tape):
    cls = getattr(A, tape[0])
    return cls(*[tuple(v) if isinstance(v, list) else v for v in tape[1:]])
def part(snap):
    return ({k: snap["current_round"][k] for k in ("idol_card", "mail_card", "ancient_card", "castle_card")},
            {k: v for k, v in snap["rng"]["streams"].items() if STREAM.fullmatch(k)})

lo, hi = (int(sys.argv[1]), int(sys.argv[2])) if len(sys.argv) > 2 else (700101, 700143)
n = ok = 0
for seed in range(lo, hi + 1):
    rows = [json.loads(l) for l in open(f"/tmp/jru/wb/w{seed}.jsonl")]
    env = BalatroGymnasiumEnv(adapter_factory=DirectAdapter); env.reset(seed=seed)
    gs = env._inner._adapter._gs
    for i, r in enumerate(rows[:-1]):
        if r["snap"]["phase"] == "round_eval" and r["action"][0] == "CashOut":
            cp = copy.deepcopy(gs)
            reset_round_targets(cp["rng"], cp["round_resets"]["ante"], cp)
            mine = part(canon.to_json_compatible(convert.py_state_to_snapshot(cp)))
            want = part(rows[i + 1]["snap"])
            n += 1; ok += mine == want
            if mine != want: print("differs", seed, r["t"], mine, want)
        gs = py_step(gs, act(r["action"]))
print(f"[py 42404f6] reset_round_targets on a copy of the round_eval state = conv(after CashOut): {ok}/{n}")
