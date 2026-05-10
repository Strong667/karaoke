import re

from app.models import LrcLine

TIME_RE = re.compile(r"\[(\d{1,2}):(\d{2})(?:[.:](\d{1,3}))?\](.*)")


def parse_lrc_text(text: str) -> list[LrcLine]:
    lines: list[LrcLine] = []
    for raw in text.splitlines():
        match = TIME_RE.match(raw.strip())
        if not match:
            continue
        minutes, seconds, fraction, line_text = match.groups()
        fraction = (fraction or "0").ljust(3, "0")[:3]
        time_ms = (int(minutes) * 60 + int(seconds)) * 1000 + int(fraction)
        if line_text.strip():
            lines.append(LrcLine(time_ms=time_ms, text=line_text.strip()))
    return sorted(lines, key=lambda item: item.time_ms)
