"""notes/campaign_protocol.md keeps the heartbeat rule (owner decision 31 Oct 2026, after ft01's 39-hour idle gap): a
campaign thread arms a wake-up at launch, removes or hands it on at close-out, and the handoff names it."""
from pathlib import Path

PROTOCOL = Path(__file__).resolve().parent.parent / "notes/campaign_protocol.md"


def _section(text: str, heading: str) -> str:
    start = text.index(heading)
    end = text.find("\n### ", start + len(heading))
    return text[start:end if end != -1 else len(text)]


def test_launch_close_and_handoff_carry_the_heartbeat():
    text = PROTOCOL.read_text()
    assert "heartbeat" in _section(text, "### 3. Launch") and "schedule_task" in _section(text, "### 3. Launch")
    assert "heartbeat" in _section(text, "### 7. Close the experiment")
    assert "heartbeat" in text[text.index("**Handoff template**"):]
