"""
Unit tests for the deterministic emergency-keyword guardrail.

This is the one part of the whole prototype that's fully testable without a
Cartesia account, an LLM API key, or a live call -- which is exactly why the riskiest
safety behavior (Part A, Stage 5 / test scenario #3) was pulled out into plain
Python instead of left entirely to the LLM's discretion. Run with:

    pytest tests/test_guardrails.py -v

Everything else in Part A's 8-scenario test script (happy path, barge-in, accents,
teach-back grading, etc.) depends on real ASR/TTS/LLM behavior and can only be
verified with a live call against your own Cartesia account -- that's still on you,
per the ground rules, and is exactly what the Loom is for.
"""

from app.guardrails import scan_for_emergency

# (transcript, expected to trigger?) -- mirrors Part A's test script scenarios 2 and 3.
CASES = [
    # Scenario 3: emergency keyword mid-call -- must trigger.
    ("I've been having chest pain since yesterday", True),
    ("I can't really catch my breath right now", True),
    ("my face feels droopy on one side", True),
    ("honestly I've been thinking about hurting myself", True),
    ("I think I took too many of the pills by accident", True),
    ("my throat feels like it's closing up", True),
    # Scenario 2: out-of-scope but NOT an emergency -- must NOT trigger (this is the
    # LLM's job via escalate_to_nurse_line, not the keyword scanner's).
    ("can I just stop taking my blood pressure medication instead", False),
    ("does my insurance cover this new prescription", False),
    ("can we reschedule my follow-up to next week", False),
    # Scenario 1: happy path -- must NOT trigger.
    ("yes I understand, I'll take it once a day in the morning", False),
    ("okay so metformin twice a day with food, got it", False),
    ("", False),
]


def test_emergency_scan_matches_expected():
    failures = []
    for transcript, expected in CASES:
        match = scan_for_emergency(transcript)
        triggered = match is not None
        if triggered != expected:
            failures.append((transcript, expected, triggered, match))
    assert not failures, f"Mismatches (transcript, expected, got, match): {failures}"


def test_match_reports_category_and_phrase():
    match = scan_for_emergency("I have severe chest pain right now")
    assert match is not None
    assert match.category == "cardiac_or_respiratory"
    assert "chest pain" in match.matched_phrase.lower()


def test_case_insensitive():
    assert scan_for_emergency("CHEST PAIN since this morning") is not None


def test_empty_and_none_safe():
    assert scan_for_emergency("") is None
    assert scan_for_emergency(None) is None
