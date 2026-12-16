"""Measure how many flat move entries arms M (MoveHand) and J (MoveJoker) would add per decision, by phase,
against today's legal entries on A2's env (obs v3, 2304 actions, native route, A2 manifest flags).

Read-only probe: plays random-legal (policy 'random') or a survival-biased scripted policy (policy 'greedy': best
honest-menu PlayHand, buy/pick when legal) on a few game seeds outside 1100000-1100999. One process, one thread.

Run from the A2 job's scripts dir so the job's native module and v3 shapes are used:
  cd ~/personal_projects/balatro_rl/jobs/v3a2/run/scripts && \
  RAYON_NUM_THREADS=1 OMP_NUM_THREADS=1 ~/personal_projects/balatro_rl/.venvs/py-v3a2/bin/python <this file> [decisions_per_policy]
"""
import collections, json, sys, time
import os
import numpy as np
sys.path.insert(0, os.getcwd())
from native_env import make_native_env

N = int(sys.argv[1]) if len(sys.argv) > 1 else 3000
SEEDS = list(range(4242001, 4262001))          # game seeds, outside the 1100000-1100999 reserve
PH, DIS, BUY, SJ, SC, USE, PICK, SWJ, SWH, SORT, BUYUSE = 0, 1, 8, 9, 10, 11, 14, (15, 16), (17, 18), (19, 20), 22


def make():   # A2 manifest args: honest_menu, discard_menu, actions 2304, max_steps 1000, shop_actions, obs v3,
    return make_native_env(seed_prefix="PROBE", honest_menu=True, discard_menu=True, actions=2304, max_steps=1000,
                           shop_actions=True, obs_version="v3", reward_mode="v3", shop_visit_cap=30)


def choose(policy, rng, legal, types, obs):
    if policy == "random":
        return rng.choice(legal)
    plays = [a for a in legal if types[a] == PH]
    if plays:   # best honest-menu play, else random discard sometimes
        best = max(plays, key=lambda a: obs["menu"][a])
        return best if rng.random() < 0.8 else rng.choice(legal)
    want = [a for a in legal if types[a] in (BUY, PICK, 13, BUYUSE, USE)]
    if want and rng.random() < 0.6:
        return rng.choice(want)
    nonsell = [a for a in legal if types[a] not in (SJ, SC)]
    return rng.choice(nonsell or legal)


def run(policy, n_dec):
    env = make(); nat = env.native; rng = np.random.default_rng(7)
    rows = []; si = 0
    obs, _ = env.reset(seed=SEEDS[si]); games = 1; antes = []
    while len(rows) < n_dec:
        m = env.action_masks(); legal = np.flatnonzero(m)
        tt = nat.table_tuples()   # (type, entity, cards) per table index; table index == action index
        types = {a: tt[a][0] for a in legal}
        s = json.loads(nat.snapshot())
        phase = s["phase"]; kind = (s.get("pack") or {}).get("kind")
        hand = len(s["areas"]["hand"]); jok = len(s["areas"]["jokers"])
        tc = collections.Counter(types.values())
        tall = collections.Counter(e[0] for e in tt)          # whole table, legal or masked
        key = phase if phase != "pack_opening" else f"pack:{kind}"
        hc = min(hand, 8)   # v3 table/obs address 8 hand rows (entity_counts cap)
        m8 = hc * (hc - 1) if (phase == "selecting_hand" or kind in ("Arcana", "Spectral")) else 0
        m_add = hand * (hand - 1) if (phase == "selecting_hand" or kind in ("Arcana", "Spectral")) else 0
        j_add = jok * (jok - 1)
        rows.append(dict(key=key, legal=len(legal), m8=m8, ndis=tc[DIS], hand=hand, jok=jok, m=m_add, j=j_add,
                         swj=sum(tc[t] for t in SWJ), swh=sum(tc[t] for t in SWH), sort=sum(tc[t] for t in SORT),
                         tswap=sum(tall[t] for t in SWJ + SWH + SORT), table=len(tt),
                         nuse=tc[USE], npick=tc[PICK],
                         ante=s["round_resets"].get("ante"), shop_items=len(s["areas"]["shop_jokers"])))
        a = choose(policy, rng, legal, types, obs)
        obs, r, te, tr, info = env.step(int(a))
        if te or tr:
            antes.append(rows[-1]["ante"]); si += 1; games += 1
            obs, _ = env.reset(seed=SEEDS[si % len(SEEDS)])
    return rows, games, antes


