import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from PIL import Image

from zinepress.exports import card_files, export_pdf, layout


class ExportTests(unittest.TestCase):
    def test_geometry(self):
        sheet = layout()
        self.assertEqual((sheet.cols, sheet.rows), (3, 3))
        self.assertAlmostEqual(sheet.left, 9.75)
        self.assertAlmostEqual(sheet.bottom, 15.15)
        self.assertEqual(layout("letter").capacity, 9)
        self.assertEqual(layout(margin=10).capacity, 6)
        self.assertAlmostEqual(layout(scale=95).cw, 60.325)
        for options in (
            dict(scale=0),
            dict(margin=-1),
            dict(margin=100),
            dict(scale=float("nan")),
        ):
            with self.assertRaises(ValueError):
                layout(**options)

    def test_folder_and_pagination(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            card = folder / "A-glitch-demo-folio.png"
            Image.new("RGB", (75, 105), "cyan").save(card)
            Image.new("L", (75, 105)).save(folder / "B.jpg")
            Image.new("L", (300, 100)).save(folder / "review.png")
            self.assertEqual(list(card_files(folder, "glitch")), [card])
            self.assertEqual(len(list(card_files(folder))), 2)
            out = folder / "cards.pdf"
            with self.assertRaises(ValueError):
                export_pdf([], out, layout())
            export_pdf([card] * 10, out, layout())
            data = out.read_bytes()
            self.assertTrue(data.startswith(b"%PDF"))
            self.assertIn(b"/Count 2", data)
            with self.assertRaises(FileExistsError):
                export_pdf([card], out, layout())
            self.assertEqual(out.read_bytes(), data)
