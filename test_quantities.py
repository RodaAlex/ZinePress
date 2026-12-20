import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from test_sessions import fake_get
from zinepress.exports import card_files, export_pdf, layout
from zinepress.imports import parse
from zinepress.services import generate
from zinepress.storage import session


class QuantityTests(unittest.TestCase):
    def test_prefix(self):
        entries = list(
            parse(
                [
                    "5 Forest",
                    "5x Forest",
                    "Forest",
                    "1 1996 World Champion",
                    "2X 7th Edition (SET) 22 | ocean ; sun",
                    "123abc",
                ]
            )
        )
        self.assertEqual([e.quantity for e in entries], [5, 5, 1, 1, 2, 1])
        self.assertEqual(entries[3].name, "1996 World Champion")
        self.assertEqual(entries[4].name, "7th Edition")
        self.assertEqual(entries[4].hints, ("ocean", "sun"))
        self.assertEqual(entries[5].name, "123abc")

    def batch(self, text, **options):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        deck = Path(tmp.name) / "deck.txt"
        deck.write_text(text, encoding="utf-8-sig")
        out = deck.parent / "output"
        args = SimpleNamespace(
            deck=deck,
            demo=False,
            fresh=False,
            refresh=False,
            providers=["artic"],
            **options,
        )

        def get(url, **kw):
            if kw.get("exact") == "Forest":
                return dict(name="Forest", type_line="Basic Land — Forest")
            return fake_get(url, **kw)

        with session(out) as current:
            self.assertEqual(generate(args, current, out, get), 0)
        return out

    def test_repeat(self):
        out = self.batch(
            "4 Forest | eclipse\nAlpha | eclipse\nForest", styles=["xerox", "glitch"]
        )
        self.assertEqual(len(list(card_files(out))), 12)
        self.assertEqual(len(list(card_files(out, ignore_manifest=True))), 4)
        cards = list(card_files(out, "xerox"))
        self.assertEqual(cards[:5], [cards[0]] * 5)
        self.assertEqual(len(cards), 6)
        self.assertNotEqual(cards[0], cards[-1])

    def test_variants(self):
        for flags in (dict(copies="unique"), dict(unique_lands=True)):
            out = self.batch("2 Forest | eclipse", styles=["xerox"], **flags)
            self.assertEqual(len(set(card_files(out))), 2)
        out = self.batch(
            "5x Forest | eclipse", styles=["xerox", "glitch"], copies="mixed"
        )
        self.assertEqual(len(list(card_files(out, "xerox"))), 3)
        self.assertEqual(len(list(card_files(out, "glitch"))), 2)

    def test_manifest_validation_and_pdf(self):
        out = self.batch("5 Forest | eclipse\n4 Alpha | eclipse", styles=["xerox"])
        cards = list(card_files(out))
        self.assertEqual(len(cards), 9)
        export_pdf(cards, out / "sheet.pdf", layout())
        self.assertIn(b"/Count 1", (out / "sheet.pdf").read_bytes())
        for item in (
            dict(file="../escape.png"),
            dict(file="missing.png"),
            dict(file=cards[0].name, quantity=-1),
        ):
            (out / "manifest.json").write_text(json.dumps(dict(cards=[item])))
            with self.assertRaises(ValueError):
                list(card_files(out))
