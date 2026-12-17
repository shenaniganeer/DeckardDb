"""The project's portal pages: the kit's bar with the Chat and Capture pages after Sessions."""

from pathlib import Path

from turbine import profile
from turbine.portal import page
from turbine.portal.topics import Topic

ROOT = Path(__file__).resolve().parents[2]


def _page(name: str):
    """A page, with the Copy for an agent panel (digest.html) where it writes @@DIGEST@@ and the
    Grail panel (grail.html) where it writes @@GRAIL@@."""
    here = Path(__file__).parent
    return lambda: page.fill((here / name).read_text(encoding="utf-8")
                             .replace("@@DIGEST@@", (here / "digest.html").read_text(encoding="utf-8"))
                             .replace("@@GRAIL@@", (here / "grail.html").read_text(encoding="utf-8")),
                             profile.load(ROOT))


def topics(kit):
    chat = Topic(slug="chat", title="Chat", blurb="Ask Gemini about your items",
                 render=_page("chat.html"))
    capture = Topic(slug="capture", title="Capture", blurb="Set the account and realm, and see what is read",
                    render=_page("capture.html"))
    return [kit["sessions"], chat, capture, kit["docket"], kit["system"]]
