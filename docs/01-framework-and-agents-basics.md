# 01 — Framework and Agents Basics

Written for a beginner who knows LangChain tools and the basic agent loop. This doc
builds from there. Everything NOOA-specific is checked against the
official repo (sources at the end); illustrative code is marked.

## 1. Chatbot vs agent

- **Chatbot:** you send text, the LLM replies with text. One step, no
  actions, no fresh data unless you paste it in.
- **Agent:** an LLM in a **loop** with **tools**. It decides a step,
  calls a tool, observes the result, decides the next step, and repeats
  until the job is done or it gives up.

```text
goal -> LLM decides -> call tool -> observe result -> LLM decides -> ...
                                                              |
                                                     done? -> final answer
```

That loop is the whole secret. Frameworks (LangChain, NOOA, CrewAI…)
just organise the loop, the tools, the prompts and the state differently.

## 2. Tools

A tool is a normal function the LLM is allowed to call. The LLM already
knows how to think, write and summarise. Tools are for what it cannot
do alone:

| Need | Example tool |
|---|---|
| Fresh data | `search_web(query)`, `read_page(url)` |
| Private data | `read_file(path)`, query a database |
| Exact computation | `calculator(expr)`, `run_tests()` |
| Taking an action | `write_file(...)`, `send_email(...)` |

**Rule of thumb:** if you can write it as a Python function, it can be a
tool. You decide a specialist's tools by asking: *what does this
specialist need to touch in the real world?*

## 3. One agent, sub-agents, swarm, orchestrator

- **Single agent:** one LLM loop doing everything. Simple, but one
  brain with every tool gets confused, expensive and risky.
- **Sub-agent:** a smaller agent with one job and its own small toolbox,
  spawned by a bigger agent. In LangChain terms: a tool that happens
  to be another agent.
- **Orchestrator:** the manager agent. It splits the goal, **spawns**
  (creates) the right sub-agents, assigns jobs, collects results.
- **Swarm:** the whole team — orchestrator + specialists working on
  one goal. Not magic, just organisation: each specialist is focused,
  so each loop is shorter, cheaper and easier to debug.

## 4. What NOOA is — and is not

NOOA = NVIDIA Object-Oriented Agents, an open-source, model-agnostic
Python framework from NVIDIA Labs. Its one big idea:

> An agent is a single Python class. Fields are state, methods are
> capabilities, docstrings are prompts, type annotations are contracts.

What it is **not**:

- **Not a product.** Like LangChain, it is a framework you build a
  product *with*. Our swarm is the product; NOOA is the engine.
- **No prebuilt specialists.** There is no ready-made `ResearcherAgent`
  or `CoderAgent` to import. NOOA gives the base `Agent` class and the
  runtime; **we** write the specialist classes once, then reuse them by
  importing and instantiating — that is our portfolio work.
- **Not a model.** It connects to a model you choose (see §8) and is
  model-agnostic; the repo says it uses LiteLLM as its provider layer.

## 5. The base `Agent` class: how inheriting makes you an agent

```python
from nooa import Agent

class ResearcherAgent(Agent):
    """You are a careful research agent."""
    def __init__(self, llm=None):
        _init_agent(self, llm)   # hands the model client to Agent
```

Conceptually (beginner level, honest version): `Agent` comes with a
**metaclass** — code that runs when your class is *defined*, before any
object exists. It inspects your class, finds the methods whose body is
just `...`, and wraps them so that calling them does not run empty
Python but instead starts the LLM loop (the runtime/strategy). Normal
methods are left alone and stay ordinary Python.

You do **not** need to read the framework source to use it — docs and
examples are enough. Reading `src/nooa/` later is a good “how does the
magic work?” exercise, and a nice interview talking point, but treat
internal names as implementation details that may change between
versions.

