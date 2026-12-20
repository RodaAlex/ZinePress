import io
import json
import unittest
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image

from zinepress.providers import digest
from zinepress.services import generate
from zinepress.storage import run_folder, session


def fake_get(url, **params):
    if "exact" in params:
        name = params["exact"]
        return dict(name=name, type_line="Artifact")
    if params:
        return dict(
            config=dict(iiif_url="test"),
            data=[
                dict(id=i, title="Eclipse", image_id=key, is_public_domain=True)
                for i, key in enumerate(["first", "copy", "second"])
            ],
        )
    image = Image.new("L", (9, 8))
    if "second" in url:
        image.putdata([255, 0, 255, 0, 255, 0, 255, 0, 255] * 8)
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    return buffer.getvalue()


class SessionTests(unittest.TestCase):
    def test_persistent_metadata_only(self):
        with TemporaryDirectory() as tmp:
            studio = Path(tmp) / "studio"
            deck = Path(tmp) / "deck.txt"
            deck.write_text("Alpha | eclipse\n", encoding="utf8")
            args = SimpleNamespace(
                deck=deck,
                demo=False,
                refresh=False,
                fresh=False,
                styles=["dots"],
                providers=["artic"],
            )
            for attempt in range(2):
                with session(studio, True) as current:
                    folder = run_folder(studio, deck)

                    def fetch(url, **params):
                        if attempt:
                            self.assertFalse(params)
                        return fake_get(url, **params)

                    self.assertEqual(generate(args, current, folder, fetch), 0)
                    self.assertEqual(len(current.history), attempt + 1)
                    self.assertEqual(len(list(folder.glob("*.png"))), 1)
                    cache = current.root
                self.assertFalse(cache.exists())
                self.assertEqual(
                    [p.name for p in studio.iterdir() if p.is_file()],
                    ["zinepress.sqlite3"],
                )

    def test_import_once(self):
        with TemporaryDirectory() as tmp:
            studio = Path(tmp)
            key = digest(b"alpha")
            original = studio / (key + ".json")
            original.write_text('{"name":"Alpha"}')
            (studio / "history.jsonl").write_text(json.dumps({"hash": 2**70}) + "\n")
            for _ in range(2):
                with session(studio, True) as current:
                    self.assertEqual(current.card(key), {"name": "Alpha"})
                    self.assertEqual(current.history, [{"hash": 2**70}])
            self.assertTrue(original.exists())

    def test_run_folders(self):
        with TemporaryDirectory() as tmp, patch("zinepress.storage.datetime") as clock:
            clock.now.return_value = datetime(2026, 12, 20, 12)
            studio = Path(tmp) / "studio"
            first = run_folder(studio, "decks/homer.txt")
            (first / "card.png").touch()
            second = run_folder(studio, "decks/homer.txt")
            self.assertEqual(first, studio / "homer-2026-12-20_12-00-00")
            self.assertEqual(second.name, first.name + "-2")
            self.assertTrue((first / "card.png").exists())
            self.assertTrue(
                run_folder(studio, "deck.txt", True).name.startswith("demo-")
            )

    def test_batch(self):
        with TemporaryDirectory() as tmp:
            output = Path(tmp) / "studio"
            deck = Path(tmp) / "deck.txt"
            deck.write_text(
                "# comment\n2x Alpha (SET) 1 | eclipse\nBeta | eclipse\nAlpha\n",
                encoding="utf-8-sig",
            )
            args = SimpleNamespace(
                deck=deck,
                demo=False,
                refresh=False,
                fresh=False,
                styles=["dots"],
                providers=["artic"],
            )
            with session(output) as current:
                cache = current.root
                self.assertEqual(generate(args, current, output, fake_get), 0)
                self.assertEqual(
                    [e["id"] for e in current.history], ["first", "second", "first"]
                )
                self.assertGreater(current.history[1]["hash"], 2**63)
            self.assertFalse(cache.exists())
            self.assertEqual(
                sorted(p.suffix for p in output.iterdir()), [".png", ".png"]
            )
            with Image.open(next(output.glob("Alpha*.png"))) as image:
                self.assertTrue(json.loads(image.info["ZinePress"])["public_domain"])
            with session(output) as current:
                self.assertEqual(current.history, [])

    def test_failure_and_legacy_isolation(self):
        with TemporaryDirectory() as tmp:
            output = Path(tmp)
            with session(output, persistent=True) as old:
                old.record({"hash": 2**70})
            with self.assertRaises(RuntimeError):
                with session(output) as current:
                    self.assertEqual(current.history, [])
                    cache = current.root
                    current.record({"hash": 1})
                    raise RuntimeError()
            self.assertFalse(cache.exists())
            with session(output, persistent=True) as old:
                self.assertEqual(old.history, [{"hash": 2**70}])
