"""The project's portal pages: the kit's bar with the Chat and Capture pages after Sessions."""

from pathlib import Path

from turbine import profile
from turbine.portal import page
from turbine.portal.topics import Topic

ROOT = Path(__file__).resolve().parents[2]


def _page(name: str):
    return lambda: page.fill((Path(__file__).parent / name).read_text(encoding="utf-8"),
                             profile.load(ROOT))


def topics(kit):
    chat = Topic(slug="chat", title="Chat", blurb="Ask Gemini about your items",
                 render=_page("chat.html"))
    capture = Topic(slug="capture", title="Capture", blurb="Set the account and realm, and see what is read",
                    render=_page("capture.html"))
    return [kit["sessions"], chat, capture, kit["docket"], kit["system"]]
