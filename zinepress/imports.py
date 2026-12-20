import re
from dataclasses import dataclass


@dataclass(frozen=True)
class DeckEntry:
    name: str
    hints: tuple[str, ...]
    quantity: int = 1


def parse(rows):
    for row in rows:
        if not row.strip() or row.strip().startswith(("#", "//")):
            continue
        name, _, hint = row.partition("|")
        name = name.strip()
        prefix = re.match(r"^([0-9]+)[xX]?\s+", name)
        quantity = int(prefix[1]) if prefix else 1
        name = re.sub(
            r"\s+\([A-Za-z0-9]+\)\s+\S+.*",
            "",
            name[prefix.end() :] if prefix else name,
        )
        yield DeckEntry(name, tuple(h.strip() for h in hint.split(";")), quantity)
