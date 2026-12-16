"""The project's portal: the kit's portal plus the chat route, which runs `deckard-ask` in the
project's environment with the key from `.env` (records/plans/deckard-v1.md, step 8), and the
capture route, which sets the realm and answers the capture loop's status file."""

import json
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


def capture(handler, body):
    """Sets the realm when `realm` is given, and answers the capture loop's status file."""
    if "realm" in body:
        realm = str(body["realm"]).strip()
        if not realm:
            return {"error": "Name the realm."}, "capture: empty realm"
        (ROOT / "deckard_realm.txt").write_text(realm + "\n", encoding="utf-8")
    status = ROOT / "deckard_status.json"
    try:
        reply = json.loads(status.read_text(encoding="utf-8"))
    except FileNotFoundError:
        reply = {"armed": False, "tabs": [], "message": "Capture is not running: start it with "
                 "uv run deckard-capture."}
    realm = ROOT / "deckard_realm.txt"
    reply["realm"] = realm.read_text(encoding="utf-8").strip() if realm.exists() else None
    return reply, "capture: realm set" if "realm" in body else "capture: status"


server.bind_all(ROOT, PROF)
server.bind(ROOT, PROF, post={"/api/chat": chat, "/api/capture": capture}, quiet=["/api/capture"])
sys.exit(server.main(sys.argv[1:]))
