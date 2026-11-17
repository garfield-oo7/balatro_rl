import re, sys, statistics as st
def blocks(path):
    cur = {}
    for line in open(path, errors="replace"):
        m = re.match(r"\|\s+(\w+)\s+\|\s+([-\d.e+]+)\s+\|", line)
        if m: cur[m.group(1)] = float(m.group(2))
        elif line.startswith("---") and cur:
            yield cur; cur = {}
    if cur: yield cur
for path in sys.argv[1:]:
    bs = [b for b in blocks(path) if "total_timesteps" in b]
    up = [b for b in bs if "explained_variance" in b]
    ep = [b for b in bs if "mean_rounds_beaten" in b]
    def m(xs, k): xs = [x[k] for x in xs if k in x]; return f"{st.mean(xs):.3f}" if xs else "-"
    n = len(up); a, z = up[: max(1, n // 5)], up[-max(1, n // 5):]
    print(f"{path.split('/')[-1]:<24} updates {n:>4}  EV first/last fifth {m(a,'explained_variance')} / {m(z,'explained_variance')}"
          f"  entropy {m(a,'entropy_loss')} / {m(z,'entropy_loss')}  kl {m(a,'approx_kl')} / {m(z,'approx_kl')}"
          f"  clip {m(a,'clip_fraction')} / {m(z,'clip_fraction')}  steps {int(bs[0]['total_timesteps'])}-{int(bs[-1]['total_timesteps'])}"
          f"  train rounds_beaten first/last fifth {m(ep[:max(1,len(ep)//5)],'mean_rounds_beaten')} / {m(ep[-max(1,len(ep)//5):],'mean_rounds_beaten')}"
          f"  truncations {int(sum(b.get('truncations',0) for b in ep))} dead_ends {int(sum(b.get('dead_ends',0) for b in ep))}")
