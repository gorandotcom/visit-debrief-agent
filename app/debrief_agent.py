"""
VisitDebriefAgent: wraps an LlmAgent with a deterministic emergency guardrail.

Line's agent interface is duck-typed -- anything with an
`async def process(self, env, event) -> AsyncIterable[OutputEvent]` method qualifies
(confirmed against the SDK's own `GreetingAgent` example, which is a plain class with
no special base class). That means a wrapper class can sit in front of an `LlmAgent`,
intercept events first, and only delegate to the inner agent when it doesn't need to
act itself. That's exactly the shape Part A's Stage 5 needed: an "always-on
interrupt" that doesn't depend on the LLM remembering to call a tool.

Everything else -- recap, instructions, teach-back, scoped Q&A, normal close -- stays
delegated to the inner LlmAgent, since that's genuinely a language-understanding
problem the LLM is better suited to than hand-written rules.

Caveat, stated plainly: I built this against the documented SDK surface
(`cartesia-line` on PyPI, docs.cartesia.ai/line/sdk), but couldn't install the
package or run a live call in this sandbox (no network access to PyPI/GitHub, no
Cartesia API key). Treat this file as a strong first draft to smoke-test against the
real SDK -- the event class names and constructor signatures below are as documented,
but I have not executed this against a live `VoiceAgentApp`. That verification step
is on the list in README.md.
"""

from __future__ import annotations

from line.events import AgentEndCall, AgentSendText, AgentUpdateCall, CallStarted, UserTextSent, UserTurnEnded

from app.guardrails import EMERGENCY_RESPONSE_TEXT, scan_for_emergency
from app.visit_note import VisitNote


class VisitDebriefAgent:
    def __init__(self, inner, visit_note: VisitNote):
        self.inner = inner
        self.visit_note = visit_note
        self._emergency_triggered = False
        self._pronunciation_applied = False

    async def process(self, env, event):
        # Once the emergency backstop has fired, stop doing anything else -- the
        # call is ending via AgentEndCall and there's nothing left to hand the LLM.
        if self._emergency_triggered:
            return

        # Apply the clinical-tone voice + medication pronunciation dictionary for
        # this call as soon as it connects. `env` is expected to expose the
        # dictionary/voice IDs set up by scripts/setup_pronunciation_dict.py; see
        # README for how those get into the environment.
        if isinstance(event, CallStarted) and not self._pronunciation_applied:
            self._pronunciation_applied = True
            pronunciation_dict_id = _get_env(env, "CARTESIA_PRONUNCIATION_DICT_ID")
            voice_id = _get_env(env, "CARTESIA_VOICE_ID")
            if pronunciation_dict_id or voice_id:
                yield AgentUpdateCall(
                    pronunciation_dict_id=pronunciation_dict_id or None,
                    voice_id=voice_id or None,
                )

        # Deterministic emergency check on every user turn, before the LLM sees it.
        if isinstance(event, UserTurnEnded):
            for content in event.content:
                if isinstance(content, UserTextSent):
                    match = scan_for_emergency(content.content)
                    if match:
                        self._emergency_triggered = True
                        yield AgentSendText(text=EMERGENCY_RESPONSE_TEXT, interruptible=False)
                        yield AgentEndCall()
                        return

        # Not an emergency (or not a user turn) -- hand off to the LLM-driven flow.
        async for out_event in self.inner.process(env, event):
            yield out_event


def _get_env(env, key: str):
    """Best-effort accessor: `env` may be a dict-like object or an attribute-style
    config object depending on the SDK version -- not fully confirmed from docs
    alone. Falls back to os.environ so this still works when running locally."""
    import os

    if env is not None:
        if hasattr(env, "get"):
            val = env.get(key)
            if val:
                return val
        elif hasattr(env, key):
            val = getattr(env, key)
            if val:
                return val
    return os.getenv(key)