**How our built code does it:** in `../agents.py` the model is passed
when the object is created — `ResearcherAgent(llm=llm)` — rather than
in the class line. Both forms work in NOOA; passing it at creation
keeps the file importable for `--mock` mode and tests, where there is
no model at all. Two real-API details we found by installing NOOA
0.0.13 and testing: NOOA's `llm` is a read-only property (you cannot
assign to it), and `Agent.__init__` without an LLM raises — so our
`_init_agent()` helper only calls it when a real client exists, and
deterministic tools still work as plain methods in mock mode. Honest
status: the wiring is tested with a fake key and mock mode runs
end-to-end, but **no live LLM run has happened yet** — that needs a
real Gemini key in `.env`.

## 6. Anatomy of an agent class

```python
class ResearcherAgent(Agent):
    """Class docstring = system prompt / personality."""

    # state lives on the object, e.g. WriterAgent.output_dir

    def search_web(self, query: str) -> list[dict]:
        """Tool: real code, runs exactly as written."""
        # (real DuckDuckGo implementation in ../agents.py)

    async def research(self, topic: str) -> Report:
        """Job: research using your tools, return a Report."""
        ...  # empty body = LLM fills this in at runtime
```

- **Fields = state.** Typed attributes living on the object
  (e.g. `order_db: OrderDB` in the official example). Class = agent
  *type*, object = one *running* agent with its own state.
- **Methods = capabilities.** Every method the LLM can see is
  something it can call. There is no separate tool-registration step.
- **Docstrings = prompts.** Class docstring sets the role; method
  docstring describes the job. Even the method *name* is part of the
  prompt — rename the method and behaviour changes.
- **Type annotations = contracts.** `-> Report` (a Pydantic
  `BaseModel`) is a promise about the output shape. The runtime
  validates the LLM's result against it and can retry if it fails.
  Note: `BaseModel` is for output formats like `Report`; the agent
  itself inherits from `Agent`, not `BaseModel`.

## 7. Tool methods vs agentic (main) methods

The difference is only the body:

| | Tool method | Agentic / main method |
|---|---|---|
| Body | Real Python code | Just `...` |
| Who runs it | Python, deterministically | LLM loop at runtime |
| Same input → | Same behaviour | May take different paths |
| Example | `search_web`, `read_file` | `research`, `build`, `review` |
| You write | The implementation | Name, docstring, types |

You do **not** write which tools get called, in what order. Inside an
agentic method the LLM loops itself: search → read → search again →
write report. You only wrote what tools exist and what the job is.

A class can have **many agentic methods** sharing the same tools:

```python
class ResearcherAgent(Agent):
    def search_web(...): ...real code...    # tool
    def read_page(...): ...real code...     # tool
    async def research(self, topic) -> Report: ...   # built
    async def compare(self, a, b) -> Report: ...     # built
    # fact_check(...) -> Verdict would be a third job, same tools
```

Mental model: **tools = hands, agentic methods = jobs the brain does
using those hands.**

### CodeAct: the model writes Python

NOOA's default strategy is called **CodeAct**: instead of only emitting
structured tool calls, the model acts by writing Python in a
Jupyter-style REPL session with access to `self`, imports and helpers.
So it can write loops/conditionals over your methods, e.g. call
`self.search_web(...)` for several queries and combine results, then
return a value that must pass the return-type contract. There is also
a single-shot strategy (`PredictStrategy`) for classification/extraction
jobs that need no tool loop. You can ignore strategies in v1; just know
the default exists and why sandboxing matters (§9).

## 8. Connecting a model (BYOK, as built in `../config.py`)

BYOK = bring your own key. This project runs on your laptop with
*your* free Gemini key, so your quota is used, nobody else's, and no
key ever goes into committed code. We use **Gemini Flash-Lite**
because its free tier is far more generous than Flash, and one swarm
run is roughly 8–20 LLM calls.

Setup (from the project root):

```bash
cp .env.example .env     # then paste your key into .env
# .env contains:
#   GEMINI_API_KEY=your-key-here     (free: https://aistudio.google.com/apikey)
#   MODEL=gemini-3.5-flash-lite
python main.py "Compare NOOA vs LangChain and make a report"
```

