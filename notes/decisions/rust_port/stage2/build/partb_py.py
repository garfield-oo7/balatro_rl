"""Stage 2 step 1, Part B (plan:413-415), the 42404f6 side (py-42404f6, one core): build each board of
tests/parity/partb_specs.py by injection and write its converted state.

Per spec: BalatroGymnasiumEnv(DirectAdapter).reset(seed) (the Stage 0 walk start); the boss forced as Rust's
`force_boss` does (debug.rs:316-319: blind_choices.Boss = key, blind_on_deck = Boss); SelectBlind by 42404f6's engine
step (the engine sets the blind, its debuffs and the dealt hand); then each joker as create_card makes one (the 'edi<ante>' edition poll, used
for a joker the spec gives no edition, as Rust's debug_add does; set_cost; the used_jokers mark) and add_to_deck, each playing card by create_playing_card appended to the hand, and the money.
Output: OUT.jsonl.gz, one {id, seed, snap} per spec (snap = tests/parity/convert.py with the exporter's history).
Usage: partb_py.py OUT.jsonl.gz"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT / "tests" / "parity"))
import exporter as X  # noqa: E402
from partb_specs import SPECS  # noqa: E402
from jackdaw.engine import actions as A  # noqa: E402
from jackdaw.engine.card_factory import create_joker, create_playing_card  # noqa: E402
from jackdaw.engine.card_utils import poll_edition  # noqa: E402
from jackdaw.engine.data.enums import Rank, Suit  # noqa: E402

SUITS = {"H": Suit.HEARTS, "D": Suit.DIAMONDS, "C": Suit.CLUBS, "S": Suit.SPADES}
RANKS = {"2": Rank.TWO, "3": Rank.THREE, "4": Rank.FOUR, "5": Rank.FIVE, "6": Rank.SIX, "7": Rank.SEVEN,
         "8": Rank.EIGHT, "9": Rank.NINE, "T": Rank.TEN, "J": Rank.JACK, "Q": Rank.QUEEN, "K": Rank.KING, "A": Rank.ACE}


def edition(name):
    return None if name is None else {name: True}


def build(spec):
    rp = X.Replay.stage0(spec["seed"])
    gs = rp.gs
    gs["round_resets"]["blind_choices"]["Boss"] = spec["boss"]
    gs["blind_on_deck"] = "Boss"
    rp.step(["SelectBlind"])
    gs = rp.gs
    for key, ed in spec["jokers"]:
        # As create_card would: the edition poll on 'edi<ante>' (card_utils.poll_edition; Rust's debug_add polls the
        # same stream even when an edition is given, debug.rs:144-150), the cost, the used_jokers mark.
        polled = poll_edition(f"edi{gs['round_resets']['ante']}", gs["rng"])
        j = create_joker(key, edition(ed) if ed is not None else polled, hands_played=gs.get("hands_played", 0))
        j.set_cost(inflation=gs.get("inflation", 0), discount_percent=gs.get("discount_percent", 0),
                   ante=gs["round_resets"]["ante"])
        gs["used_jokers"][key] = True
        gs["jokers"].append(j)
        j.add_to_deck(gs)
    for front, enh, seal, ed in spec["cards"]:
        s, r = front.split("_")
        gs["hand"].append(create_playing_card(SUITS[s], RANKS[r], enh or "c_base", edition(ed), seal,
                                              hands_played=gs.get("hands_played", 0)))
    gs["dollars"] = spec["money"]
    return X.snap(gs, rp.hist)


def main():
    with X.gz_writer(sys.argv[1]) as f:
        for spec in SPECS:
            assert not X.forbidden(spec["seed"]) and 751401 <= spec["seed"] <= 751499
            f.write(json.dumps({"id": spec["id"], "seed": spec["seed"], "snap": build(spec)}) + "\n")
            print(spec["id"], "ok", flush=True)


if __name__ == "__main__":
    _ = A
    main()
