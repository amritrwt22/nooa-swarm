# Docs

Explainer docs for the swarm, written after the MVP was built so they
describe the real code.

1. [01 — Framework and agents basics](01-framework-and-agents-basics.md)
   Agent loop, tools, orchestrator/sub-agents/swarm, the NOOA base
   `Agent` class, `...` jobs vs tool methods, BYOK model setup,
   LangChain vs NOOA, safety.
2. [02 — Swarm design and interactions](02-swarm-design-and-interactions.md)
   The product design as built: classes, tools, jobs, contracts,
   relations diagram, step-by-step flow incl. the critic rewrite loop
   and mock mode, deployment and resilience decisions, roadmap.
3. [03 — Interview and concepts](03-interview-and-concepts.md)
   Glossary, 30s/2min pitches, demo script, likely interview Q&A,
   limitations, cost/rate limits, security, what to learn next.
4. [04 — Limitations and roadmap](04-limitations-and-roadmap.md)
   The end goal (true orchestration), actual flow today, honest
   limitations/bottlenecks scoreboard (incl. free API limits), and
   the phase-by-phase plan to close the gap.

Start with the root [README](../README.md) to run it.
