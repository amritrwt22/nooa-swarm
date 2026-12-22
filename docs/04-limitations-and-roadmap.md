# 04 — Limitations, Bottlenecks and Roadmap

This file tracks the gap between what we have and what we actually
want. Every phase should close some rows in the table in §3. Update
the status column as we go — this is our scoreboard.

Last updated: 2026-12-22 (MVP built, mock-verified, no live LLM run yet).

---

## 1. The end goal (what "actually orchestrating" means)

A generic swarm where the **orchestrator genuinely runs the show**,
not the developer's hardcoded pipeline:

```text
User goal (any goal within the toolbox)
   |
   v
OrchestratorAgent
   - understands the goal, makes a plan
   - EXECUTES its own plan dynamically, step by step
   - spawns only the specialists the goal needs (skips the rest)
   - runs independent steps in parallel, dependent steps in order
   - watches results and adapts: replan, retry the right agent,
     spawn an extra specialist, or stop early when good enough
   - handles failures: rate limit -> pace/backoff; quota -> checkpoint
     and resume later; agent crash -> retry or route around it
   |
   +--> ResearcherAgent   (web search/read)
   +--> CoderAgent        (sandboxed code build/fix/test)
   +--> WriterAgent       (reports, posts, summaries)
   +--> CriticAgent       (quality gate, can send work back to ANY agent)
   +--> future specialists (DataAgent, PlannerAgent, MCP tools...)
   |
   v
Finished, critic-checked deliverable + a trace of who did what,
how many LLM calls it took, and what it cost
```

Design principles that stay true at every phase:

- Each specialist = one class, tools bundled as methods, jobs as
  `...` methods. New ability = new tool or new class, once.
- Sub-agents never talk to each other; everything goes through the
  orchestrator.
- Least-privilege tools per specialist.
- Local-first, BYOK. Later: clone + Docker on your own laptop with
  your own key. No public server.
- Honest labelling: mock output says MOCK, unreviewed output says
  unreviewed, scores are reported as-is.

---

## 2. Actual flow right now (MVP, as built)

```text
python main.py "Compare NOOA vs LangChain and make a report"
   |
1. main.py: build Flash-Lite client from .env, create OrchestratorAgent
2. orchestrator.plan(goal)          LLM job -> Plan (printed)
3. spawn Researcher -> research()   LLM loops: search_web / read_page
                                    -> Report (typed contract)
4. spawn Writer + Critic
5. writer.write_report(report)      -> Document, saved to output/
6. critic.review(goal, document)    -> Review (score 0-10)
7. score < 7 -> Writer rewrites ONCE with critic feedback -> Critic again
8. FinalResult printed, LLM client closed
```

The uncomfortable truth (spotted by Amrit, 2026-12-22): **we, the
developers, control this workflow.** `swarm.py` hardcodes
researcher -> writer -> critic. The orchestrator only makes the
initial plan; the plan is printed but does not drive execution. If
the LLM planned different steps, Python would ignore them and run the
fixed pipeline anyway. Today the OrchestratorAgent is honestly a
**PlannerAgent with a fancy name**.

Why we built it this way anyway: reliability and quota. A fixed
pipeline cannot get lost, loop forever, or burn free-tier calls
deciding what to do next. It is a deliberate MVP trade-off, not the
destination.

---

## 3. Limitations and bottlenecks (the scoreboard)

