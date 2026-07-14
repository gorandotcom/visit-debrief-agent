"""
Custom tools for the Visit Debrief Companion.

Built against the documented Line SDK tool patterns: the first parameter of every
tool is `ctx`, remaining parameters use `Annotated[type, "description"]`, and the
docstring becomes the tool's description to the LLM. `@loopback_tool` results go
back to the LLM to keep talking; `@passthrough_tool` yields output events directly
and skips another LLM round-trip -- right for escalate_to_nurse_line, since once
we're routing out of the debrief there's nothing left for the LLM to add.
"""

from typing import Annotated

from line.llm_agent import loopback_tool, passthrough_tool
from line.events import AgentEndCall, AgentSendText

from app.prompts import NURSE_LINE_NUMBER

# Per-call teach-back log. Line's `ctx` is call-scoped in the SDK; this module-level
# dict is a placeholder for local testing only -- see the note in debrief_agent.py.
_teach_back_log: dict[str, list[dict]] = {}


@loopback_tool
async def record_teach_back(
    ctx,
    instruction: Annotated[str, "The instruction being checked, e.g. 'lisinopril dosing'"],
    patient_response: Annotated[str, "What the patient said back, in their own words"],
    understood: Annotated[bool, "Whether the patient's restatement was substantively correct"],
):
    """Log the result of a teach-back check for this call, for the post-call summary
    that gets surfaced to the clinic (Part A, Stage 6). Call this once per instruction
    after asking the patient to repeat it back, whether or not they got it right."""
    call_id = getattr(ctx, "call_id", "local-test")
    _teach_back_log.setdefault(call_id, []).append(
        {"instruction": instruction, "patient_response": patient_response, "understood": understood}
    )
    if understood:
        return "Logged: understood correctly. Continue to the next instruction."
    return "Logged: needs a re-explanation. Re-explain this instruction once more, simply, then re-check."


@passthrough_tool
async def escalate_to_nurse_line(
    ctx,
    reason: Annotated[str, "Short reason this needs a human -- e.g. 'asked about stopping metformin'"],
):
    """Escalate to the clinic's nurse line for anything outside the visit summary:
    questions the summary doesn't cover, requests for new clinical advice, or
    anything you're not fully sure about. Do not attempt to answer first -- call
    this tool instead of guessing."""
    yield AgentSendText(
        text=(
            "That's a good question, but it goes beyond what I have from today's visit, "
            f"so I don't want to guess. Please call the nurse line at {NURSE_LINE_NUMBER} "
            "and they'll help you with that directly."
        ),
        interruptible=False,
    )
    yield AgentEndCall()


def get_teach_back_log(call_id: str = "local-test") -> list[dict]:
    """Test/demo helper -- not part of the SDK surface."""
    return _teach_back_log.get(call_id, [])
