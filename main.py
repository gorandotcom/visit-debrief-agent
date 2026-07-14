"""
Entry point. Fill in .env (see .env.example), then run locally with:

    python main.py

Then, in another terminal, chat with it via the Cartesia CLI (text or voice):

    cartesia chat 8000

See README.md for full setup, the pronunciation dictionary step, and how this maps
back to Part A's test script.
"""

import os

from dotenv import load_dotenv

load_dotenv()  # pulls ANTHROPIC_API_KEY, CARTESIA_API_KEY, etc. from a local .env file
# (loaded before the imports below on purpose, in case any of them read env vars at
# import time -- none currently do, but it's a cheap safety margin)

from line.llm_agent import LlmAgent, LlmConfig, end_call  # noqa: E402
from line.voice_agent_app import VoiceAgentApp  # noqa: E402

from app.debrief_agent import VisitDebriefAgent  # noqa: E402
from app.prompts import build_introduction, build_system_prompt  # noqa: E402
from app.tools import escalate_to_nurse_line, record_teach_back  # noqa: E402
from app.visit_note import SAMPLE_VISIT_NOTE  # noqa: E402


async def get_agent(env, call_request):
    # In production this would resolve the right visit note from `call_request`
    # (e.g. a visit_id Heidi's system passes in when it places or receives the
    # call), fetched only after a clinician has approved it. For this prototype
    # it's a single fixed fixture -- see app/visit_note.py.
    visit_note = SAMPLE_VISIT_NOTE

    inner = LlmAgent(
        model=os.getenv("LINE_LLM_MODEL", "anthropic/claude-haiku-4-5-20251001"),
        api_key=os.getenv("ANTHROPIC_API_KEY"),
        tools=[record_teach_back, escalate_to_nurse_line, end_call],
        config=LlmConfig(
            system_prompt=build_system_prompt(visit_note),
            introduction=build_introduction(visit_note),
        ),
    )
    return VisitDebriefAgent(inner=inner, visit_note=visit_note)


app = VoiceAgentApp(get_agent=get_agent)

if __name__ == "__main__":
    app.run()
