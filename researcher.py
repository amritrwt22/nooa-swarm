"""
researcher.py — our first specialist agent class.

Idea:
- We write this class ONCE.
- Normal methods with real code = tools (search_web, read_page).
- The method with `...` = the job. The LLM decides which tools
  to call, in what order, inside its loop. We do NOT write that order.

Setup (on your Mac, later):
    uv init swarm-demo && cd swarm-demo
    uv add nooa
    uv add "nooa[cli]"
    uv run nooa connect          # choose a model, alias it "my-model"
    uv run python researcher.py
"""

import asyncio
import json
import re
import urllib.parse
import urllib.request

from pydantic import BaseModel

from nooa import Agent
from nooa.unifiedllm import get_llm_client

# The model this agent will think with (configured via `nooa connect`).
llm = get_llm_client("my-model")


# ---- Typed contract: what research() MUST return ---------------------------
class Report(BaseModel):
    topic: str
    summary: str
    key_points: list[str]
    sources: list[str]  # URLs the agent actually read


# ---- The specialist agent class --------------------------------------------
class ResearcherAgent(Agent, llm=llm):
    """You are a careful research agent. Prefer primary sources,
    check more than one source, and never invent facts or URLs."""

    # -- Tool 1: normal Python method. The LLM can call this. --
    def search_web(self, query: str) -> list[dict]:
        """Search the web and return a list of {title, url, snippet}."""
        url = "https://api.duckduckgo.com/?" + urllib.parse.urlencode(
            {"q": query, "format": "json", "no_html": 1}
        )
        with urllib.request.urlopen(url, timeout=15) as resp:
            data = json.load(resp)

        results = []
        for item in data.get("RelatedTopics", []):
            if "FirstURL" in item:
                results.append(
                    {
                        "title": item.get("Text", "")[:80],
                        "url": item["FirstURL"],
                        "snippet": item.get("Text", ""),
                    }
                )
        return results[:8]

    # -- Tool 2: normal Python method. The LLM can call this too. --
    def read_page(self, url: str) -> str:
        """Fetch a web page and return its readable text (first 6000 chars)."""
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            html = resp.read().decode("utf-8", errors="ignore")
        text = re.sub(r"<script.*?</script>|<style.*?</style>", " ", html, flags=re.S)
        text = re.sub(r"<[^>]+>", " ", text)
        return re.sub(r"\s+", " ", text).strip()[:6000]

    # -- The JOB: empty body (`...`) = LLM-driven agentic loop. --
    async def research(self, topic: str) -> Report:
        """Research the topic using your tools. Search first, then read
        the most relevant pages. Cross-check claims across sources.
        Return a report whose sources are only URLs you actually read."""
        ...


# ---- How the orchestrator (or we) would use it ------------------------------
async def main() -> None:
    researcher = ResearcherAgent()  # make the object; tools come with it
    try:
        report = await researcher.research("NOOA vs LangChain for beginners")
        print(report.model_dump_json(indent=2))
    finally:
        await llm.aclose()


if __name__ == "__main__":
    asyncio.run(main())
