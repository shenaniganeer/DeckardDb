"""The project's portal: the kit's portal plus the chat route, which runs `deckard-ask` in the
project's environment with the key from `.env` (records/plans/deckard-v1.md, step 8)."""

import os
import sys
from pathlib import Path

from turbine import profile
from turbine.host import process
from turbine.portal import server

ROOT = Path(__file__).resolve().parents[2]
PROF = profile.load(ROOT)
KEY = "GEMINI_API_KEY"
TIMEOUT_S = 120


def _key() -> str | None:
    env = ROOT / ".env"
    if not env.exists():
        return None
    for line in env.read_text(encoding="utf-8").splitlines():
        name, _, value = line.partition("=")
        if name.strip() == KEY:
            return value.strip().strip('"').strip("'")
    return None


def chat(handler, body):
    question = str(body.get("question", "")).strip()
    if not question:
        return {"error": "Ask a question first."}, "chat: empty question"
    key = _key()
    if not key:
        return {"error": f"Put {KEY}=<your key> in {ROOT / '.env'}."}, "chat: no key in .env"
    run = process.run(["uv", "run", "--project", str(ROOT), "deckard-ask"], cwd=ROOT,
                      input=question, capture_output=True, text=True, encoding="utf-8",
                      timeout=TIMEOUT_S, env={**os.environ, KEY: key})
    if run.returncode:
        err = run.stderr.strip().splitlines()[-1:] or ["no output"]
        return {"error": "Gemini did not answer: " + err[0]}, "chat: failed"
    return {"answer": run.stdout.strip()}, "chat: answered"


server.bind_all(ROOT, PROF)
server.bind(ROOT, PROF, post={"/api/chat": chat})
sys.exit(server.main(sys.argv[1:]))
