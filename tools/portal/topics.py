"""The project's portal pages: the kit's bar with the chat page after Sessions."""

from pathlib import Path

from turbine import profile
from turbine.portal import page
from turbine.portal.topics import Topic

ROOT = Path(__file__).resolve().parents[2]


def _chat() -> str:
    return page.fill((Path(__file__).parent / "chat.html").read_text(encoding="utf-8"),
                     profile.load(ROOT))


def topics(kit):
    chat = Topic(slug="chat", title="Chat", blurb="Ask Gemini about your items", render=_chat)
    return [kit["sessions"], chat, kit["docket"], kit["system"]]
