import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from PIL import Image, ImageOps

from zinepress import rendering
from zinepress.artwork import relevance
from zinepress.matching import terms


class DesignTests(unittest.TestCase):
    def test_meaning(self):
        def score(q, title):
            return relevance(SimpleNamespace(title=title, description=""), q)

        self.assertGreater(
            score("eclipse", "Solar eclipse"), score("eclipse", "American Eclipse")
        )
        self.assertEqual(score("elf", "Self portrait"), 0)
        self.assertEqual(score("lightning bolt", "Bolts of silk"), 0)
        self.assertGreater(
            score("dragon", "Dragon in flight"), score("dragon", "Dragon flag")
        )
        self.assertNotIn(
            "Elder",
            terms(dict(name="Etali", type_line="Legendary Creature — Elder Dinosaur")),
        )

    def test_seed(self):
        layouts = [rendering.layout_for("Sol Ring", seed=i) for i in range(3)]
        self.assertEqual(set(layouts), set(rendering.LAYOUTS))
        self.assertEqual(rendering.layout_for("Sol Ring"), layouts[0])
        self.assertEqual(rendering.layout_for("Sol Ring", "classic", 2), "classic")

    def test_combinations(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            c = rendering.demo(root)
            c.update(
                name="A Very Long Name for a Legendary Creature",
                mana_cost="{4}{R}{R}",
                oracle_text="Flying, haste\n"
                + "When this creature enters, draw a card. " * 8,
            )
            h = dict(file="sample.png", sha="demo", artist="Procedural eclipse")
            path = root / "card.png"
            for style in ("dots", "xerox", "inverse", "glitch"):
                seen = set()
                for layout in rendering.LAYOUTS:
                    rendering.render(c, h, style, path, root, layout)
                    with Image.open(path) as im:
                        self.assertEqual(im.size, (750, 1050))
                        self.assertEqual(im.mode, "RGB" if style == "glitch" else "L")
                        self.assertAlmostEqual(im.info["dpi"][0], 300, places=1)
                        seen.add(im.tobytes())
                self.assertEqual(len(seen), 3)

    def test_print_treatments(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            card = rendering.demo(root)
            h = dict(file="sample.png", sha="demo", artist="Procedural eclipse")

            def render(style):
                path = root / "card.png"
                rendering.render(card, h, style, path, root, "folio")
                with Image.open(path) as im:
                    return im.copy()

            # The footer prints a different style name on each card.
            area = (0, 0, 750, 955)
            self.assertEqual(
                render("inverse").crop(area).tobytes(),
                ImageOps.invert(render("xerox").crop(area)).tobytes(),
            )
            color = render("glitch")
            self.assertEqual(color.tobytes(), render("glitch").tobytes())
            for channel in range(3):
                self.assertTrue(
                    any(
                        max(pixel) - min(pixel) > 100 and pixel[channel] == min(pixel)
                        for pixel in (color.getpixel((20, y)) for y in range(20, 1000))
                    )
                )
