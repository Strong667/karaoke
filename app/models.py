from dataclasses import dataclass


@dataclass
class LrcLine:
    time_ms: int
    text: str
