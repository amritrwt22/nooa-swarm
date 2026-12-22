# 02 — Swarm Design and Interactions

This is the design doc for our product, updated to describe the code
as actually built. (It used to be `DESIGN.md` in the project root; it
moved here when the docs were finished.)

**The product:** a generic multi-agent swarm built on
[NOOA (NVIDIA Object-Oriented Agents)](https://github.com/NVIDIA-NeMo/labs-OO-Agents).
You give it a goal. An orchestrator forms a team of specialist agents,
each specialist is a Python class with its tools bundled as methods,
and the team returns a finished, critic-checked report.

```bash
python main.py "Compare NOOA vs LangChain and make a report"
python main.py --mock "Compare NOOA vs LangChain and make a report"  # no key needed
```

**Design principle:** each specialist type is a class with its needed
tools already inside. The orchestrator chooses and spawns the right
specialists for a task — tools are never added one by one per task.
New ability = add one tool or one specialist class, once, forever.
Importing a class and making an object gives you the agent *and* its
tools; the orchestrator only tells a sub-agent the job, and the
sub-agent figures out which tool methods to call itself.

**Honest status:** the MVP below is built and tested in mock mode
(4 tests pass, mock run produces a report). **No live LLM run has
happened yet** — that needs a real Gemini key in `.env`. CoderAgent
and failure handling are designed but phase 2, not built.

## 1. What it is used for

The swarm is generic within its toolbox: same team, different goals.

| Goal | Specialists used | Status |
|---|---|---|
| "Compare NOOA vs LangChain and make a report" | Researcher + Writer + Critic | MVP demo |
| "Plan a 3-day Bengaluru trip under ₹15,000" | Researcher + Writer + Critic | MVP-capable |
| "Build a small Python expense tracker with README" | Coder + Critic (+ Writer) | Phase 2 (needs CoderAgent) |

"Generic" has a limit worth saying out loud: a task needing a tool we
don't have (flight booking without a flight tool) cannot be invented
by the swarm. New ability means writing a new tool or specialist
class once — then every future goal can use it.

## 2. The classes, as built (`../agents.py`)

Every specialist inherits NOOA's base `Agent`. Real-code methods are
**tools**; `...` methods are **jobs** the LLM runs itself (docstring =
prompt, type hints = contract). See
[doc 01](01-framework-and-agents-basics.md) for the concepts.

### OrchestratorAgent — the manager

Never does the specialists' work itself. State: the LLM client and
`output_dir`.

| Kind | Method | What it does |
|---|---|---|
| Tool | `list_agents() -> list[str]` | Names in the `SPECIALISTS` registry |
| Tool | `spawn(agent_name)` | Creates a specialist object, passing the LLM client (and `output_dir` to the Writer) |
| Job | `plan(goal) -> Plan` | LLM breaks the goal into ≤3 steps using only researcher/writer/critic |

### ResearcherAgent — fresh information

Class docstring tells it to prefer primary sources, cross-check, and
never invent facts or URLs.

| Kind | Method | What it does |
|---|---|---|
| Tool | `search_web(query) -> list[dict]` | DuckDuckGo instant-answer API, returns up to 8 `{title, url, snippet}` |
| Tool | `read_page(url) -> str` | Fetches a page (http/https only, 15s timeout, ~200 KB cap), strips HTML, returns first 6000 chars |
| Job | `research(topic) -> Report` | Search → read → cross-check; sources only from pages actually read; ~4 searches max |
| Job | `compare(a, b) -> Report` | Research both sides, who should pick which |

### WriterAgent — finished writing

State: `output_dir`. The **only** class that writes files, and only
inside `output/`.

| Kind | Method | What it does |
|---|---|---|
| Tool | `save_document(name, content) -> str` | Slugifies the name, rejects path traversal, writes `output/<slug>.md`, returns path |
| Tool | `read_document(name) -> str` | Reads back a saved document, same folder lock |
| Job | `write_report(material, audience) -> Document` | Polished markdown report with Sources section, then calls `save_document` itself |

### CriticAgent — quality gate

Judgement only, no external tools.

| Kind | Method | What it does |
|---|---|---|
| Tool | `score_against(goal, result) -> dict` | Deterministic checks: long enough, has headings, has sources (a URL), mentions goal words → score 0–10 |
| Job | `review(goal, result) -> Review` | LLM judgement (may call `score_against`), returns score, concrete problems, fix instructions |

### CoderAgent — phase 2, NOT built

Designed, deliberately absent from `agents.py` (there is a commented
registry line marking its spot). Planned tools: `read_file`,
`write_file`, `list_files`, `run_code`, `run_tests` — sandboxed
output folder only. Planned jobs: `build(spec)`, `fix_bug(description)`.
It comes last because running LLM-generated code is the risky part.

## 3. Shared contracts (`../contracts.py`)

Pydantic `BaseModel`s — output formats, not agents. When a job says
`-> Report`, the LLM's answer is checked against this shape, so the
rest of the program can trust it.

| Contract | Fields |
|---|---|
| `PlanStep` | `agent`, `job`, `input` |
| `Plan` | `goal`, `steps: list[PlanStep]` |
| `Report` | `topic`, `summary`, `key_points[]`, `sources[]` (URLs actually read) |
| `Document` | `title`, `content`, `saved_path` |
| `Review` | `score` (0–10, validated), `problems[]`, `fix_instructions` |
| `FinalResult` | `goal`, `deliverable_path`, `agents_used[]`, `review_score`, `mock` |

(`CodeResult` from the original design arrives with CoderAgent in
phase 2.)

## 4. Relations

```mermaid
flowchart TD
    U[User goal] --> O[OrchestratorAgent.plan]
    O -->|spawn| R[ResearcherAgent.research]
    R -->|Report| O
    O -->|spawn| W[WriterAgent.write_report]
    W -->|Document saved to output/| O
    O -->|spawn| C[CriticAgent.review]
    C -->|score >= 7| F[FinalResult + report file]
    C -->|score < 7, once| W
```

Same thing in ASCII:

```text
User goal
   |
   v
OrchestratorAgent.plan()  -> chooses specialists (LLM judgement)
   |
   +--> ResearcherAgent.research() --> Report
   +--> WriterAgent.write_report() --> Document (saved in output/)
   +--> CriticAgent.review() -------> Review (score 0-10)
   |        score < 7 -> writer rewrites once with critic's fixes
   v
FinalResult to user
```

Rules that hold the design together:

- **Sub-agents never talk to each other directly.** Everything goes
  through the orchestrator — simpler, debuggable, no chaos.
- **Least-privilege tools.** Researcher cannot write files, Writer
  cannot browse, Critic only judges. Safer, cheaper, and less
  confusing for the LLM than giving everyone everything.
- **Judgement vs determinism split.** Planning and the specialist
  jobs are LLM-driven; *executing* the plan (`../swarm.py`) is
  ordinary deterministic Python. Boring reliable code everywhere
  judgement doesn't help.
- **One critic rewrite in the MVP** (`MAX_RETRIES = 1`,
  `PASS_SCORE = 7` in `swarm.py`). Phase 2 may raise it.

## 5. Interaction flow, step by step

`python main.py "Compare NOOA vs LangChain and make a report"`:

1. `main.py` builds the LLM client from `.env` via `config.py`
   (BYOK Gemini Flash-Lite — see doc 01 §8), creates
   `OrchestratorAgent(llm=llm)`, and calls `run_swarm()` in
   `swarm.py`. At the end it closes the client with `llm.aclose()`.
2. **Plan:** `orchestrator.plan(goal)` (LLM job) returns a `Plan`;
   the steps are printed so you can see the team being formed.
3. **Research:** orchestrator spawns the Researcher;
   `researcher.research(goal)` loops on its own — searching, reading
   pages, cross-checking — and returns a typed `Report`.
4. **Write:** orchestrator spawns the Writer and passes the report as
   JSON material. `writer.write_report(material, audience)` produces
   a `Document` and saves it via its own `save_document` tool.
   Safety net in `swarm.py`: if the LLM forgot to save, deterministic
   code saves it — the deliverable never depends on the model
   remembering.
5. **Review:** orchestrator spawns the Critic;
   `critic.review(goal, document.content)` returns a `Review`.
6. **Rewrite loop:** score ≥ 7 → done. Score < 7 → the critic's
   problems and fix instructions are appended to the material and
   the Writer tries **once** more, then the Critic reviews again.
   Whatever the second score is, we deliver best effort and report
   the score honestly.
7. **Result:** `FinalResult` (goal, report path, agents used, critic
   score) is printed; the report file is in `output/`.

### Mock mode

`--mock` swaps in `MockOrchestrator` and mock specialists from
`swarm.py`. They subclass the real classes and override only the
*jobs* with fake deterministic answers — tools like
`Writer.save_document` and `Critic.score_against` are the real ones,
so mock mode exercises the true plan-printing and file-writing paths
with no API key and no network. Output is labelled MOCK in the report
itself. This is how the MVP was verified, and it's the fastest way
to see the flow before spending any quota.

## 6. Deployment decision (2026-12-22)

- **Local-first.** No public server in v1 — avoid that complexity,
  cost, and strangers abusing your key.
- **BYOK:** each user supplies their own Gemini API key via `.env`,
  never committed (gitignored).
- **Model:** Gemini Flash-Lite — its free tier is far more generous
  than Flash, and a swarm run is roughly 8–20 LLM calls.
- **Later packaging:** clone the repo, run it as a Docker service on
  your own laptop with your own key.
- **Demo strategy:** record a 60–90s video for the GitHub README,
  give a live local demo in interviews. Résumé links to GitHub + video.

## 7. Resilience design — phase 2, not built

Designed after asking: *if the free key hits traffic or quota, is all
the work gone and does the app crash?* Answer: only if built badly.
The plan, to implement after the MVP runs live:

1. **Checkpoint after every step:** orchestrator saves plan + each
   sub-agent result to `runs/<run_id>/state.json` immediately. Work
   done is work kept.
2. **Classify errors:** 429 per-minute / 503 traffic → wait and retry
   with exponential backoff + jitter (5s, 15s, 45s), honouring
   Retry-After. Daily quota exhausted → stop cleanly, keep partial
   results, say when quota resets, offer resume.
3. **Resume:** `--resume <run_id>` reloads state and continues from
   the first unfinished step only. Finished steps never re-run
   (saves quota too).
4. **Pacing:** a simple rate limiter spaces LLM calls so a normal run
   stays under Flash-Lite per-minute limits instead of hitting 429s.
5. **Graceful degradation:** if the Critic cannot run, deliver the
   result marked "unreviewed" rather than nothing.
6. **Optional fallback:** second provider/key in `.env`; on daily
   quota exhaustion, switch model and continue.

## 8. Roadmap

- **MVP (built):** Orchestrator + Researcher + Writer + Critic, CLI
  only, Flash-Lite BYOK, mock mode, key-free tests. No Docker, no UI,
  no checkpointing.
- **Phase 2:** CoderAgent (sandboxed), checkpoint/resume + backoff +
  pacing, Docker clone-and-run packaging.
- **Phase 3:** demo video, GitHub, these 3 docs (done), résumé bullet.
- **Later ideas:** PlannerAgent as its own class, DataAgent (CSV),
  parallel sub-agents, MCP tools, memory across runs, a small web UI
  showing the swarm live, model routing (cheap model for Writer,
  strong model for Orchestrator).

## Sources

- Official NOOA repo: https://github.com/NVIDIA-NeMo/labs-OO-Agents
- Our code: `../agents.py`, `../contracts.py`, `../swarm.py`,
  `../config.py`, `../main.py`, `../tests/test_mvp.py`
- Previous: [01 — Framework and agents basics](01-framework-and-agents-basics.md)
  · Next: [03 — Interview and concepts](03-interview-and-concepts.md)
