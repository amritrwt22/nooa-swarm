"""Tests that need no API key and no network. Run: pytest -q"""

import asyncio
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from agents import CriticAgent, WriterAgent  # noqa: E402
from contracts import Plan, PlanStep, Report, Review  # noqa: E402
from swarm import MockOrchestrator, run_swarm  # noqa: E402


def test_contracts_validate():
    report = Report(topic="t", summary="s", key_points=["a"], sources=[])
    assert report.topic == "t"
    with pytest.raises(Exception):
        Review(score=99)  # score must be 0-10
    plan = Plan(goal="g", steps=[PlanStep(agent="writer", job="write_report", input="x")])
    assert plan.steps[0].agent == "writer"


def test_writer_only_writes_inside_output(tmp_path):
    writer = WriterAgent(output_dir=tmp_path)
    path = writer.save_document("../../etc/evil", "hello")
    assert Path(path).parent == tmp_path.resolve()
    assert Path(path).read_text() == "hello"
    assert writer.read_document("evil") == "hello"


def test_critic_deterministic_checks():
    critic = CriticAgent()
    good = "# Title\n\n## Summary\n" + "LangChain comparison " * 40 + "https://x.dev"
    assert critic.score_against("Compare LangChain", good)["score"] >= 7
    assert critic.score_against("Compare LangChain", "short")["score"] < 7


def test_mock_swarm_end_to_end(tmp_path):
    orchestrator = MockOrchestrator(output_dir=tmp_path)
    result = asyncio.run(
        run_swarm("Compare NOOA vs LangChain and make a report",
                  orchestrator, mock=True)
    )
    assert result.mock is True
    assert result.agents_used == ["researcher", "writer", "critic"]
    saved = Path(result.deliverable_path)
    assert saved.exists()
    assert "MOCK" in saved.read_text()
