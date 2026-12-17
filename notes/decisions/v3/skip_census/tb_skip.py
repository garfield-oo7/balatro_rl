from tensorboard.backend.event_processing.event_accumulator import EventAccumulator
import glob
NAN = float("nan")
for k in (1, 2, 3):
    vals = {}
    for f in sorted(glob.glob(f"runs/jackdaw_0.2.3/v3_0_s{k}/tb/*/events*")):
        ea = EventAccumulator(f, size_guidance={"scalars": 0}); ea.Reload()
        for tag in ("actions/SkipBlind", "actions/SelectBlind", "balatro/mean_rounds_beaten", "balatro/win_rate"):
            if tag in ea.Tags()["scalars"]:
                for e in ea.Scalars(tag):
                    vals.setdefault(tag, {})[e.step] = e.value
    sk, se = vals.get("actions/SkipBlind", {}), vals.get("actions/SelectBlind", {})
    wr, bl = vals.get("balatro/win_rate", {}), vals.get("balatro/mean_rounds_beaten", {})
    print(f"s{k}")
    for target in (0.1e6, 0.5e6, 1e6, 2e6, 4e6, 8e6, 12e6, 16e6, 20e6, 25e6, 29.9e6):
        if not sk:
            break
        st = min(sk, key=lambda s: abs(s - target))
        s, b = sk[st], se.get(st, 0)
        share = s / (s + b) if s + b else 0
        print(f"  {st/1e6:5.1f}M  skip share of blind choices {share:.2f}  blinds {bl.get(st, NAN):.1f}  win {wr.get(st, NAN):.3f}")
