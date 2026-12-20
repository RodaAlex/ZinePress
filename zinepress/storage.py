"""One process owns a session. Image files always live in temporary storage."""

import json
import re
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime
from itertools import count
from pathlib import Path
from tempfile import TemporaryDirectory


def run_folder(studio, deck, demo=False):
    label = "demo" if demo else Path(deck).stem
    base = f"{label}-{datetime.now():%Y-%m-%d_%H-%M-%S}"
    for number in count(1):
        folder = studio / (base if number == 1 else f"{base}-{number}")
        try:
            folder.mkdir(parents=True)
            return folder
        except FileExistsError:
            continue


class Session:
    def __init__(self, root, db, legacy=None):
        self.root = root
        self.db = db
        self.legacy = legacy
        with db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS renders (seq INTEGER PRIMARY KEY, event TEXT NOT NULL)"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS cards (key TEXT PRIMARY KEY, data TEXT NOT NULL)"
            )
            if (
                legacy is not None
                and db.execute("PRAGMA user_version").fetchone()[0] == 0
            ):
                self._import_legacy(legacy)
                db.execute("PRAGMA user_version = 1")

    def _import_legacy(self, studio):
        log = studio / "history.jsonl"
        if log.exists():
            with log.open(encoding="utf8") as events:
                for line in events:
                    if line.strip():
                        self.db.execute(
                            "INSERT INTO renders(event) VALUES (?)",
                            (json.dumps(json.loads(line)),),
                        )
        for path in studio.glob("*.json"):
            if not re.fullmatch("[0-9a-f]{64}", path.stem):
                continue
            try:
                card = json.loads(path.read_text(encoding="utf8"))
            except (OSError, ValueError):
                continue
            if isinstance(card, dict) and card.get("name"):
                self.db.execute(
                    "INSERT OR IGNORE INTO cards VALUES (?, ?)",
                    (path.stem, json.dumps(card)),
                )

    def card(self, key):
        row = self.db.execute("SELECT data FROM cards WHERE key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else None

    def save_card(self, key, card):
        with self.db:
            self.db.execute(
                "INSERT OR REPLACE INTO cards VALUES (?, ?)", (key, json.dumps(card))
            )

    @property
    def history(self):
        return [
            json.loads(row[0])
            for row in self.db.execute("SELECT event FROM renders ORDER BY seq")
        ]

    def record(self, event):
        with self.db:
            self.db.execute(
                "INSERT INTO renders(event) VALUES (?)", (json.dumps(event),)
            )


@contextmanager
def session(output, persistent=False):
    output.mkdir(exist_ok=True, parents=True)
    database = output / "zinepress.sqlite3" if persistent else ":memory:"
    with (
        TemporaryDirectory(prefix="zinepress-") as tmp,
        closing(sqlite3.connect(database)) as db,
    ):
        yield Session(Path(tmp), db, output if persistent else None)
