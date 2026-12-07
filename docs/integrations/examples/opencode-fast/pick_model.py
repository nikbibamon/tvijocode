#!/usr/bin/env python3
"""ADR-187 model router for OC-FAST (standalone, no ai_os imports).

OFFICIAL DeepSeek is chosen off-peak; DeepInfra during DeepSeek peak bands
(Mon-Fri 01:00-04:00 and 06:00-10:00 UTC). Explicit aliases bypass the clock.
Only the five approved selectors are ever printed.
"""
from __future__ import annotations

import os
import sys
from datetime import datetime, timezone

ALIASES = {
    "glm53f": "deepinfra-glm53f/glm53f",
    "ds41f": "deepinfra-ds41f/ds41f",
    "official": "deepseek-official/ds41f-official",
    "or": "openrouter/ds41f-or",
    "orf": "openrouter/ds41f-or-floor",
}
ALLOWED = set(ALIASES.values())
PEAK_UTC = ((1, 4), (6, 10))


def is_peak(now: datetime) -> bool:
    now = now.astimezone(timezone.utc)
    if now.weekday() >= 5:
        return False
    return any(start <= now.hour < end for start, end in PEAK_UTC)


def main() -> int:
    want = (sys.argv[1] if len(sys.argv) > 1 else os.environ.get("OCFAST_MODEL", "auto")).strip()
    if want in ALIASES:
        print(ALIASES[want])
        return 0
    if want not in ("", "auto"):
        print(want)
        return 0
    model = (
        "deepinfra-ds41f/ds41f"
        if is_peak(datetime.now(timezone.utc))
        else "deepseek-official/ds41f-official"
    )
    if model not in ALLOWED:
        return 1
    print(model)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
