"""Northline Carry sandbox entrypoint (predicted-perps-week-01).

Trading itself happens on our own infrastructure (bot.py); inside the
network-less sandbox the only required output is the strategy declaration.
This module therefore does nothing but relay PREDICTED.json from the bot
directory to the output directory, preserving its exact bytes, and fails
loudly (stderr + non-zero exit) if the relay cannot be completed.
"""

import json
import os
import shutil
import sys
from pathlib import Path

DECLARATION = "PREDICTED.json"


def _resolve(env_name: str, default: str) -> Path:
    configured = os.environ.get(env_name)
    return Path(configured) if configured else Path(default)


def relay_declaration() -> int:
    origin = _resolve("MAKEFUN_BOT_DIR", "/bot") / DECLARATION
    destination_dir = _resolve("MAKEFUN_OUTPUT_DIR", "/output")
    destination = destination_dir / DECLARATION
    if not origin.is_file():
        print(f"northline-carry: declaration not found: {origin}",
              file=sys.stderr)
        return 1
    try:
        # Validate first: a malformed declaration should fail here, not
        # downstream. copyfile then moves the original bytes untouched.
        json.loads(origin.read_text(encoding="utf-8"))
        destination_dir.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(origin, destination)
        if destination.read_bytes() != origin.read_bytes():
            print(f"northline-carry: relayed bytes differ: {destination}",
                  file=sys.stderr)
            return 1
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        print(f"northline-carry: relay of {origin} failed: {exc}",
              file=sys.stderr)
        return 1
    return 0


def main() -> int:
    return relay_declaration()


if __name__ == "__main__":
    raise SystemExit(main())
