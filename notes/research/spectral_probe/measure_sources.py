"""How often a Red Deck, White Stake run meets a Spectral card (notes/research/spectral_cards.md, section 3).

Plays non-panel seeds with shop01b_s1's hand play and shop C in the shop (scripted_shop arm C, imported, nothing
recorded to data/). At the first look at every shop visit it logs the ante and the booster keys on offer, and for
every Spectral, Arcana and Celestial pack on offer it generates the pack's contents on a deep copy of the game
state (the real game is untouched), so "what a pack would hold" is measured even though C skips those packs.
It also logs every Spectral that enters the consumable slots (Seance, Sixth Sense) and the tags awarded.

Usage: .balatro/bin/python notes/research/spectral_probe/measure_sources.py --seeds 300 --offset 6000
Outputs: logs/spectral/visits.csv, logs/spectral/games.csv, logs/spectral/pack_contents.csv
"""
import argparse
import copy
import csv
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
import scripted_shop as ss  # noqa: E402
from jackdaw.engine.packs import generate_pack_cards  # noqa: E402

OUT = ROOT / "logs" / "spectral"


class LoggingController(ss.ShopController):
    def start(self, seed):
        super().start(seed)
        self._seed, self._prev, self._cons_seen = seed, None, set()
        self._spectral_held, self._tags = [], []

    def observe(self, raw, phase):
        ante = int(raw.get("round_resets", {}).get("ante", 0) or 0)
        for c in raw.get("consumables") or []:
            if c.ability.get("set") == "Spectral" and id(c) not in self._cons_seen:
                self._cons_seen.add(id(c))
                self._spectral_held.append(f"{c.center_key}@{ante}")
        if phase == "shop" and self._prev != "shop" and self._prev != "pack_opening":
            boosters = [b.center_key for b in raw.get("shop_boosters") or []]
            jokers = [j.center_key for j in raw.get("jokers") or []]
            VISITS.append({"seed": self._seed, "ante": ante, "visit": len(self.visits), "boosters": " ".join(boosters),
                           "dollars": int(raw.get("dollars", 0)), "seance": int("j_seance" in jokers),
                           "sixth_sense": int("j_sixth_sense" in jokers)})
            for k, key in enumerate(boosters):
                kind = key.split("_")[1]
                if kind in ("spectral", "arcana", "celestial"):
                    g = copy.deepcopy(raw)
                    cards, choose = generate_pack_cards(key, g["rng"], ante, g)
                    PACKS.append({"seed": self._seed, "ante": ante, "visit": len(self.visits), "pack": key,
                                  "choose": choose, "cards": " ".join(c.center_key for c in cards),
                                  "affordable": int(raw.get("dollars", 0) >= raw["shop_boosters"][k].cost)})
        self._prev = phase
        super().observe(raw, phase)


VISITS, PACKS = [], []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=300)
    ap.add_argument("--offset", type=int, default=6000)
    ap.add_argument("--agent", default="shop01b_s1")
    a = ap.parse_args()
    assert not (100_000 <= a.offset < 100_300 or 200_000 <= a.offset < 200_030), "panel or pilot seeds"
    from sb3_contrib import MaskablePPO
    OUT.mkdir(parents=True, exist_ok=True)
    model = MaskablePPO.load(str(ROOT / f"runs/{a.agent}/final.zip"), device="cpu")
    env = ss.make_env(honest_menu=True, **ss.recipe_flags(a.agent))
    ctrl = LoggingController("C", ss.Thresholds())
    games = []
    t0 = time.perf_counter()
    for k in range(a.seeds):
        seed = a.offset + k
        row = ss.play_seed(env, model, ctrl, seed)
        tags = [t.get("key", "") for t in env.raw_state.get("awarded_tags") or []]
        games.append({"seed": seed, "ante": row["ante"], "blinds": row["blinds"], "won": row["won"],
                      "shop_visits": row["shop_visits"], "spectral_held": " ".join(ctrl._spectral_held),
                      "tags": " ".join(tags), "jokers_at_end": row["jokers_at_end"]})
        if k % 25 == 24:
            print(f"{k + 1} games, {time.perf_counter() - t0:.0f} s", flush=True)
    for name, rows in (("visits", VISITS), ("games", games), ("pack_contents", PACKS)):
        with open(OUT / f"{name}.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader(); w.writerows(rows)
    print(f"done: {len(games)} games, {len(VISITS)} visits, {len(PACKS)} packs, {time.perf_counter() - t0:.0f} s")


if __name__ == "__main__":
    main()