| # | Limitation / bottleneck | Impact today | Fix lands in |
|---|---|---|---|
| 1 | **Orchestrator does not orchestrate.** Plan is printed, execution is a hardcoded pipeline in `swarm.py`. | Cannot skip unneeded agents, reorder, or adapt. "Generic" is only true for report-shaped goals. | Phase 2a |
| 2 | **Sequential only.** Every step `await`s the previous one. | Slow; independent work (e.g. researching two topics) cannot overlap. | Phase 2a |
| 3 | **Critic retry is dumb.** Score < 7 always re-runs Writer once, even if the real problem was thin research. | Wasted rewrite on bad material; or good writing thrown away. | Phase 2a |
| 4 | **No CoderAgent.** Swarm cannot build/fix code. | "Build me an expense tracker" demo impossible; toolbox is research+writing only. | Phase 2b |
| 5 | **Free API limits are the hard ceiling.** Gemini Flash-Lite free tier ≈ 10–15 requests/min, ~500/day (Flash ≈ 5/min, ~20/day). One run ≈ 8–20 LLM calls. | A few runs can hit per-minute limits (429) or daily quota; live demo in an interview could stall. | Phase 2c (pacing/backoff), ongoing |
| 6 | **No failure handling.** 429/quota/crash mid-run = run dies, finished work lost. | All-or-nothing runs; scary for live demos. | Phase 2c |
| 7 | **No checkpoint/resume.** State lives only in memory. | Cannot pause today, resume tomorrow after quota reset. | Phase 2c |
| 8 | **Weak-brain model.** Flash-Lite is fast/cheap but small; planning and critic judgement quality are capped. | Plans/reviews may be shallow; tool-calling reliability unproven until first live run. | Model routing, Phase 3 |
| 9 | **No live run yet.** Verified in `--mock` + wiring tests only (4 tests pass). | Real NOOA + Gemini tool-calling behaviour is still unknown. | Phase 1.5 (next) |
| 10 | **Researcher tools are thin.** DuckDuckGo instant answers + naive HTML stripping, 6000-char cap. | Many queries return little; JS-heavy pages read as junk; sources may be weak. | Phase 2/3 |
| 11 | **No memory across runs.** Every goal starts from zero. | Cannot build on yesterday's research; repeated quota spend. | Phase 3+ |
| 12 | **No trace/cost accounting.** We print steps but don't count calls/tokens/time per agent. | Cannot prove efficiency, tune pacing, or show metrics in interviews. | Phase 2c |
| 13 | **CLI only, no Docker yet.** Setup needs Python 3.12/3.13 + venv (NOOA requires >=3.12,<3.14). | Friction for anyone cloning it; "works on my Mac" risk. | Phase 2d |
| 14 | **Safety surface grows with power.** MVP is safe (no code exec, Writer locked to `output/`). CoderAgent + CodeAct change that. | Must sandbox before CoderAgent: isolated folder/container, no network, no secrets. | Phase 2b (gate) |
| 15 | **Single provider.** Gemini only via `.env`. | Provider outage/quota = full stop; no fallback key/model. | Phase 3 |

### Bottleneck #5 in detail — free API limits

This is the constraint that shapes everything:

- A swarm multiplies calls: plan (1) + researcher loop (several) +
  writer (1–2) + critic (1) + possible rewrite (2) ≈ **8–20 calls/run**.
- Flash-Lite free tier (~10–15/min, ~500/day) fits a normal run, but
  back-to-back runs or a chatty researcher loop can hit 429s.
- Flash free tier (~5/min, ~20/day) would be eaten by ~1–2 runs.
  That is why Flash-Lite is the default. (Limits vary by project and
  change often — check AI Studio for your own numbers.)
- Mitigations, in order: cap loops (already: ~4 searches), pace calls,
  backoff on 429, checkpoint so quota death loses nothing, cache
  repeated searches, model routing (cheap model for grunt work),
  BYOK so every user spends their own quota, mock mode for demos
  that don't need real answers.

---

## 4. Phase plan (what we build, in order)

### Phase 1 — MVP ✅ built 2026-12-22

- Orchestrator (plan only) + Researcher + Writer + Critic, CLI.
- Fixed pipeline execution, one critic rewrite, Flash-Lite BYOK.
- `--mock` mode, 4 key-free tests, docs 01–03.
- Verified: mock end-to-end. Not verified: live LLM run.

### Phase 1.5 — First live run (next)

- [ ] Amrit runs `--mock` on his Mac (uv + Python 3.12 venv).
- [ ] Free Gemini key into `.env`, first real run.
- [ ] Observe: Does Flash-Lite call tools reliably through NOOA?
      How many calls does a run actually take? Any 429s?
