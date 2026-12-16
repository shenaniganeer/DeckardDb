"""Answers a game question through Gemini with the state file as context (records/decisions.md,
"Parsing is local and only chat questions go to Gemini").

`deckard-ask` reads the question on stdin and prints the answer. The portal's chat route runs it
with the key from `.env` in GEMINI_API_KEY.
"""

import os
import re
import sys
from pathlib import Path

from deckard import settings, store

PROMPT = Path(__file__).parent / "data" / "chat_prompt.md"


def contents(question: str, state: str) -> str:
    """The message sent to Gemini: the state file, then the question."""
    return f"State file:\n\n{state}\n\nQuestion: {question}"


NEWEST = "newest"     # settings.toml value: the newest Gemini Flash model the key offers
_FLASH = re.compile(r"models/gemini-(\d+(?:\.\d+)*)-flash")


def newest_flash(names: list[str]) -> str:
    """The highest-numbered plain Flash model among the API's model names; Lite, image and
    preview models are other products."""
    found = {tuple(map(int, m[1].split("."))): n.removeprefix("models/")
             for n in names if (m := _FLASH.fullmatch(n))}
    if not found:
        raise RuntimeError(f"no Gemini Flash model among the {len(names)} models the key offers")
    return found[max(found)]


def ask(question: str, state: str, model: str, key: str) -> str:
    from google import genai
    from google.genai import types
    client = genai.Client(api_key=key)
    if model == NEWEST:
        model = newest_flash([m.name for m in client.models.list()
                              if "generateContent" in (m.supported_actions or [])])
    reply = client.models.generate_content(
        model=model, contents=contents(question, state),
        config=types.GenerateContentConfig(system_instruction=PROMPT.read_text(encoding="utf-8")))
    return reply.text


def main(argv=None) -> int:
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        print("GEMINI_API_KEY is not set; put it in .env", file=sys.stderr)
        return 2
    question = sys.stdin.read().strip()
    if not question:
        print("no question on stdin", file=sys.stderr)
        return 2
    state = store.STATE.read_text(encoding="utf-8") if store.STATE.exists() else "(no items read yet)"
    sys.stdout.reconfigure(encoding="utf-8")
    print(ask(question, state, settings.load().chat_model, key))
    return 0


if __name__ == "__main__":
    sys.exit(main())