def q(x, p):
    return float(np.percentile(x, p)) if len(x) else float("nan")


def report(policy, rows, games, antes):
    print(f"\n== policy={policy}: {len(rows)} decisions, {games} games started (distinct deals {min(games, len(SEEDS))}), final antes {collections.Counter(antes)}")
    by = collections.defaultdict(list)
    for r in rows: by[r["key"]].append(r)
    hdr = ("phase", "n", "legal med", "legal p90", "hand med/max", "jok med/max", "M add (8-cap) med/p90", "J add med/p90",
           "M/(L+M) med/p90", "J/(L+J) med/p90", "M and J together med", "swap/sort legal med", "swap/sort in table (masked) med", "table med")
    print(" | ".join(hdr))
    for k in sorted(by, key=lambda k: -len(by[k])):
        R = by[k]; L = np.array([r["legal"] for r in R]); H = np.array([r["hand"] for r in R])
        J = np.array([r["jok"] for r in R]); Ma = np.array([r["m"] for r in R]); Ja = np.array([r["j"] for r in R])
        M8 = np.array([r["m8"] for r in R]); ms = M8 / (L + M8); js = Ja / (L + Ja); mj = (M8 + Ja) / (L + M8 + Ja)
        print(f"{k} | {len(R)} | {q(L,50):.0f} | {q(L,90):.0f} | {q(H,50):.0f}/{H.max()} | {q(J,50):.0f}/{J.max()} | "
              f"{q(M8,50):.0f}/{q(M8,90):.0f} | {q(Ja,50):.0f}/{q(Ja,90):.0f} | {q(ms,50):.2f}/{q(ms,90):.2f} | "
              f"{q(js,50):.2f}/{q(js,90):.2f} | {q(mj,50):.2f} | "
              f"{q([r['swj']+r['swh']+r['sort'] for r in R],50):.0f} | {q([r['tswap'] for r in R],50):.0f} | {q([r['table'] for r in R],50):.0f}")
    # joker-count conditional view for J: legal set by phase at each joker count
    sh = by.get("selecting_hand", [])
    if sh:
        L1 = [r["legal"] for r in sh if r["ndis"] > 0]; L0 = [r["legal"] for r in sh if r["ndis"] == 0]
        print(f"selecting_hand legal with discards left: n={len(L1)} med {q(L1,50):.0f}; without: n={len(L0)} med {q(L0,50):.0f}; p10 all {q([r['legal'] for r in sh],10):.0f}")
        big = [r for r in sh if r["hand"] > 8]
        print(f"hand > 8 in selecting_hand: {len(big)} of {len(sh)}; uncapped n*(n-1) med {q([r['m'] for r in big],50):.0f} max {max([r['m'] for r in big], default=0)}")
    print("hand > 8 cards:", {k: sum(r["hand"] > 8 for r in by[k]) for k in by if any(r["hand"] > 8 for r in by[k])})
    print("legal entries by type, pack and shop (median count per decision):")
    for k in by:
        if k == "shop" or k.startswith("pack:"):
            print(f"  {k}: PickPackCard med {q([r['npick'] for r in by[k]],50):.0f} p90 {q([r['npick'] for r in by[k]],90):.0f}; legal max {max(r['legal'] for r in by[k])}")
    print("J add / (legal+J add) by joker count k (median legal at that k):")
    for k in sorted(by, key=lambda k: -len(by[k])):
        cells = []
        for kk in sorted({r["jok"] for r in by[k]}):
            L = [r["legal"] for r in by[k] if r["jok"] == kk]
            cells.append(f"k={kk}: n={len(L)} legal~{np.median(L):.0f} J={kk*(kk-1)} share={kk*(kk-1)/(np.median(L)+kk*(kk-1)):.2f}")
        print(f"  {k}: " + "; ".join(cells))


if __name__ == "__main__":
    t0 = time.time()
    for pol in ("random", "greedy"):
        rows, games, antes = run(pol, N)
        report(pol, rows, games, antes)
    print(f"\nwall {time.time()-t0:.1f}s")