- [ ] Tune prompts/caps based on reality, not guesses.
- Exit criteria: one real report in `output/`, call count known.

### Phase 2a — True orchestration

Goal: the orchestrator executes its own plan.

- [ ] Dynamic step executor: loop over `plan.steps`, spawn the named
      agent, run the named job, pass outputs forward via a shared
      state dict. No hardcoded researcher->writer->critic.
- [ ] Skip logic: goals that don't need research don't spawn Researcher.
- [ ] Smarter critic loop: critic says *who* should redo work
      (researcher vs writer) and why; orchestrator routes accordingly,
      with a total retry budget.
- [ ] Parallel steps: independent steps run concurrently
      (`asyncio.gather`), respecting the rate-limit pacer.
- [ ] Plan validation: reject/repair plans naming unknown agents/jobs
      instead of crashing.
- Exit criteria: two different goal shapes (report goal vs
  summarise-only goal) take visibly different paths through the swarm,
  chosen by the orchestrator, not by us.

### Phase 2b — CoderAgent (sandboxed)

- [ ] `CoderAgent` class: `read_file`, `write_file`, `list_files`,
      `run_code`, `run_tests` — locked to a sandbox workspace folder.
- [ ] Jobs: `build(spec) -> CodeResult`, `fix_bug(description)`.
- [ ] Safety gate before merge: no network in sandbox, no access
      outside workspace, timeouts on code runs, path-traversal tests
      like Writer's.
- [ ] Demo goal: "Build a small Python expense tracker with README"
      -> Coder + Critic (+ Writer for README polish).
- Exit criteria: expense-tracker demo runs, tests pass, sandbox
  escape attempts in tests fail.

### Phase 2c — Resilience + accounting

- [ ] Checkpoint after every step to `runs/<run_id>/state.json`.
- [ ] Error classification: 429/503 -> exponential backoff + jitter,
      honour Retry-After; daily quota -> stop cleanly, keep partial
      results, offer resume.
- [ ] `--resume <run_id>`: continue from first unfinished step only.
- [ ] Rate pacer: space LLM calls under Flash-Lite per-minute limits.
- [ ] Graceful degradation: critic unreachable -> deliver marked
      "unreviewed"; researcher fails -> writer works from goal only,
      labelled as such.
- [ ] Trace: per-agent calls, tokens (if reported), wall time, saved
      with the run and printed at the end.
- Exit criteria: kill quota mid-run (or simulate 429) and the run
  pauses/resumes without losing finished steps or crashing.

### Phase 2d — Packaging

- [ ] Dockerfile + docker-compose: clone, add `.env`, `docker compose up`.
- [ ] README quickstart updated for Docker + local paths.
- Exit criteria: fresh clone runs mock + real modes via Docker.

### Phase 3 — Demo, portfolio, polish

- [ ] Record 60–90s demo video (mock for flow, real run for proof).
- [ ] GitHub repo public: README, docs 01–04, architecture diagram.
- [ ] Resume bullet + LinkedIn post draft (Amrit approves before posting).
- [ ] Model routing: stronger model for Orchestrator/Critic,
      Flash-Lite for Writer/Researcher grunt work — if quota allows.
- [ ] Better research tools if Phase 1.5 shows DuckDuckGo is too thin.
- Exit criteria: link on resume, live local demo rehearsed.

### Later / maybe

- PlannerAgent as its own class, DataAgent (CSV/analysis),
  memory across runs, MCP tool plug-ins, small web UI showing the
  swarm live, second provider fallback, evals suite (fixed goals,
  scored outputs) to prove quality changes.

---

## 5. How to use this file

- Starting a phase: pick its checklist, work top to bottom.
- Finishing a fix: update the table in §3 (strike through or mark
  done with date) and tick the phase checklist.
- New limitation discovered: add a row immediately, even if the fix
  is "later". Honest scoreboard > pretty story — especially in
  interviews, where "here's what it can't do yet and my plan" is a
  strong answer.

Related: [02 — Design and interactions](02-swarm-design-and-interactions.md)
· [03 — Interview and concepts](03-interview-and-concepts.md)
