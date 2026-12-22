"""Verify data parity, asset integrity, and glossary completeness for site/v3_jm_silu_ent100_explainer.html."""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
READOUT = ROOT / "notes/decisions/v3/jm_silu_ent100/readout.json"
BUNDLE = ROOT / "notes/decisions/v3/jm_silu_ent100/explainer_data.json"
HTML_PATH = ROOT / "site/v3_jm_silu_ent100_explainer.html"
ASSETS = ROOT / "site/assets/ent100"


def check_no_nan(obj, path="root"):
    if isinstance(obj, float):
        assert math.isfinite(obj), f"Non-finite float at {path}: {obj}"
    elif isinstance(obj, dict):
        for k, v in obj.items():
            check_no_nan(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            check_no_nan(v, f"{path}[{i}]")


def main() -> None:
    ro = json.loads(READOUT.read_text())
    bd = json.loads(BUNDLE.read_text())
    html = HTML_PATH.read_text()

    check_no_nan(bd)

    by_id = {r["id"]: r for r in bd["recipes"]}
    b0_ro = ro["batch0_jm_silu_200m_ent100"]["milestones_v3_dev"]["200M"]
    b1_ro = ro["batch1_jm_silu_300m_ent100"]["milestones_v3_dev"]["300M"]

    # Data parity assertions (<= 0.01 pp tolerance)
    assert abs(by_id["ent100_200m"]["pooled_wr"] - b0_ro["pooled_win_rate"] * 100) <= 0.01
    assert abs(by_id["ent100_300m"]["pooled_wr"] - b1_ro["pooled_win_rate"] * 100) <= 0.01
    assert abs(by_id["ent100_200m"]["skips"] - b0_ro["pooled_mechanics_per_game"]["SkipBlind"]) <= 0.01
    assert abs(by_id["ent100_300m"]["skips"] - b1_ro["pooled_mechanics_per_game"]["SkipBlind"]) <= 0.01
    assert abs(by_id["ent100_200m"]["packs"] - b0_ro["pooled_mechanics_per_game"]["OpenBooster"]) <= 0.01
    assert abs(by_id["ent100_300m"]["packs"] - b1_ro["pooled_mechanics_per_game"]["OpenBooster"]) <= 0.01

    # HTML mount points & key prose numbers
    for mount in ("viz-hero-race", "viz-scrubber", "viz-wakeup", "viz-tug-of-war", "viz-macro-replay", "viz-next-steps"):
        assert f'id="{mount}"' in html, f"Missing mount #{mount}"

    for needle in ("39.90%", "38.10%", "46.3%", "25.43%", "33.87%", "24.50%", "32.70%", "37.07%", "75.1%", "74.8%", "5.92", "5.50", "7.81"):
        assert needle in html, f"Missing verified figure {needle} in HTML"

    # Images
    for img in ("hero_felt_table.jpg", "entropy_tug_of_war.jpg", "shop_contrast.jpg", "road_to_50pct.jpg"):
        p = ASSETS / img
        assert p.is_file() and p.stat().st_size > 10_000, f"Missing or tiny asset {p}"
        assert img in html, f"Image {img} not referenced in HTML"

    # Glossary completeness
    for term in ("Policy", "Entropy", "Learning Rate", "KL Divergence", "PPO", "Sub-step Discounting", "Local Optimum", "Training Seed", "Wilson 95% CI"):
        assert term in html, f"Glossary missing {term}"

    # Unslop check on visible prose (strip script/style)
    prose = re.sub(r"<(script|style)\b[^>]*>.*?</\1>", "", html, flags=re.S | re.I)
    for bad in ("delve", "testament", "vibrant", "underscore", "showcase", "landscape", "crucial", "additionally"):
        assert bad not in prose.lower(), f"AI slop word found in prose: {bad}"
    assert "—" not in prose, "Em dash found in prose"

    print("ALL DATA-PARITY, ASSET, MOUNT, GLOSSARY, AND UNSLOP CHECKS PASSED")


if __name__ == "__main__":
    main()
