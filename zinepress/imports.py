import re
from dataclasses import dataclass


@dataclass(frozen=True)
class DeckEntry:
    name: str
    hints: tuple[str, ...]


def parse(rows):
    for row in rows:
        if not row.strip() or row.strip().startswith(("#", "//")):
            continue
        name, _, hint = row.partition("|")
        name = re.sub(
            r"\s+\([A-Za-z0-9]+\)\s+\S+.*",
            "",
            re.sub(r"^\d+[xX]?\s+", "", name.strip()),
        )
        yield DeckEntry(name, tuple(h.strip() for h in hint.split(";")))
