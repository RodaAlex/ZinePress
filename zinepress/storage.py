"""One process owns a session. Only the legacy mode retains working files."""

import json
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
    def __init__(self, root, db=None):
        self.root = root
        self.db = db
        self.log = root / "history.jsonl"
        if db is not None:
            db.execute(
                "CREATE TABLE renders (seq INTEGER PRIMARY KEY, event TEXT NOT NULL)"
            )

        else:
            self._history = (
                [
                    json.loads(line)
                    for line in self.log.read_text(encoding="utf8").splitlines()
                ]
                if self.log.exists()
                else []
            )

    @property
    def history(self):
        if self.db is None:
            return self._history
        return [
            json.loads(row[0])
            for row in self.db.execute("SELECT event FROM renders ORDER BY seq")
        ]

    def record(self, event):
        data = json.dumps(event)
        if self.db is None:
            with self.log.open("a", encoding="utf8") as out:
                out.write(data + "\n")
        else:
            with self.db:
                self.db.execute("INSERT INTO renders(event) VALUES (?)", (data,))
        if self.db is None:
            self._history.append(event)


@contextmanager
def session(output, persistent=False):
    output.mkdir(exist_ok=True, parents=True)
    if persistent:
        yield Session(output)
    else:
        with (
            TemporaryDirectory(prefix="zinepress-") as tmp,
            closing(sqlite3.connect(":memory:")) as db,
        ):
            yield Session(Path(tmp), db)
