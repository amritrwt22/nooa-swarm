# 03 — Interview and Concepts

The knowledge around the project: words interviewers use, questions
they will ask, and honest answers at your level. You are an ex-NVIDIA
intern (compilers/graphics), DTU '26, ~8 months of experience, and
this is your first agent project — the answers below are written to
sound like exactly that: a beginner who understands what they built,
not someone bluffing seniority. That honesty is a strength; bluffing
is what gets caught.

## 1. Glossary

| Term | Plain meaning |
|---|---|
| **Agent** | LLM in a loop with tools: decide → call tool → observe → decide again, until done |
| **Tool** | A normal function the LLM may call (search, read file, run tests). In NOOA, a real-code method |
| **Agentic method / job** | A `...` method in NOOA; the LLM fills it in at runtime. Docstring = prompt, types = contract |
| **Orchestrator** | Manager agent: splits the goal, spawns specialists, assigns jobs, collects results |
| **Sub-agent** | A smaller focused agent with one job and its own small toolbox, spawned by the orchestrator |
| **Spawn** | Creating a sub-agent object at runtime because the task needs it |
| **Swarm** | The whole team: orchestrator + specialists on one goal |
| **Contract** | Typed output shape (Pydantic model) the LLM's answer is validated against |
| **CodeAct** | NOOA's default strategy: the model acts by writing Python with access to `self`, instead of only structured tool calls |
| **Context window** | How much text the model can see at once; everything (prompts, tool results, history) competes for it |
| **Compaction** | Summarising older conversation/history to free context space so a long-running agent can keep going |
| **Token efficiency** | Getting the same result with fewer tokens: smaller prompts, previews instead of dumping data, not re-sending history |
| **Model routing** | Using a cheap/fast model for easy jobs (Writer) and a strong model for hard judgement (Orchestrator) |
| **Evals** | Systematic tests for agents: fixed tasks, expected qualities, scores — "does it still work after my prompt change?" |
| **Self-healing** | Agent detects a failure (failing test, critic rejection) and retries with the error as feedback. Our critic rewrite loop is a small example |
| **Worktree** | A separate git working directory per agent, so parallel coding agents don't overwrite each other's files |
| **MCP** | Model Context Protocol: a standard way to plug external tools/data into agents, like USB for tools |
| **RAG** | Retrieval-augmented generation: search your own documents first, then answer using what you found (our Researcher is web-RAG-flavoured) |
| **BYOK** | Bring your own key: users run the app with their own API key/quota instead of yours |
| **Rate limit / 429** | Provider cap on requests per minute/day; HTTP 429 = "too many requests, slow down" |
| **RSI** | Recursive self-improvement: AI improving its own code/abilities. Mostly hype at our level — know the word, don't claim it |
| **Guardrails** | Checks that constrain an agent: tool permissions, output validation, sandboxes, score thresholds |

## 2. Pitches

**30 seconds:**
> "I built a generic multi-agent swarm on NVIDIA's NOOA framework.
> You give it a goal, an orchestrator agent plans and spawns
> specialist agents — Researcher, Writer, Critic — each one a Python
> class with its tools bundled as methods. The critic scores the
> result and can send it back for one rewrite. It runs locally with
> your own free Gemini key, and there's a mock mode so you can see
> the whole flow without a key."

**2 minutes:** the 30s version, plus:
> "The design idea I cared about: each specialist type is a class
> with its tools already inside, so the orchestrator picks *agents*,
> not individual tools per task. Adding a capability means writing
> one new specialist class once. Sub-agents only talk through the
> orchestrator, and each has least-privilege tools — the Researcher
> physically cannot write files. Planning and the specialist jobs
> are LLM-driven, but executing the plan is deterministic Python,
> because judgement should only be used where judgement helps. I
> chose Gemini Flash-Lite deliberately: a swarm run is 8–20 LLM
> calls, so free-tier rate limits are a real design constraint, not
> an afterthought. Next phase is a sandboxed CoderAgent plus
> checkpoint/resume so a quota error never loses finished work."

**Résumé bullet:**
> Built a multi-agent swarm on NVIDIA NOOA — orchestrator spawns
> Researcher/Writer/Critic agents, each a Python class with bundled
> tools; critic-gated rewrite loop, typed Pydantic contracts, BYOK
> Gemini Flash-Lite with mock mode for key-free demo.

