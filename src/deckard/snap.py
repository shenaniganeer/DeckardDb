"""Saves the D2R window as a PNG each time the capture key is pressed.

    uv run deckard-snap --out <folder>

Listens to the keyboard only; sends nothing to the game. Ctrl+C in its console stops it.
"""

import argparse
import sys
import time
import winsound
from pathlib import Path

import mss
import mss.tools
from pynput import keyboard

from deckard import settings, window


def is_blank(rgb: bytes) -> bool:
    """True when every pixel is black: what a screen grab returns for a game in exclusive
    fullscreen."""
    return not any(rgb)


def snap(title: str, out: Path) -> Path:
    rect = window.client_rect(title)
    region = {"left": rect.left, "top": rect.top, "width": rect.width, "height": rect.height}
    with mss.mss() as grabber:  # mss handles are per thread; the key listener has its own
        shot = grabber.grab(region)
    path = out / time.strftime("d2r-%Y%m%d-%H%M%S.png")
    mss.tools.to_png(shot.rgb, shot.size, output=str(path))
    note = "  ALL BLACK: switch D2R to windowed fullscreen" if is_blank(shot.rgb) else ""
    print(f"saved {path.name}  {rect.width}x{rect.height}{note}", flush=True)
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="deckard-snap", description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, required=True, help="folder the PNGs are saved in")
    args = parser.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)

    conf = settings.load()
    key = getattr(keyboard.Key, conf.capture_key, None)
    if key is None:
        print(f"settings.toml: unknown capture key {conf.capture_key!r}", file=sys.stderr)
        return 2
    window.make_dpi_aware()
    window.client_rect(conf.window_title)  # fail now, not on the first press

    def on_press(pressed) -> None:
        if pressed != key:
            return
        try:
            snap(conf.window_title, args.out)
            winsound.MessageBeep(winsound.MB_OK)
        except window.WindowError as exc:
            print(f"not saved: {exc}", flush=True)
            winsound.MessageBeep(winsound.MB_ICONHAND)

    print(f"Press {conf.capture_key} in game to save the D2R window to {args.out}. "
          "Ctrl+C here to stop.", flush=True)
    with keyboard.Listener(on_press=on_press) as listener:
        try:
            listener.join()
        except KeyboardInterrupt:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
