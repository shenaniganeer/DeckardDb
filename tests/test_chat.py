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
