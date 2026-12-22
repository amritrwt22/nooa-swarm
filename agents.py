"""agents.py — the specialist agent classes. This is the heart of the swarm.

How to read this file (the NOOA idea in one page):

- Each specialist is ONE Python class inheriting NOOA's base `Agent`.
  Inheriting `Agent` is what makes the class an agent.
- Normal methods with real code = TOOLS. Deterministic Python.
  The LLM may call them while doing a job. We never write the order.
- Methods with a `...` body = JOBS (agentic methods). NOOA hands these
  to the LLM at runtime: docstring = prompt, type hints = contract.
  Inside the job, the LLM loops and decides which tools to call.
- A class can have several jobs sharing the same tools.
- Each specialist only has ITS OWN tools (least privilege):
  Researcher cannot write files, Writer cannot browse, Critic only judges.

The model is passed when we create the object: ResearcherAgent(llm=llm).
(NOOA also allows `class ResearcherAgent(Agent, llm=llm)`; passing it at
creation keeps this file importable for --mock mode and tests.)

CoderAgent is deliberately NOT here yet — phase 2 (see docs/02).
"""

import json
import re
import urllib.parse
import urllib.request
from pathlib import Path

from contracts import Document, Plan, Report, Review

try:
    from nooa import Agent

    NOOA_AVAILABLE = True
except ImportError:  # --mock mode and tests still work without NOOA installed
    Agent = object  # type: ignore[assignment,misc]
    NOOA_AVAILABLE = False


def _init_agent(obj, llm) -> None:
    """Hand the LLM client to NOOA's Agent base, if we have one."""
    obj._llm_client = llm  # NOOA's own `llm` is a read-only property
    if NOOA_AVAILABLE and llm is not None:
        Agent.__init__(obj, llm=llm)
    # No llm (mock/tests): skip NOOA init. Deterministic tools still
    # work as plain methods; agentic `...` jobs need a real client.


# ---------------------------------------------------------------------------
# 1. ResearcherAgent — fresh information from the web
# ---------------------------------------------------------------------------
class ResearcherAgent(Agent):
    """You are a careful research agent. Prefer primary sources,
    check more than one source, and never invent facts or URLs.
    Only cite URLs you actually read with read_page."""

    def __init__(self, llm=None):
        _init_agent(self, llm)

    # -- Tool: real code. The LLM calls this when it needs to search. --
    def search_web(self, query: str) -> list[dict]:
        """Search the web. Returns a list of {title, url, snippet}."""
        url = "https://api.duckduckgo.com/?" + urllib.parse.urlencode(
            {"q": query, "format": "json", "no_html": 1}
        )
        with urllib.request.urlopen(url, timeout=15) as resp:
            data = json.load(resp)

        results = []
        if data.get("AbstractURL"):
            results.append(
                {
                    "title": data.get("Heading", query),
                    "url": data["AbstractURL"],
                    "snippet": data.get("AbstractText", ""),
                }
            )

        def walk(items):
            for item in items:
                if "Topics" in item:
                    walk(item["Topics"])
                elif item.get("FirstURL"):
                    results.append(
                        {
                            "title": item.get("Text", "")[:80],
                            "url": item["FirstURL"],
                            "snippet": item.get("Text", ""),
                        }
                    )

        walk(data.get("RelatedTopics", []))
        return results[:8]

    # -- Tool: real code, with timeout + size caps for safety. --
    def read_page(self, url: str) -> str:
        """Fetch a web page and return its readable text (first 6000 chars)."""
        if not url.startswith(("https://", "http://")):
            raise ValueError(f"Only http(s) URLs are allowed: {url!r}")
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read(200_000)  # never download more than ~200 KB
        html = raw.decode("utf-8", errors="ignore")
        text = re.sub(r"<script.*?</script>|<style.*?</style>", " ", html, flags=re.S)
        text = re.sub(r"<[^>]+>", " ", text)
        return re.sub(r"\s+", " ", text).strip()[:6000]

    # -- Jobs: `...` body = the LLM figures out the tool calls itself. --
    async def research(self, topic: str) -> Report:
        """Research the topic using your tools. Search first, then read
        the most relevant pages. Cross-check claims across sources.
        Keep it focused: at most ~4 searches. Return a report whose
        sources are only URLs you actually read."""
        ...

    async def compare(self, a: str, b: str) -> Report:
        """Compare A and B using your tools: research both, then return
        a report covering where each is stronger and who should pick which."""
        ...