## 3. Demo script (live, local, ~3 minutes)

1. **Mock first (30s):** `python main.py --mock "Compare NOOA vs LangChain and make a report"`
   — point at the printed plan: "the orchestrator formed the team."
   Open `output/mock-report.md`. Say clearly it's fake data, real flow.
2. **Show one class (60s):** open `agents.py`, ResearcherAgent.
   "Real-code methods are tools. The `...` method is the job — I
   never wrote the order of tool calls; the LLM decides inside the
   loop. Docstring is the prompt, `-> Report` is the contract."
3. **Real run (60s):** same command without `--mock`. Narrate:
   plan → research → write → critic score. If it 429s, that's your
   resilience talking point (below), not a failure to hide.
4. **Close (30s):** roadmap — CoderAgent sandboxed, checkpoint/resume,
   Docker BYOK packaging. "Docs folder explains the design and the
   trade-offs."

## 4. Likely interview Q&A

**What is an agent, vs a chatbot?**
A chatbot replies with text. An agent is an LLM in a loop with tools:
it decides a step, calls a tool, observes, decides again. The loop
plus tools is the whole difference.

**Why a swarm instead of one agent with all the tools?**
One brain with every tool gets confused, expensive and risky — more
tools in context, longer loops, and a researcher that can also write
files. Specialists have small toolboxes and focused prompts, so each
loop is shorter and easier to debug. Trade-off: more LLM calls and
more moving parts, which is why the orchestrator and contracts exist.

**What does NOOA give you, and what did you write?**
NOOA gives the base `Agent` class and runtime: inheriting it makes
my class an agent, `...` methods become LLM jobs, docstrings are
prompts, type annotations are contracts. There are no prebuilt
specialists — I wrote the Researcher, Writer, Critic and
Orchestrator classes, their tools, and the contracts. NOOA is the
framework; the swarm is the product.

**How is this different from LangChain?**
Same underlying loop. In LangChain I define `@tool` functions, pass
them in a list, write prompt templates and an output parser. In NOOA
the tools are methods on the class, the docstring is the prompt, and
the return-type annotation is the parser. Python's OOP *is* the
abstraction, so there's less framework-specific wiring.

**How do agents communicate?**
Only through the orchestrator, via typed contracts. Researcher
returns a `Report`, Writer turns it into a `Document`, Critic returns
a `Review` with a score. No free-form chat between agents — typed
hand-offs are debuggable and testable.

**What if the output is bad?**
The Critic scores against the goal; below 7, its problems and fix
instructions go back to the Writer for one rewrite. Deterministic
checks (length, headings, sources present) run free inside the
critic's `score_against` tool; the LLM adds judgement on top.
Honest limit: one retry, and the critic is the same class of model,
so it can miss things — that's where evals come in.

**What if the API rate-limits you mid-run?**
Right now: the run fails, and I'd rather say that than pretend
otherwise. The designed fix is phase 2: checkpoint after every step
to `state.json`, backoff-and-retry on 429/503, stop cleanly on daily
quota, and `--resume` from the first unfinished step so finished
work is never re-run or re-billed. Prevention too: Flash-Lite's
generous free tier, capped loops, and call pacing.

**How do you control cost?**
Model choice first: Flash-Lite, because a run is 8–20 calls and
free-tier limits are the real budget. Then capped searches per job,
one critic retry, least-privilege tools (shorter contexts), and mock
mode for development so testing costs zero quota. Model routing —
cheap model for Writer, stronger for Orchestrator — is the next lever.

**Is it safe? The model writes code in NOOA, right?**
Yes, NOOA's CodeAct strategy executes LLM-generated Python with
access to the agent object, and it's research software. So the MVP
gives agents no code-execution, shell or general file tools at all:
the only write path is the Writer's `save_document`, locked to
`output/` with path traversal rejected, and page reading has timeouts
and size caps. The future CoderAgent only touches a sandboxed folder.
Least privilege is the main defence; guardrails are not containment.

