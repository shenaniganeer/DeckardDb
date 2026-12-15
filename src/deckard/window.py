"""Finds the D2R window's client area on screen through the Win32 window API.

Asks Windows where the window is; never opens or reads the game process.
"""

import ctypes
from ctypes import wintypes
from dataclasses import dataclass

user32 = ctypes.windll.user32


class WindowError(RuntimeError):
    pass


@dataclass(frozen=True)
class Rect:
    """Screen rectangle in physical pixels; left and top may be negative on a second monitor."""

    left: int
    top: int
    width: int
    height: int


def make_dpi_aware() -> None:
    """Call once at start, before any window or capture call, so every coordinate is in physical
    pixels; otherwise Windows scales them on a monitor above 100% and the crop misses the game."""
    ctypes.windll.shcore.SetProcessDpiAwareness(2)  # per-monitor aware


def client_rect(title: str) -> Rect:
    hwnd = user32.FindWindowW(None, title)
    if not hwnd:
        raise WindowError(f"no window titled {title!r}; is D2R running?")
    if user32.IsIconic(hwnd):
        raise WindowError(f"the window {title!r} is minimized")
    rc = wintypes.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(rc))
    origin = wintypes.POINT(0, 0)
    user32.ClientToScreen(hwnd, ctypes.byref(origin))
    return Rect(origin.x, origin.y, rc.right - rc.left, rc.bottom - rc.top)
