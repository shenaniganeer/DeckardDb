"""The project's portal: the kit's portal plus the chat route, which runs `deckard-ask` in the
project's environment with the key from `.env` (records/decisions.md, "Parsing is local and only
chat questions go to Gemini"), the capture route, which starts and stops the capture loop, sets the account and realm and answers
the loop's status file, the digest route, which writes the items as text to paste into an
agent's prompt, and the grail route, which counts the grail list's items the account holds."""

import json
import os
import sqlite3
import subprocess
import sys
import time
import tomllib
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


STATUS = ROOT / "deckard_status.json"
ACCOUNT = ROOT / "deckard_account.txt"
REALM = ROOT / "deckard_realm.txt"
REALMS = tomllib.loads((ROOT / "src/deckard/data/realms.toml").read_text(encoding="utf-8"))["realms"]
RUN = ROOT / "deckard_capture.json"    # the process the Start button began
LOG = ROOT / "deckard_capture.log"


def _running() -> int | None:
    """The process id of the capture loop the Start button began, while that process still runs."""
    try:
        run = json.loads(RUN.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    if process.proc_start(run["pid"]) != run["start"]:
        RUN.unlink(missing_ok=True)
        return None
    return run["pid"]


def _loop_pid() -> int | None:
    """The process id a running capture loop wrote into its status file, however it was started."""
    try:
        pid = json.loads(STATUS.read_text(encoding="utf-8")).get("pid")
    except FileNotFoundError:
        return None
    return pid if process.pid_alive(pid) else None


def _start() -> str | None:
    if _running() or _loop_pid():
        return "Capture is already running."
    with LOG.open("w", encoding="utf-8") as log:
        proc = process.start_detached(["uv", "run", "--project", str(ROOT), "deckard-capture"],
                                      cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log,
                                      stderr=log)
    RUN.write_text(json.dumps({"pid": proc.pid, "start": process.proc_start(proc.pid)}),
                   encoding="utf-8")
    return None


def _stop() -> str | None:
    pid = _running()
    if not pid:
        return "Capture was not started from this page."
    process.kill_tree(pid)
    RUN.unlink(missing_ok=True)
    STATUS.unlink(missing_ok=True)
    return None


def _read(path: Path) -> str | None:
    return (path.read_text(encoding="utf-8").strip() or None) if path.exists() else None


def _set(body) -> str | None:
    """Writes the account and realm the body gives; the error when one is not allowed."""
    if "account" in body:
        account = str(body["account"]).strip()
        if not account or "|" in account:
            return "Name the account, without a | in it."
        ACCOUNT.write_text(account + "\n", encoding="utf-8")
    if "realm" in body:
        if body["realm"] not in REALMS:
            return "Pick a realm from the list."
        REALM.write_text(body["realm"] + "\n", encoding="utf-8")
    return None


WAIT_S = 25         # longest a status request is held waiting for a change
WAIT_TICK_S = 0.1   # how often a held request looks for one


def _version() -> str:
    """Changes whenever the status, account, realm or started-process file is written."""
    def stamp(path):
        try:
            return path.stat().st_mtime_ns
        except FileNotFoundError:
            return 0
    return ".".join(str(stamp(p)) for p in (STATUS, ACCOUNT, REALM, RUN))


def capture(handler, body):
    """Starts or stops the capture loop on `action`, sets the account and realm when given, and
    answers the capture loop's status file with whether this page's loop runs. A body with `wait`,
    the version the page last drew, is held until the version differs or WAIT_S passes, so the
    page redraws when something changes rather than on a timer."""
    if "wait" in body:
        end = time.monotonic() + WAIT_S
        while _version() == body["wait"] and time.monotonic() < end:
            time.sleep(WAIT_TICK_S)
    action = body.get("action")
    if action in ("start", "stop"):
        error = _start() if action == "start" else _stop()
        if error:
            return {"error": error}, f"capture: {action} refused"
    error = _set(body)
    if error:
        return {"error": error}, "capture: setting refused"
    try:
        reply = json.loads(STATUS.read_text(encoding="utf-8"))
    except FileNotFoundError:
        reply = {"armed": False, "tabs": []}
    reply["account"], reply["realm"], reply["realms"] = _read(ACCOUNT), _read(REALM), REALMS
    reply["running"] = "page" if _running() else "elsewhere" if _loop_pid() else None
    reply["version"] = _version()
    if action in ("start", "stop"):
        return reply, f"capture: {action}"
    if "account" in body or "realm" in body:
        return reply, "capture: account and realm set"
    return reply, "capture: status"


DB = ROOT / "deckard.db"


def digest(handler, body):
    """With `list`, the characters stored under the current account and realm, read from the
    database in process. Otherwise runs `deckard-digest` for the `characters` named, with the
    shared tabs when `shared`, and answers its text and the lines it left in the game's words."""
    account, realm = _read(ACCOUNT), _read(REALM)
    if not account or not realm:
        return {"error": "Set the account and realm on the Capture page."}, "digest: no account"
    if body.get("list"):
        if not DB.exists():
            return {"characters": []}, "digest: no database"
        with sqlite3.connect(DB) as con:
            names = [r[0] for r in con.execute(
                "SELECT DISTINCT character FROM item WHERE account=? AND realm=? AND character<>'' "
                "ORDER BY character", (account, realm))]
        return {"characters": names}, "digest: characters"
    chosen = [str(c) for c in body.get("characters", [])]
    if not chosen and not body.get("shared"):
        return {"error": "Pick a character or the shared stash."}, "digest: nothing picked"
    args = ["uv", "run", "--project", str(ROOT), "deckard-digest", "--json"]
    for c in chosen:
        args += ["--character", c]
    if not body.get("shared"):
        args.append("--no-shared")
    if not chosen:
        args.append("--shared-only")
    run = process.run(args, cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                      timeout=TIMEOUT_S)
    if run.returncode:
        err = run.stderr.strip().splitlines()[-1:] or ["no output"]
        return {"error": "The digest failed: " + err[0]}, "digest: failed"
    return json.loads(run.stdout), "digest: written"


def grail(handler, body):
    """The grail of the current account and realm, computed in process: deckard.grail and what it
    imports use only the standard library, so the portal's interpreter runs them from src/."""
    account, realm = _read(ACCOUNT), _read(REALM)
    if not account or not realm:
        return {"error": "Set the account and realm on the Capture page."}, "grail: no account"
    if str(ROOT / "src") not in sys.path:
        sys.path.insert(0, str(ROOT / "src"))
    from deckard import grail as g, store
    try:
        lists = g.load()
    except (SystemExit, ValueError) as e:
        return {"error": str(e)}, "grail: no list"
    s = store.Store(DB)
    try:
        kinds = g.grail(s.tabs(), account, realm, lists)
    finally:
        s.close()
    return {"account": account, "realm": realm, "kinds": kinds}, "grail: counted"


server.bind_all(ROOT, PROF)
server.bind(ROOT, PROF, post={"/api/chat": chat, "/api/capture": capture, "/api/digest": digest,
                              "/api/grail": grail},
            quiet=["/api/capture", "/api/grail"])
sys.exit(server.main(sys.argv[1:]))
