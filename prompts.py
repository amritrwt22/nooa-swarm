"""prompts.py — the single tunable place for prompts and budgets.

Hybrid prompt architecture (see docs/02, "Prompt architecture"):

- ``agents.py`` docstrings are the stable base: each agent's role and
  each job's definition (the *job description*). NOOA reads them as
  prompts, and they rarely change.
- This file holds everything that should be tunable without touching
  agent logic: depth presets (budget caps), quality standards, and
  the per-run instruction text (today's *task brief*).
- ``swarm.py`` builds instructions from here + the chosen preset +
  the user's goal/audience, and passes them explicitly to each job.

Balance we want: not too much restriction, not too much freedom.
The user controls intent (goal, --audience, --depth); the system
controls budget (the caps below). Presets are sized so a normal run
stays under the Gemini Flash-Lite free-tier limit of ~15 LLM
calls/minute. Failure handling / retry-after-a-minute is phase 2c,
deliberately not here yet.
"""

from dataclasses import dataclass

# Neutral default. The old "a beginner developer" default was a hidden
# assumption the user never asked for — audience now comes from the
# goal wording or --audience, and falls back to this.
DEFAULT_AUDIENCE = "a technical reader"

# Free-tier ceiling we design around (Gemini Flash-Lite, per project).
MAX_CALLS_PER_MINUTE = 15


@dataclass(frozen=True)
class DepthPreset:
    """Budget + quality bar for one depth level.

    Caps are the contract: instructions tell agents to stay inside
    them, and the Critic's deterministic checks measure against them.
    """

    name: str
    max_searches: int
    min_sources: int
    min_key_points: int
    target_words: int
    require_table_if_comparison: bool
    require_diagram: bool
    estimated_max_calls: int  # plan + researcher loop + writer + critic (+rewrite)


DEPTH_PRESETS: dict[str, DepthPreset] = {
    "brief": DepthPreset(
        name="brief",
        max_searches=2,
        min_sources=2,
        min_key_points=3,
        target_words=400,
        require_table_if_comparison=False,
        require_diagram=False,
        estimated_max_calls=7,
    ),
    "standard": DepthPreset(
        name="standard",
        max_searches=4,
        min_sources=3,
        min_key_points=6,
        target_words=800,
        require_table_if_comparison=True,
        require_diagram=False,
        estimated_max_calls=11,
    ),
    "detailed": DepthPreset(
        name="detailed",
        max_searches=6,
        min_sources=5,
        min_key_points=10,
        target_words=1200,
        require_table_if_comparison=True,
        require_diagram=True,
        estimated_max_calls=14,
    ),
}

DEFAULT_DEPTH = "standard"


def get_preset(depth: str) -> DepthPreset:
    """Look up a preset by name, with a helpful error."""
    try:
        return DEPTH_PRESETS[depth]
    except KeyError:
        raise ValueError(
            f"Unknown depth {depth!r}. Choose one of: "
            f"{', '.join(sorted(DEPTH_PRESETS))}"
        ) from None


def is_comparison(goal: str) -> bool:
    """Does this goal ask to compare things? Drives the table rule."""
    lowered = goal.lower()
    return any(
        word in lowered
        for word in ("compare", "comparison", " vs ", " vs.", "versus",
                     "difference between", "which is better")
    )


# ---------------------------------------------------------------------------
# Instruction builders. swarm.py calls these per run; the returned text
# is passed explicitly as the job's `instructions` argument, on top of
# the agent's base docstring.
# ---------------------------------------------------------------------------

def orchestrator_instructions(preset: DepthPreset) -> str:
    return (
        f"Depth preset: {preset.name}. Keep the plan to 3 steps or fewer "
        f"and design it to stay under {MAX_CALLS_PER_MINUTE} LLM calls "
        f"in total (this preset budgets ~{preset.estimated_max_calls}). "
        "Use only: researcher, writer, critic."
    )


def researcher_instructions(preset: DepthPreset, goal: str) -> str:
    return (
        f"Depth preset: {preset.name}. Goal: {goal}\n"
        f"- At most {preset.max_searches} searches. Stop searching once "
        "you have enough; every extra search costs quota.\n"
        f"- Read at least {preset.min_sources} distinct sources with "
        "read_page before writing your report. One source is not research.\n"
        "- Prefer primary sources (official docs/repos) over blogs.\n"
        f"- Return at least {preset.min_key_points} concrete key points, "
        "structured per topic if the goal compares things.\n"
        "- Only cite URLs you actually read. Never invent facts or URLs.\n"
        "- Note disagreements or gaps between sources in the summary."
    )


def writer_instructions(preset: DepthPreset, audience: str, goal: str) -> str:
    lines = [
        f"Depth preset: {preset.name}. Goal: {goal}",
        f"Audience: {audience}. Write for exactly that audience — "
        "do not assume beginner or expert beyond what the goal/audience says.",
        f"Length: about {preset.target_words} words. A half-page report "
        "for a standard/detailed goal is a failure, not brevity.",
        "Structure: title, TL;DR (2-3 sentences), one section per major "
        "topic, strengths/weaknesses or trade-offs, a verdict or "
        "recommendation, then a Sources section.",
        "Use markdown properly: headings, bullet lists where they help, "
        "and short paragraphs.",
        "Use only the material given. Do not invent facts or sources. "
        f"List at least {preset.min_sources} source URLs from the "
        "material in the Sources section.",
    ]
    if preset.require_table_if_comparison and is_comparison(goal):
        lines.append(
            "This is a comparison goal: a markdown comparison table is "
            "MANDATORY (rows = criteria, columns = the things compared)."
        )
    if preset.require_diagram:
        lines.append(
            "Include one Mermaid diagram (```mermaid fenced block) showing "
            "the architecture/flow being discussed, where it genuinely helps."
        )
    return "\n".join(f"- {line}" for line in lines)


def critic_instructions(preset: DepthPreset, goal: str) -> str:
    lines = [
        f"Depth preset: {preset.name}. Goal: {goal}",
        "Call score_against(goal, result, depth) for deterministic checks "
        "and take failures seriously — do not give 9/10 to a report that "
        "fails them.",
        f"Quality bar: about {preset.target_words} words, clear headings, "
        f"at least {preset.min_sources} cited sources, concrete claims "
        "backed by the research material.",
        "Penalise: too short, vague filler, missing structure, invented "
        "claims, uncited assertions.",
    ]
    if preset.require_table_if_comparison and is_comparison(goal):
        lines.append(
            "Comparison goal: no comparison table = major problem, "
            "score below 7."
        )
    if preset.require_diagram:
        lines.append("Detailed depth: no Mermaid diagram = problem.")
    lines.append(
        "List concrete problems and specific fix instructions the writer "
        "can act on in one rewrite."
    )
    return "\n".join(f"- {line}" for line in lines)