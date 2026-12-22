# Swarm Demo — a generic multi-agent swarm on NVIDIA NOOA

Give it a goal. An orchestrator forms a team of specialist agents,
each specialist is one Python class with its tools bundled as methods,
and the team returns a finished, critic-checked report.

```
python main.py "Compare NOOA vs LangChain and make a report"
```

Built on [NOOA (NVIDIA Object-Oriented Agents)](https://github.com/NVIDIA-NeMo/labs-OO-Agents):
fields are state, methods are capabilities, docstrings are prompts,
type annotations are contracts. A method with a real body is a
deterministic **tool**; a method with a `...` body is a **job** the LLM
runs itself, deciding which tools to call. Local-first, BYOK
(bring your own key) — it runs on your laptop with your free Gemini key.

## Architecture

```
Your goal
  -> OrchestratorAgent.plan()        (LLM job: pick specialists)
  -> ResearcherAgent.research()      tools: search_web, read_page
  -> WriterAgent.write_report()      tools: save_document (output/ only)
  -> CriticAgent.review()            tool: score_against (deterministic)
       score < 7 -> one rewrite with the critic's fixes
  -> report saved in output/
```

Rules: sub-agents only talk through the orchestrator; each specialist
has only its own tools (Researcher can't write files, Writer can't
browse); executing the plan is deterministic Python, only planning and
the specialist jobs are LLM-driven. Full design:
[docs/02](docs/02-swarm-design-and-interactions.md).

## Quickstart (Mac)

Needs Python 3.12 or 3.13 (NOOA requires `>=3.12,<3.14`).

```bash
cd swarm-demo
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 1. See the whole flow first — no key, no network, fake data:
python main.py --mock "Compare NOOA vs LangChain and make a report"

# 2. Real run with your own free Gemini key:
cp .env.example .env        # paste your key into .env
python main.py "Compare NOOA vs LangChain and make a report"
```

Free Gemini key: https://aistudio.google.com/apikey — then `.env`:

```
GEMINI_API_KEY=your-key-here
MODEL=gemini-3.5-flash-lite
```

Flash-Lite is deliberate: its free tier is far more generous than
Flash, and one swarm run is roughly 8–20 LLM calls. If the model ID
is retired, check current IDs in Google AI Studio and change `MODEL`.
Never commit `.env` (it's gitignored).

Alternative model setup: `pip install "nooa[cli]"`, run `nooa connect`,
save an alias like `my-model`, and set `MODEL_ALIAS=my-model` in `.env`
instead. (That's the path the original `researcher.py` uses.)

## Example run

```
$ python main.py --mock "Compare NOOA vs LangChain and make a report"
Goal: Compare NOOA vs LangChain and make a report
Mode: MOCK (fake data, no API key, no network)

Plan:
  1. researcher: research — Compare NOOA vs LangChain and make a report
  2. writer: write_report — research material
  3. critic: review — goal + document

[researcher] researching...
[writer] writing report (attempt 1)...
[writer] saved -> .../output/mock-report.md
[critic] reviewing...
[critic] score 10/10
```

Mock output is labelled MOCK in the report itself. The flow, plan
printing and file writing are the real code paths; only the agents'
answers are fake.

## Project structure

| File | What it is |
|---|---|
| `main.py` | CLI entry point |
| `agents.py` | The 4 agent classes: tools (real code) + jobs (`...`) |
| `contracts.py` | Pydantic shapes agents must return (Plan, Report, …) |
| `swarm.py` | Deterministic plan execution + mock team |
| `config.py` | BYOK model setup from `.env` |
| `researcher.py` | The original first ResearcherAgent, kept as a learning artefact |
| `docs/` | [01 basics](docs/01-framework-and-agents-basics.md) · [02 design & interactions](docs/02-swarm-design-and-interactions.md) · [03 interview & concepts](docs/03-interview-and-concepts.md) · [04 limitations & roadmap](docs/04-limitations-and-roadmap.md) |
| `tests/` | Key-free tests: `pytest -q` |

## Safety notes

NOOA is research software and agentic methods can execute
LLM-generated code (CodeAct) with access to the agent object. This MVP
gives agents no code-execution, shell or general file tools: the only
write path is `WriterAgent.save_document`, locked to `output/`, and
the Researcher's page reader has timeouts and size caps. Still, run
it locally and don't point it at sensitive folders.

## Roadmap

- **Phase 2:** CoderAgent (sandboxed), checkpoint/resume + rate-limit
  backoff, Docker clone-and-run packaging.
- **Phase 3:** demo video, GitHub, resume bullet.
  (The 3 explainer docs are done — see [docs/](docs/README.md).)
