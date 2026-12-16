"""Loads settings.toml from the repository root."""

import tomllib
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    window_title: str
    capture_key: str
    chat_model: str


def load(path: Path = ROOT / "settings.toml") -> Settings:
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    return Settings(
        window_title=data["game"]["window-title"],
        capture_key=data["keys"]["capture"],
        chat_model=data["chat"]["model"],
    )
