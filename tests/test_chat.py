import io

from deckard import chat, settings


def test_message_holds_state_then_question():
    msg = chat.contents("Which ring has the most magic find?", "Online SC||stash|Shared 1|0,0|Nagelring")
    assert msg.index("Nagelring") < msg.index("Which ring")


def test_refuses_without_a_key(monkeypatch, capsys):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr("sys.stdin", io.StringIO("hi"))
    assert chat.main() == 2
    assert ".env" in capsys.readouterr().err


def test_settings_name_a_model():
    assert settings.load().chat_model


def test_newest_flash_skips_lite_image_and_preview():
    names = ["models/gemini-2.5-flash", "models/gemini-3.8-flash", "models/gemini-3.10-flash-lite",
             "models/gemini-3.9-flash-image", "models/gemini-omni-flash-preview",
             "models/gemini-3.10-pro"]
    assert chat.newest_flash(names) == "gemini-3.8-flash"


def test_newest_flash_orders_versions_as_numbers():
    assert chat.newest_flash(["models/gemini-3.9-flash", "models/gemini-3.10-flash"]) == \
        "gemini-3.10-flash"