**How do you test an agent?**
Split what's deterministic from what's not. Contracts, the writer's
folder lock, and the critic's deterministic checks have normal unit
tests. Mock mode runs the whole swarm end-to-end with fake jobs, so
the flow is tested with no key and no network — 4 tests, all passing.
For the LLM jobs themselves, the next step is evals: a fixed set of
goals, scored on sources cited, format, and critic score, run after
every prompt change.

**Why Gemini Flash-Lite? Why BYOK? Why local?**
Flash-Lite's free tier fits a swarm's call volume; Flash's doesn't.
BYOK + local means no server cost, nobody burns my quota, and anyone
can clone it and run it with their own key — Docker packaging is
phase 2. A public deployment would also mean strangers running an
agent on my server, which is a security problem I don't need yet.

**What would you build next?**
CoderAgent in a sandbox, checkpoint/resume with backoff, then evals
and model routing. After that, parallel sub-agents — with worktrees
if they touch code.

**What did you learn / what was hard?**
That the framework is the easy part. The real design questions were
organisational: who talks to whom, what each agent is *not* allowed
to do, where judgement ends and deterministic code begins, and what
happens when the API says no. Also small real-API surprises — NOOA's
`llm` is a read-only property — which is why I test wiring early.

## 5. Limitations and trade-offs (say these before they ask)

- **No live run yet in the repo history:** verified via mock mode,
  wiring tests with a fake key, and the official NOOA docs. First
  real run may need pacing tweaks for 429s.
- **Sequential, not parallel:** specialists run one after another.
  Simpler and quota-friendly; slower than a parallel swarm.
- **Search quality:** DuckDuckGo instant answers are thin compared to
  a real search API; the Researcher is only as good as its sources.
- **Critic is fallible:** same model family judging itself; one retry
  cap means best-effort delivery, score reported honestly.
- **Generic within the toolbox:** new abilities need new tools or
  specialist classes; it cannot invent capabilities.
- **Latency/cost scale with calls:** every extra agent and retry is
  more seconds and more quota. That's the price of the team structure.

## 6. Cost, latency, rate limits — numbers to know

- One run ≈ **8–20 LLM calls** (plan, research loop, write, review,
  maybe one rewrite).
- Free-tier Flash is roughly **5 requests/min, ~20/day**; Flash-Lite
  roughly **10–15/min, ~500/day** (limits vary by project — check
  Google AI Studio for yours). On Flash, one good run could eat the
  day; that's the whole reason for Flash-Lite.
- Per-minute limits clear in about a minute (retry with backoff);
  daily quota resets at midnight Pacific (stop and resume tomorrow,
  or bring another key).
- Development cost is near zero because mock mode and tests need no key.

## 7. Security checklist for agents

- Least-privilege tools per specialist; no shell/code tools by default.
- Lock file writes to one folder; reject path traversal (tested).
- Timeouts and size caps on anything fetched from the web.
- Keys in `.env`, gitignored, never in code or screenshots.
- Treat web content as untrusted: a page can contain prompt injection
  ("ignore your instructions…"). Our Researcher only *reports* with
  sources and has no action tools, which limits the blast radius —
  the more action tools an agent has, the more this matters.
- Sandbox anything that executes generated code (phase 2 CoderAgent).

## 8. What to learn next

1. **Run it live, then break it:** real key, real goals, watch where
   the loop wastes calls. Add pacing/backoff when you see a 429.
2. **Evals:** 5–10 fixed goals, score them, track changes over time.
3. **CoderAgent + sandboxing:** Docker isolation, worktrees.
4. **Checkpoint/resume:** state files, idempotent steps.
5. **Model routing + token efficiency:** measure tokens per agent.
6. **MCP:** plug in a standard tool server instead of hand-writing tools.
7. **Read NOOA's source** (`src/nooa/`): how the metaclass finds `...`
   methods and runs CodeAct. Great interview depth.
8. **Compare frameworks hands-on:** rebuild the Researcher in
   LangChain/LangGraph and write up the differences honestly.

## Sources

- Official NOOA repo: https://github.com/NVIDIA-NeMo/labs-OO-Agents
- Gemini API keys / AI Studio: https://aistudio.google.com/apikey
- Our code and design: [01](01-framework-and-agents-basics.md) ·
  [02](02-swarm-design-and-interactions.md) · `../agents.py`,
  `../swarm.py`, `../tests/test_mvp.py`
