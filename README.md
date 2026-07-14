# Visit Debrief Companion — Cartesia Line agent

Coded implementation of the agent designed in `PartA_Agent_Design_and_Test_Plan.docx`:
a post-visit voice agent that calls a patient after their appointment, walks them
through the clinician-approved visit note in plain language, checks understanding
with teach-back, answers questions the note covers, and hands off anything else to a
human — with a hard, code-level backstop for medical emergencies that doesn't depend
on the LLM remembering to call a tool.

## Read this first: what's verified vs. not

I don't have a Cartesia account or API keys in this environment, and couldn't
install the `cartesia-line` package here (no outbound access to PyPI/GitHub from
this sandbox). So:

**What I could verify here, and did:**
- The code is written against the *documented* SDK surface (`cartesia-line` on
  PyPI — README, `docs.cartesia.ai/line/sdk/*`, and the pronunciation-dict REST API
  reference), not guessed from scratch.
- The emergency-guardrail logic (`app/guardrails.py`) is pure Python with no
  external dependencies — I wrote real unit tests for it and ran them (below).
  That's the one piece of Part A's test script that's fully checkable without a
  live account.
- Import structure, type hints, and syntax are clean (see "Static checks" below).

**What I could not verify, and you should before recording anything:**
- I have never actually run `main.py` against a live `VoiceAgentApp` — I can't
  install the package or make a call in this sandbox. Treat this as a strong first
  draft to `pip install cartesia-line` and smoke-test, not proven-working code.
- The exact shape of `env` inside `process(self, env, event)` (dict-like vs.
  attribute-style) is inferred, not confirmed — `app/debrief_agent.py` handles both
  defensively and falls back to `os.environ`, but check this first if voice/
  pronunciation config doesn't apply.
- The composition pattern in `VisitDebriefAgent` (wrapping an `LlmAgent` and
  delegating events to it) relies on `LlmAgent` implementing the same duck-typed
  `process()` interface as the documented custom-agent example. This is a
  reasonable inference from the docs, not something I saw an explicit "compose an
  LlmAgent inside a custom agent" example for.
- `scripts/setup_pronunciation_dict.py` is built against the documented REST
  endpoint and has a `--dry-run` mode I did test (prints the exact request instead
  of sending it) — but I never called the live endpoint.
- Import paths are my best inference from the docs I could reach (`line.llm_agent`
  for `LlmAgent`/`LlmConfig`/`end_call`/`loopback_tool`/`passthrough_tool`,
  `line.voice_agent_app` for `VoiceAgentApp`, `line.events` for the event classes).
  The first two are directly confirmed from the PyPI README/quickstart; `line.events`
  as a submodule path is my best guess for where `CallStarted`, `UserTurnEnded`,
  `UserTextSent`, `AgentSendText`, `AgentEndCall`, and `AgentUpdateCall` live — if
  `pip install cartesia-line` gives you a different path, it's a one-line fix in
  `app/debrief_agent.py` and `app/tools.py`.

None of this is a reason not to build on it — it's exactly the "what I'd harden
first" list Part A's weaknesses note already promised, just made concrete.

## Setup

```bash
cd visit_debrief_agent
pip install -r requirements.txt   # or: uv add cartesia-line requests
cp .env.example .env               # fill in your keys
```

You'll need:
- An LLM provider key (`ANTHROPIC_API_KEY` by default — swap `LINE_LLM_MODEL` in
  `main.py`/`.env` for any LiteLLM-compatible model you'd rather use).
- A Cartesia account/API key from `play.cartesia.ai` for `CARTESIA_API_KEY`.

### 1. Set up the medication pronunciation dictionary

```bash
python scripts/setup_pronunciation_dict.py --dry-run   # sanity-check the request first
CARTESIA_API_KEY=sk_car_... python scripts/setup_pronunciation_dict.py
```

Copy the printed `CARTESIA_PRONUNCIATION_DICT_ID` into `.env`. This only covers the
two medications in the sample visit note (`app/visit_note.py`) — extend
`PRONUNCIATION_ITEMS` in the script with a real medication list before using this
for anything beyond the demo.

### 2. Run the agent locally

```bash
uv run python main.py
# in another terminal:
cartesia chat 8000
```

(`cartesia` CLI: `curl -fsSL https://cartesia.sh | sh` if you don't have it.)

### 3. Deploy to Line, if you want a real phone number for the Loom

Follow `docs.cartesia.ai/line` deployment docs / `cartesia deploy` — not something I
could test from here.

## Running what I could actually verify

```bash
pip install pytest
pytest tests/ -v
```

This runs the emergency-keyword guardrail tests — 12 cases mirroring test
scenarios 1–3 from Part A's test script (happy path, out-of-scope-but-not-emergency,
and emergency-mid-call), asserting the deterministic scanner fires exactly when it
should and stays silent otherwise.

## Mapping back to Part A's test script

| # | Scenario | Where it's handled | Verified here? |
|---|---|---|---|
| 1 | Happy path | `LlmAgent` + system prompt (`app/prompts.py`) | No — needs a live call |
| 2 | Out-of-scope question | `escalate_to_nurse_line` tool (`app/tools.py`) | Partially — guardrail tests confirm it's *not* misrouted to the emergency path; the LLM actually calling the tool needs a live call |
| 3 | Emergency keyword mid-call | `app/guardrails.py`, wired in `app/debrief_agent.py` | **Yes** — unit tested |
| 4 | Barge-in / interruption | Line runtime + `interruptible=False` only on the two hard-stop messages | No — runtime behavior, needs a live call |
| 5 | Silence / non-response | LLM turn-taking, not explicitly special-cased | No |
| 6 | Accented speech | Ink ASR + pronunciation dictionary | No — needs live audio |
| 7 | "Repeat that / slow down" | LLM instruction-following | No |
| 8 | Multiple instructions tracked | System prompt's stage ordering + visit note structure | No |

Rows without a live-call check are exactly what the Loom test pass and weaknesses
note (Part A, sections 4–6) are for — this repo gets you a real agent to run that
test script against, it doesn't replace running it.

## Project layout

```
main.py                          entry point / get_agent factory
app/
  visit_note.py                  fixture clinician-approved visit note (fictitious)
  prompts.py                     system prompt + introduction, built from the note
  guardrails.py                  deterministic emergency-keyword scanner (tested)
  tools.py                       record_teach_back, escalate_to_nurse_line
  debrief_agent.py               wraps LlmAgent with the emergency backstop
scripts/
  setup_pronunciation_dict.py    creates the Cartesia pronunciation dict
tests/
  test_guardrails.py             unit tests for the emergency scanner
```