How `config.py` connects it (verified against the official NOOA
repo): NOOA's own Google preset points a `CompletionClient` at
Gemini's OpenAI-compatible endpoint
(`https://generativelanguage.googleapis.com/v1beta/openai`) using the
`GEMINI_API_KEY` environment variable, so we do exactly that:

```python
from nooa.unifiedllm import CompletionClient
llm = CompletionClient(
    model=f"openai/{model}",          # prefix = endpoint speaks OpenAI format;
                                      # it is not sent to Google
    api_base=GEMINI_OPENAI_ENDPOINT,
    api_key=os.environ["GEMINI_API_KEY"],
    max_tokens=8192,
)
```

`main.py` passes that client into `OrchestratorAgent(llm=llm)`, the
orchestrator passes it on when it spawns specialists, and
`await llm.aclose()` releases it at the end. If the model ID is ever
retired, check current IDs in Google AI Studio and change `MODEL` in
`.env` — no code change needed.

**Alternative path (alias):** install `nooa[cli]`, run the guided
`nooa connect`, save an alias like `my-model`, set
`MODEL_ALIAS=my-model` in `.env`, and `config.py` loads it with
`get_llm_client("my-model")`. That is the path the original
`../researcher.py` uses. Either way: keys live in `.env` or NOOA's
secrets file, never in code, and `.env` is gitignored.

**No key yet?** `python main.py --mock "..."` runs the whole flow
with fake deterministic agent answers — no key, no network. The plan
printing, file writing and critic checks are the real code paths;
only the agents' answers are fake, and the output is labelled MOCK.

## 9. Safety: sandboxing is not optional

NOOA is research software and agents can execute LLM-generated code.
The repo's own warning: generated code may delete files or send private
data out; built-in AST checks and deny-lists are guardrails, **not** a
containment boundary. Run agents in a sandbox (container/VM/NVIDIA
OpenShell) isolated from your real filesystem. In our MVP there is deliberately
**no code-execution, shell or general file tool at all**: the only
write path is `WriterAgent.save_document`, locked to `output/` with
path-traversal rejected, and `ResearcherAgent.read_page` has timeouts
and size caps (15s, ~200 KB download, 6000 chars returned). The
CoderAgent that would run code is phase 2, and when it arrives it
only ever touches a sandboxed output folder. Least-privilege tools
help too: a Researcher that cannot write files cannot delete them.

## 10. LangChain vs NOOA (your bridge)

| Idea | LangChain (what you know) | NOOA |
|---|---|---|
| Tool | `@tool` function, passed in a list | Normal method on the class |
| Prompt | Prompt template / system message | Docstrings (+ method names) |
| Agent | Executor/graph wiring tools + LLM | One class inheriting `Agent` |
| State | Memory objects, graph state | Typed fields on the object |
| Output shape | Output parser / structured output | Return type annotation contract |
| Sub-agent | Agent wrapped as a tool | Specialist object the orchestrator spawns |
| Loop | Framework decides tool calls | LLM loop inside `...` method (CodeAct) |

Same underlying loop — NOOA's bet is that Python already has the right
abstractions (classes, methods, types, docstrings), so you delete the
“shadow world” of separate prompts/tools/schemas and just write OOP.

## Sources

- Official repo + README: https://github.com/NVIDIA-NeMo/labs-OO-Agents
  (agent-as-class, `...` methods, CodeAct, `nooa connect`,
  `get_llm_client`, safety note — verified from README, Dec 2026)
- Our code: `../agents.py`, `../contracts.py`, `../config.py`,
  `../swarm.py`, `../main.py`, original first agent `../researcher.py`
- Next: [02 — Swarm design and interactions](02-swarm-design-and-interactions.md),
  then [03 — Interview and concepts](03-interview-and-concepts.md)
