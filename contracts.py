"""contracts.py — typed shapes that agents must return.

These are NOT agents. They are Pydantic models: the "contract" part of
NOOA. When an agentic method says `-> Report`, the LLM's answer is
checked against this shape, so the rest of the program can trust it.

LangChain comparison: like defining a Pydantic output parser, except
here the return-type annotation on the method IS the parser.
"""

from pydantic import BaseModel, Field


class PlanStep(BaseModel):
    agent: str = Field(description="Specialist name: researcher, writer or critic")
    job: str = Field(description="Which job that specialist should do")
    input: str = Field(description="What to pass to that job")


class Plan(BaseModel):
    goal: str
    steps: list[PlanStep]


class Report(BaseModel):
    topic: str
    summary: str
    key_points: list[str]
    sources: list[str] = Field(
        default_factory=list, description="URLs the researcher actually read"
    )


class Document(BaseModel):
    title: str
    content: str = Field(description="Full markdown content")
    saved_path: str = Field(default="", description="Where save_document wrote it")


class Review(BaseModel):
    score: int = Field(ge=0, le=10, description="Overall quality, 0-10")
    problems: list[str] = Field(default_factory=list)
    fix_instructions: str = ""


class FinalResult(BaseModel):
    goal: str
    deliverable_path: str
    agents_used: list[str]
    review_score: int
    mock: bool = False
