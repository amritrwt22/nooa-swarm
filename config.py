"""config.py — BYOK model setup. Your key, your quota, your laptop.

Two supported ways to connect a model (both verified against the
official NOOA repo, https://github.com/NVIDIA-NeMo/labs-OO-Agents):

A) Direct (default here): CompletionClient pointed at Gemini's
   OpenAI-compatible endpoint. NOOA's own Google preset uses exactly
   this endpoint with the GEMINI_API_KEY environment variable.
   Model names get an "openai/" prefix because the endpoint speaks the
   OpenAI Chat Completions format; the prefix is not sent to Google.

B) Alias: run `nooa connect` once (needs the nooa[cli] extra), save an
   alias like "my-model", then set MODEL_ALIAS=my-model in .env and we
   load it with get_llm_client("my-model") — the path in researcher.py.
"""

import os
from pathlib import Path

GEMINI_OPENAI_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/openai"
DEFAULT_MODEL = "gemini-3.5-flash-lite"  # Flash-Lite: generous free tier


def load_dotenv(path: str | Path = ".env") -> None:
    """Tiny .env loader (KEY=value lines) so we need no extra dependency."""
    p = Path(path)
    if not p.exists():
        return
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip("'\""))


def make_llm():
    """Build the LLM client from .env / environment. Raises with help text."""
    load_dotenv()
    from nooa.unifiedllm import CompletionClient, get_llm_client

    alias = os.environ.get("MODEL_ALIAS", "").strip()
    if alias:
        return get_llm_client(alias)

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise SystemExit(
            "No GEMINI_API_KEY found.\n"
            "  1. Get a free key: https://aistudio.google.com/apikey\n"
            "  2. cp .env.example .env  and paste the key into .env\n"
            "  3. Run again. (Or try `python main.py --mock \"...\"` first —\n"
            "     mock mode needs no key at all.)"
        )

    model = os.environ.get("MODEL", DEFAULT_MODEL).strip()
    return CompletionClient(
        model=f"openai/{model}",
        api_base=os.environ.get("API_BASE", GEMINI_OPENAI_ENDPOINT),
        api_key=api_key,
        max_tokens=8192,
    )