# ---------------------------------------------------------------------------
# 2. WriterAgent — turns raw material into a finished document
# ---------------------------------------------------------------------------
class WriterAgent(Agent):
    """You are a clear, honest writer. Use only the material given to
    you; do not invent facts or sources. Write in markdown."""

    def __init__(self, llm=None, output_dir: str | Path = "output"):
        _init_agent(self, llm)
        self.output_dir = Path(output_dir)

    # -- Tool: the ONLY place in the MVP that writes files, and only
    #    inside output_dir. Path traversal ("../etc") is rejected. --
    def save_document(self, name: str, content: str) -> str:
        """Save a markdown document inside the output folder. Returns the path."""
        slug = re.sub(r"[^a-z0-9]+", "-", Path(name).stem.lower()).strip("-")
        if not slug:
            raise ValueError(f"Bad document name: {name!r}")
        self.output_dir.mkdir(parents=True, exist_ok=True)
        path = (self.output_dir / f"{slug}.md").resolve()
        if self.output_dir.resolve() not in path.parents:
            raise ValueError("Refusing to write outside the output folder")
        path.write_text(content, encoding="utf-8")
        return str(path)

    def read_document(self, name: str) -> str:
        """Read back a document previously saved in the output folder."""
        slug = re.sub(r"[^a-z0-9]+", "-", Path(name).stem.lower()).strip("-")
        path = (self.output_dir / f"{slug}.md").resolve()
        if self.output_dir.resolve() not in path.parents:
            raise ValueError("Refusing to read outside the output folder")
        return path.read_text(encoding="utf-8")

    # -- Job --
    async def write_report(
        self, material: str, audience: str = "a beginner developer"
    ) -> Document:
        """Turn the research material into a polished markdown report for
        the audience: title, short summary, key points, and a Sources
        section listing the source URLs from the material. Then call
        save_document to save it, and return the Document with
        saved_path set to the path save_document returned."""
        ...


# ---------------------------------------------------------------------------
# 3. CriticAgent — quality gate. Judgement only, no external tools.
# ---------------------------------------------------------------------------
class CriticAgent(Agent):
    """You are a strict but fair reviewer. Judge the result against the
    goal. Penalise missing sources, invented claims and vagueness."""

    def __init__(self, llm=None):
        _init_agent(self, llm)

    # -- Tool: deterministic checks the LLM (or we) can run for free. --
    def score_against(self, goal: str, result: str) -> dict:
        """Run simple deterministic quality checks. Returns {score, checks}."""
        checks = {
            "long_enough": len(result) >= 400,
            "has_headings": result.count("#") >= 2,
            "has_sources": "http" in result,
            "mentions_goal_words": any(
                w.lower() in result.lower()
                for w in re.findall(r"[A-Za-z]{4,}", goal)
            ),
        }
        score = round(10 * sum(checks.values()) / len(checks))
        return {"score": score, "checks": checks}

    # -- Job --
    async def review(self, goal: str, result: str) -> Review:
        """Review the result against the goal. You may call score_against
        for deterministic checks, but use your own judgement for the
        final score. List concrete problems and fix instructions."""
        ...


# ---------------------------------------------------------------------------
# 4. OrchestratorAgent — the manager. Spawns specialists, never does
#    their jobs itself. Sub-agents only talk through the orchestrator.
# ---------------------------------------------------------------------------
SPECIALISTS = {
    "researcher": ResearcherAgent,
    "writer": WriterAgent,
    "critic": CriticAgent,
    # "coder": CoderAgent,   # phase 2 — see docs/02
}


class OrchestratorAgent(Agent):
    """You are the orchestrator of a small agent swarm. You plan which
    specialists a goal needs; you never do their work yourself.
    Available specialists: researcher (web research), writer (reports),
    critic (quality review)."""

    def __init__(self, llm=None, output_dir: str | Path = "output"):
        _init_agent(self, llm)
        self.output_dir = Path(output_dir)

    # -- Tools: real code --
    def list_agents(self) -> list[str]:
        """List the specialist agents available to spawn."""
        return sorted(SPECIALISTS)

    def spawn(self, agent_name: str):
        """Create a specialist object. Its tools come bundled in its class."""
        if agent_name not in SPECIALISTS:
            raise ValueError(
                f"Unknown agent {agent_name!r}. Available: {self.list_agents()}"
            )
        cls = SPECIALISTS[agent_name]
        if cls is WriterAgent:
            return cls(llm=self._llm_client, output_dir=self.output_dir)
        return cls(llm=self._llm_client)

    # -- Job: planning is judgement, so the LLM does it. --
    async def plan(self, goal: str) -> Plan:
        """Break the goal into steps using only these specialists:
        researcher, writer, critic. A typical report goal is:
        researcher researches, writer writes the report, critic reviews.
        Keep the plan to 3 steps or fewer."""
        ...
