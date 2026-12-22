"""main.py — the CLI. Give the swarm a goal, get a report in output/.

    python main.py --mock "Compare NOOA vs LangChain and make a report"
    python main.py "Compare NOOA vs LangChain and make a report"   # real, BYOK
"""

import argparse
import asyncio
import sys
from pathlib import Path

# Make sibling modules importable no matter where we are run from.
sys.path.insert(0, str(Path(__file__).parent))

from agents import OrchestratorAgent  # noqa: E402
from swarm import MockOrchestrator, run_swarm  # noqa: E402


async def amain(args) -> int:
    print(f"Goal: {args.goal}")
    if args.mock:
        print("Mode: MOCK (fake data, no API key, no network)")
        orchestrator = MockOrchestrator(output_dir=args.output_dir)
        result = await run_swarm(args.goal, orchestrator, args.audience, mock=True)
    else:
        from config import make_llm

        llm = make_llm()
        try:
            orchestrator = OrchestratorAgent(llm=llm, output_dir=args.output_dir)
            result = await run_swarm(args.goal, orchestrator, args.audience)
        finally:
            await llm.aclose()  # release client resources (NOOA docs)

    print("\nDone ✅")
    print(f"  Report:       {result.deliverable_path}")
    print(f"  Agents used:  {', '.join(result.agents_used)}")
    print(f"  Critic score: {result.review_score}/10")
    if result.mock:
        print("  (MOCK run — report content is fake, flow is real.)")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="NOOA generic swarm (MVP)")
    parser.add_argument("goal", help='e.g. "Compare NOOA vs LangChain and make a report"')
    parser.add_argument("--mock", action="store_true",
                        help="fake deterministic run, no API key needed")
    parser.add_argument("--output-dir", default="output")
    parser.add_argument("--audience", default="a beginner developer")
    return asyncio.run(amain(parser.parse_args()))


if __name__ == "__main__":
    raise SystemExit(main())
