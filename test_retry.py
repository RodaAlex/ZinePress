import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from urllib.error import HTTPError

from test_sessions import fake_get
from zinepress.imports import parse
from zinepress.services import generate
from zinepress.storage import session


class RetryTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.deck = self.root / "deck.txt"

    def batch(self, deck, folder, copies="same"):
        def get(url, **params):
            if params.get("exact") == "Typo":
                raise HTTPError(url, 404, "Not found", {}, None)
            if params.get("exact") == "Front":
                return dict(name="Front // Back", type_line="Artifact",
                            card_faces=[dict(name="Front"), dict(name="Back")])
            return fake_get(url, **params)

        output = self.root / folder
        args = SimpleNamespace(deck=deck, demo=False, refresh=False, fresh=False,
                               copies=copies, providers=["artic"], styles=["xerox"])
        with session(output) as current:
            result = generate(args, current, output, get)
        return result, output / "retry.txt"

    def test_lookup_and_art_failures_then_retry(self):
        self.deck.write_text("2x Typo\nLost | desert\nGood | eclipse", encoding="utf-8-sig")
        result, retry = self.batch(self.deck, "first")
        self.assertEqual(result, 1)
        text = retry.read_text(encoding="utf8")
        self.assertIn("# Scryfall lookup", text)
        self.assertIn("# Artwork search", text)
        self.assertEqual(list(parse(text.splitlines())), list(parse(["2 Typo", "Lost | desert"])))
        self.assertEqual(len(list(retry.parent.glob("*.png"))), 1)
        retry.write_text(text.replace("Typo |", "Correct | eclipse").replace("desert", "eclipse"), encoding="utf8")
        result, second = self.batch(retry, "second")
        self.assertEqual(result, 0)
        self.assertFalse(second.exists())
        cards = json.loads((second.parent / "manifest.json").read_text())["cards"]
        self.assertEqual([card["quantity"] for card in cards], [2, 1])

    def test_face_hints_and_remaining_copies(self):
        self.deck.write_text("Front | eclipse ; desert")
        result, retry = self.batch(self.deck, "faces")
        self.assertEqual(result, 1)
        text = retry.read_text(encoding="utf8")
        self.assertIn("Artwork search (Back)", text)
        self.assertIn("1 Front | eclipse ; desert", text)
        self.deck.write_text("5 Forest | eclipse")
        result, retry = self.batch(self.deck, "unique", "unique")
        self.assertEqual(result, 1)
        self.assertIn("3 Forest | eclipse", retry.read_text(encoding="utf8"))
