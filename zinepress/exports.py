"""Shared print pipeline. All dimensions are in mm until PDF placement."""

import argparse
import json
import math
import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageOps
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

PAPER = {
    "A4": (210, 297),
    "A3": (297, 420),
    "A5": (148, 210),
    "LETTER": (215.9, 279.4),
    "LEGAL": (215.9, 355.6),
}


@dataclass(frozen=True)
class Sheet:
    width: float
    height: float
    cw: float
    ch: float
    cols: int
    rows: int

    @property
    def capacity(self):
        return self.cols * self.rows

    @property
    def left(self):
        return (self.width - self.cols * self.cw) / 2

    @property
    def bottom(self):
        return (self.height - self.rows * self.ch) / 2


def layout(page="A4", margin=5, scale=100):
    if not math.isfinite(margin) or margin < 0:
        raise ValueError("Minimum margin must be nonnegative in mm")
    if not 1 <= scale <= 500:
        raise ValueError("Card scale must be between 1 and 500 percent")
    w, h = PAPER[page.upper()]
    cw, ch = 63.5 * scale / 100, 88.9 * scale / 100
    cols = math.floor((w - 2 * margin) / cw + 1e-9)
    rows = math.floor((h - 2 * margin) / ch + 1e-9)
    if min(cols, rows) < 1:
        raise ValueError(
            "No card fits. Reduce margin or scale, or choose larger paper."
        )
    return Sheet(w, h, cw, ch, cols, rows)


def manifest_files(path, style):
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or not isinstance(data.get("cards"), list):
        raise ValueError("manifest.json requires a cards list")
    for item in data["cards"]:
        if not isinstance(item, dict):
            raise ValueError("Invalid manifest entry")
        name = item.get("file")
        qty = item.get("quantity", 1)
        if (
            not isinstance(name, str)
            or Path(name).name != name
            or Path(name).suffix.lower() not in {".png", ".jpg", ".jpeg"}
        ):
            raise ValueError(f"Invalid manifest filename: {name}")
        if type(qty) is not int or qty < 1:
            raise ValueError(f"Invalid manifest quantity for {name}")
        if style and item.get("style") != style:
            continue
        image = path.parent / name
        if not image.is_file() or image.resolve().parent != path.parent.resolve():
            raise ValueError(f"Missing or nonlocal manifest image: {name}")
        for _ in range(qty):
            yield image


def card_files(folder, style=None, ignore_manifest=False):
    if not folder.is_dir():
        raise ValueError(f"Card folder not found: {folder}")
    manifest = folder / "manifest.json"
    if not ignore_manifest and manifest.is_file():
        yield from manifest_files(manifest, style)
        return
    for p in sorted(folder.iterdir(), key=lambda p: p.name.casefold()):
        if not p.is_file() or p.suffix.lower() not in {".png", ".jpg", ".jpeg"}:
            continue
        if style and not re.search(
            rf"-{style}-(?:demo|[a-f0-9]{{9}})(?:-folio|-broadside)?$", p.stem, re.I
        ):
            continue
        with Image.open(p) as im:
            w, h = im.size
            if im.getexif().get(274, 1) in (5, 6, 7, 8):
                w, h = h, w
            if abs(w / h - 5 / 7) > 0.015:
                print("Skipping non-card proportions:", p.name)
                continue
        yield p


def guides(pdf, s):
    pdf.setStrokeGray(0.34)
    pdf.setLineWidth(0.22)
    # Keep marks outside the image and align them with the full grid.
    for i in range(s.cols + 1):
        x = (s.left + i * s.cw) * mm
        if s.bottom > 1:
            for y, d in ((s.bottom, -1), (s.height - s.bottom, 1)):
                pdf.line(x, (y + d * 0.4) * mm, x, (y + d * min(4, s.bottom)) * mm)
    for j in range(s.rows + 1):
        y = (s.bottom + j * s.ch) * mm
        if s.left > 1:
            for x, d in ((s.left, -1), (s.width - s.left, 1)):
                pdf.line((x + d * 0.4) * mm, y, (x + d * min(4, s.left)) * mm, y)


def export_pdf(cards, output, sheet, marks=True):
    """Preserve input order and repetitions, including a partial final sheet."""
    if not cards:
        raise ValueError("No matching card images found")
    if output.exists():
        raise FileExistsError(f"{output} exists. Choose another --output path.")
    with TemporaryDirectory(dir=output.parent) as tmp:
        path = Path(tmp) / "sheets.pdf"
        pdf = Canvas(
            str(path), pagesize=(sheet.width * mm, sheet.height * mm), pageCompression=1
        )
        pdf.setTitle(output.stem)
        pdf.setViewerPreference("PrintScaling", "None")
        for index, card in enumerate(cards):
            slot = index % sheet.capacity
            row, col = divmod(slot, sheet.cols)
            x = sheet.left + col * sheet.cw
            y = sheet.height - sheet.bottom - (row + 1) * sheet.ch
            with Image.open(card) as source:
                im = ImageOps.exif_transpose(source)
                if im.mode not in ("L", "RGB") or "transparency" in im.info:
                    rgba = im.convert("RGBA")
                    im = Image.new("RGB", rgba.size, "white")
                    im.paste(rgba, mask=rgba.getchannel("A"))
                pdf.drawImage(
                    ImageReader(im), x * mm, y * mm, sheet.cw * mm, sheet.ch * mm
                )
            if slot == sheet.capacity - 1 or index == len(cards) - 1:
                if marks:
                    guides(pdf, sheet)
                pdf.showPage()
        pdf.save()
        # Inherit the destination folder's permissions and never replace an existing PDF.
        with path.open("rb") as src, output.open("xb") as dest:
            shutil.copyfileobj(src, dest)


def main():
    parser = argparse.ArgumentParser(
        description="Print a folder of cards as PDF sheets at actual size."
    )
    parser.add_argument("folder", type=Path, nargs="?", default=Path.cwd())
    parser.add_argument(
        "--page", "--page-format", type=str.upper, choices=PAPER, default="A4"
    )
    parser.add_argument(
        "--margin",
        "--margin-mm",
        type=float,
        default=5,
        help="minimum card margin in mm (default 5)",
    )
    parser.add_argument(
        "--scale", type=float, default=100, help="card size in percent (default 100)"
    )
    parser.add_argument("--style", choices=("xerox", "inverse", "glitch", "dots"))
    parser.add_argument("--no-marks", action="store_true")
    parser.add_argument(
        "--ignore-manifest", action="store_true", help="print each matching image once"
    )
    parser.add_argument("-o", "--output", type=Path)
    args = parser.parse_args()
    try:
        sheet = layout(args.page, args.margin, args.scale)
        cards = list(card_files(args.folder, args.style, args.ignore_manifest))
        output = args.output
        if output is None:
            stem = args.folder.resolve().name + ("-" + args.style if args.style else "")
            output = args.folder / (stem + ".pdf")
            n = 2
            while output.exists():
                output = args.folder / f"{stem}-{n}.pdf"
                n += 1
        if output.suffix.lower() != ".pdf":
            raise ValueError("Output must have a .pdf extension")
        export_pdf(cards, output, sheet, not args.no_marks)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(
        f"{len(cards)} cards, {math.ceil(len(cards) / sheet.capacity)} pages, {args.page} {sheet.cols}x{sheet.rows}, {sheet.cw:g} x {sheet.ch:g} mm"
    )
    print("Print at actual size (100%):", output)
