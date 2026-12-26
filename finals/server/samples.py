"""The sample exam inputs shipped in finals/data."""
from __future__ import annotations
import json
from pathlib import Path


class Samples:
    def __init__(self, folder: Path):
        self._data = {p.stem: json.loads(p.read_text()) for p in sorted(folder.glob("*.json"))}

    def listing(self) -> list[dict]: return [{"name": n, "W": d["W"], "order": d["order"]} for n, d in self._data.items()]
    def get(self, name: str): return self._data.get(name)
