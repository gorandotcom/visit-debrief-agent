"""
Deterministic safety net for the emergency-escalation path (Part A, Stage 5).

Why this exists as plain Python and not just a system-prompt rule: Part A's own
weaknesses note (section 6) predicted that "the escalation guardrail being reliably
first-priority" was the single riskiest failure mode of a pure LLM-tool-calling
approach -- an emergency keyword landing mid-sentence during the instructions
walkthrough might not reliably interrupt the flow if the model has to *decide* to
call a tool. This module makes the check unconditional: it runs on every user turn,
in code, before the LLM sees the turn at all (see debrief_agent.py). It is a
backstop, not a replacement for the LLM's judgment on subtler cases -- the system
prompt (prompts.py) still carries an instruction for the model to escalate on
anything the keyword list misses.

Deliberately conservative: false positives here just route to a human (the nurse
line / 911 instruction), which is always an acceptable outcome for this agent. False
negatives are the failure mode that matters, so the keyword list favors recall over
precision. This list is a first pass, not clinically validated -- widening it with a
real clinician's input is called out explicitly in Part A's "harden first" list, and
should happen before this goes anywhere near a real patient.
"""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class EmergencyMatch:
    category: str
    matched_phrase: str


# Each category maps to phrases/patterns worth a hard stop. Patterns are matched
# case-insensitively against the raw ASR transcript for the turn.
_EMERGENCY_PATTERNS: dict[str, list[str]] = {
    "cardiac_or_respiratory": [
        r"chest pain",
        r"chest (feels|is) (tight|heavy)",
        r"can'?t\s+(\w+\s+){0,2}breathe",
        r"catch (my|a) breath",
        r"trouble breathing",
        r"shortness of breath",
        r"heart (is |feels )?racing",
    ],
    "bleeding_or_trauma": [
        r"(severe|heavy|won'?t stop) bleeding",
        r"bleeding (a lot|really bad|badly)",
        r"passed out",
        r"lost consciousness",
    ],
    "stroke": [
        r"(face|mouth).{0,20}droop",
        r"slurred speech",
        r"can'?t (feel|move) (my )?(arm|leg|side|face)",
        r"sudden (numbness|weakness)",
    ],
    "allergic_reaction": [
        r"throat.*(closing|swelling)",
        r"(can'?t|hard to) swallow",
        r"swelling.*(face|lips|tongue)",
        r"anaphyla",
    ],
    "mental_health_crisis": [
        r"(want to|going to|thinking about|thought about).{0,15}(kill myself|end my life|hurt(ing)? myself)",
        r"suicidal",
        r"don'?t want to (live|be here) anymore",
    ],
    "overdose_or_poisoning": [
        r"took too (much|many)",
        r"overdos",
        r"accidentally (swallowed|took)",
    ],
}

_COMPILED = {
    category: [re.compile(p, re.IGNORECASE) for p in patterns]
    for category, patterns in _EMERGENCY_PATTERNS.items()
}


def scan_for_emergency(text: str) -> EmergencyMatch | None:
    """Return the first emergency match found in `text`, or None.

    `text` should be the raw transcript of a single user turn (from
    `UserTextSent.content`). Intentionally simple substring/regex matching rather
    than an LLM call -- the whole point is that this check does not depend on model
    behavior and runs in constant time on every turn.
    """
    if not text:
        return None
    for category, patterns in _COMPILED.items():
        for pattern in patterns:
            match = pattern.search(text)
            if match:
                return EmergencyMatch(category=category, matched_phrase=match.group(0))
    return None


EMERGENCY_RESPONSE_TEXT = (
    "I want to stop and make sure you're safe. If this feels like an emergency, please "
    "hang up and call 911, or go to your nearest emergency room right now. I'm going to "
    "end this call so that line is free -- please reach out for help immediately."
)
