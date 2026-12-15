from pynput import keyboard

from deckard import settings, window
from deckard.snap import is_blank


def test_blank_frame_is_detected():
    assert is_blank(bytes(12))
    assert not is_blank(bytes([0, 0, 0, 0, 1, 0]))


def test_settings_name_a_real_key():
    conf = settings.load()
    assert getattr(keyboard.Key, conf.capture_key, None) is not None
    assert conf.window_title


def test_missing_window_fails_loudly():
    try:
        window.client_rect("no such window 7f3a")
    except window.WindowError as exc:
        assert "no such window 7f3a" in str(exc)
    else:
        raise AssertionError("expected WindowError")
