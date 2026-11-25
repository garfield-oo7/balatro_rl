"""Round 32 Phase 2 map: the frozen analysis-draw algorithms (phase2_map.md section 2) give their pinned vectors, and
A4 item 6's preview deck depends only on the public multiset and the seed."""
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import round32_p2_map as m  # noqa: E402


def test_pinned_vectors():
    assert hex(next(m.stream("round32-p2-A:0:targets"))).startswith("0x21e14bdc5deace40c8")
    assert m.permute(list(range(10)), "round32-p2-A:0:deck") == [5, 7, 6, 3, 8, 2, 9, 0, 1, 4]
    assert m.permute(list(range(10)), "round32-p2-A:0/P0") == [5, 8, 1, 2, 3, 6, 0, 9, 4, 7]


def test_preview_deck_is_the_public_multiset_permuted_by_its_seed():
    deck = [{"sort_id": 10 + i, "center": "c_base", "front": f"S_{r}"} for i, r in enumerate("23456789TJQKA")]
    shuffled = random.Random(3).sample(deck, len(deck))
    a, b = m.preview_deck(deck, "round32-p2-A:0", 4), m.preview_deck(shuffled, "round32-p2-A:0", 4)
    assert a == b and sorted(c["sort_id"] for c in a) == [c["sort_id"] for c in deck]
    assert m.preview_deck(deck, "round32-p2-A:0", 5) != a
