# Visit Debrief Companion — Cartesia Line agent

Coded implementation of the agent designed in `PartA_Agent_Design_and_Test_Plan.docx`:
a post-visit voice agent that calls a patient after their appointment, walks them
through the clinician-approved visit note in plain language, checks understanding
with teach-back, answers questions the note covers, and hands off anything else to a
human — with a hard, code-level backstop for medical emergencies that doesn't depend
on the LLM remembering to call a tool.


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
