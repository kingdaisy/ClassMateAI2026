"""Local append-only JSONL trace sink. No global logging or key inspection."""

import json
from pathlib import Path
from threading import Lock


class JsonlRecorder:
    _lock = Lock()

    def __init__(self, path: str | Path):
        self.path = Path(path)

    def write(self, record: dict) -> None:
        line = json.dumps(record, ensure_ascii=False, allow_nan=False) + "\n"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._lock, self.path.open("a", encoding="utf-8") as stream:
            stream.write(line)
            stream.flush()
