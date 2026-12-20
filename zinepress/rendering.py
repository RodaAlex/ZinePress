import hashlib
import json
import math
import random
import re
from functools import lru_cache

from PIL import (
    Image,
    ImageChops,
    ImageDraw,
    ImageEnhance,
    ImageFilter,
    ImageFont,
    ImageOps,
)
from PIL.PngImagePlugin import PngInfo

LAYOUTS = ("classic", "folio", "broadside")


def layout_for(name, layout="auto", seed=0):
    if layout != "auto":
        return layout
    key = hashlib.sha256(name.encode()).digest()
    return LAYOUTS[(key[0] + seed) % len(LAYOUTS)]


@lru_cache(maxsize=256)
def font(size, bold=False, family="sans"):
    if family == "serif":
        for file in (
            ["georgiab.ttf", "DejaVuSerif-Bold.ttf", "timesbd.ttf"]
            if bold
            else ["georgia.ttf", "DejaVuSerif.ttf", "times.ttf"]
        ):
            try:
                return ImageFont.truetype(file, size)
            except OSError:
                pass
    if family == "display":
        for file in ["impact.ttf", "DejaVuSansCondensed-Bold.ttf", "arialbd.ttf"]:
            try:
                return ImageFont.truetype(file, size)
            except OSError:
                pass
    for file in (
        [
            "DejaVuSans-Bold.ttf",
            "arialbd.ttf",
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        ]
        if bold
        else [
            "DejaVuSans.ttf",
            "arial.ttf",
            "/System/Library/Fonts/Supplemental/Arial.ttf",
        ]
    ):
        try:
            return ImageFont.truetype(file, size)
        except OSError:
            pass
    return ImageFont.load_default(size)


def glitch(page, seed, art_top, art_bottom):
    """Misregister the image plates, then overprint translucent bands of ink."""
    rng = random.Random("glitch/" + seed)
    result = page.convert("RGB")
    # Only shift the artwork. Type stays registered even under a stripe.
    box = (13, art_top, page.width - 13, art_bottom)
    art = page.crop(box)
    soft = art.filter(ImageFilter.GaussianBlur(1.15))
    shift = rng.choice((-1, 1)) * rng.randint(4, 8)
    plates = []
    for dx, dy in ((shift, 1), (0, 0), (-shift, -2)):
        ghost = Image.new("L", art.size, 243)
        ghost.paste(soft, (dx, dy))
        plates.append(Image.blend(art, ghost, 0.52))
    result.paste(Image.merge("RGB", plates), box)

    cyan, magenta, yellow = (14, 205, 231), (248, 39, 137), (255, 224, 12)

    def stripe(y, height, ink, strength):
        region = (13, y, page.width - 13, min(y + height, page.height - 13))
        base = result.crop(region)
        tint = ImageChops.multiply(base, Image.new("RGB", base.size, ink))
        result.paste(Image.blend(base, tint, strength), region)

    span = art_bottom - art_top
    stripe(rng.randint(77, 105), rng.randint(35, 55), yellow, 0.82)
    for fraction, ink in ((0.28, magenta), (0.56, cyan), (0.84, yellow)):
        y = art_top + int(span * (fraction + rng.uniform(-0.07, 0.07)))
        height = min(rng.randint(35, 72), max(8, span // 7))
        stripe(y, height, ink, 0.78)
        stripe(y - 7, 3, ink, 0.6)
        stripe(y + height + 3, 5, ink, 0.45)
    stripe(art_bottom + 6, 18, magenta, 0.55)
    stripe(rng.randint(905, 942), rng.randint(23, 48), yellow, 0.66)
    return result


def render(c, h, style, path, root, layout="classic"):
    rng = random.Random(h["sha"])
    im = Image.new("L", (750, 1050), 243)
    d = ImageDraw.Draw(im)
    classic = layout == "classic"
    folio = layout == "folio"
    for size in range(31, 13, -1):
        ft = font(size, False, "serif" if folio else "sans")
        lines = []
        for para in c.get("oracle_text", "").splitlines():
            line = ""
            for word in para.split():
                if ft.getlength(line + " " + word) > 648:
                    lines.append(line)
                    line = ""
                line = (line + " " + word).strip()
            lines.append(line)
        if len(lines) * (size + 9) <= 520 and all(
            ft.getlength(line) <= 658 for line in lines
        ):
            break
    else:
        raise ValueError("Rules too long for layout")
    top = 941 - len(lines) * (size + 9)
    x0, y0, width, height = (
        (0, 0, 750, 950)
        if classic
        else ((48, 154, 654, top - 180) if folio else (30, 110, 690, top - 188))
    )
    with Image.open(root / h["file"]) as source:
        if source.width / source.height > (1.6 if classic else 1.8) * width / height:
            # Preserve the full silhouette of panoramic illustrations.
            if classic:
                x0, y0, width, height = 20, 120, 710, top - 210
            crop = ImageOps.contain(source.convert("L"), (width, height))
            x0 += (width - crop.width) // 2
            y0 += (height - crop.height) // 2
            width, height = crop.size
        else:
            crop = ImageOps.fit(
                source.convert("L"), (width, height), centering=(0.5, 0.34)
            )
    art = ImageOps.autocontrast(
        crop,
        cutoff=2,
    )
    art = ImageEnhance.Contrast(art).enhance(1.6)
    if style == "dots":
        a = art.resize(((width + 5) // 6, (height + 5) // 6))
        art = Image.new("L", art.size, 248)
        pen = ImageDraw.Draw(art)
        for y in range(a.height):
            for x in range(a.width):
                r = 4.1 * math.sqrt(1 - a.getpixel((x, y)) / 255)
                pen.ellipse((6 * x - r, 6 * y - r, 6 * x + r, 6 * y + r), fill=6)
    else:
        art = art.convert("1").convert("L")
    im.paste(art, (x0, y0))
    if folio:
        d.rectangle(
            (x0 - 5, y0 - 5, x0 + width + 4, y0 + height + 4), outline=8, width=2
        )

    def strip(s, x, y, width, height, black=False, size=50, angle=0):
        bg, fg = (9, 249) if black else (248, 8)
        while size > 9 and font(size, True).getlength(s) > width - 18:
            size -= 1
        box = Image.new("LA", (width, height), (bg, 255))
        ImageDraw.Draw(box).text(
            (9, height // 2), s, font=font(size, True), anchor="lm", fill=(fg, 255)
        )
        box = box.rotate(angle, expand=True, resample=Image.Resampling.BICUBIC)
        im.paste(box.getchannel(0), (x, y), box.getchannel(1))

    cost = re.findall(r"{(.*?)}", c.get("mana_cost", ""))
    step = min(52, 340 // max(len(cost), 1))

    def label(text, x, y, width, size, family):
        while size > 10 and font(size, True, family).getlength(text) > width:
            size -= 1
        d.text((x, y), text, font=font(size, True, family), anchor="lm", fill=8)

    if classic:
        strip(c["name"].upper(), 23, 29, 699 - step * len(cost), 74, True, 55, -1)
    elif folio:
        label(c["name"], 42, 63, 674 - step * len(cost), 55, "serif")
        label(c["type_line"], 44, 116, 660, 26, "sans")
    else:
        label(c["name"].upper(), 30, 62, 680 - step * len(cost), 65, "display")
        label(c["type_line"].upper(), 38, top - 46, 670, 32, "display")
        d.line((36, top - 20, 714, top - 20), fill=8, width=3)
    for i, v in enumerate(cost):
        x = 726 - step * (len(cost) - i)
        d.ellipse((x, 44, x + step, 44 + step), fill=250, outline=0, width=3)
        d.text(
            (x + step / 2, 44 + step / 2),
            v,
            font=font(int(step / max(2, len(v))), True),
            anchor="mm",
            fill=0,
        )
    if classic:
        d.polygon(
            [(0, top - 10)]
            + [(x, top + rng.randint(-15, -4)) for x in range(0, 751, 5)]
            + [(750, 1050), (0, 1050)],
            fill=243,
        )
        strip(c["type_line"], 32, top - 74, 684, 55, True, 32, 1)
    for i, line in enumerate(lines):
        centered = folio and len(lines) <= 2
        d.text(
            (375 if centered else 46, top + i * (size + 9)),
            line,
            font=ft,
            fill=6,
            anchor="ma" if centered else "la",
        )
    d.line((40, 955, 710, 955), fill=0, width=3)
    strip(
        "PLAYTEST  /  "
        + style.upper()
        + "   •   "
        + c.get("set", "").upper()
        + " "
        + c.get("collector_number", "")
        + "  "
        + c.get("rarity", "").upper(),
        31,
        963,
        478,
        30,
        False,
        17,
    )
    strip("ART  /  " + h["artist"], 31, 994, 478, 28, False, 16)
    stat = (
        c["power"] + " / " + c["toughness"]
        if "power" in c
        else c.get("loyalty", c.get("defense", ""))
    )
    if stat:
        strip(stat, 535, 964, 178, 61, True, 40, -2)
    for _ in range(22000):
        x, y = rng.randrange(750), rng.randrange(1050)
        im.putpixel((x, y), rng.choice([35, 218]))
    d.rectangle((0, 0, 749, 1049), outline=7, width=13)
    if style == "inverse":
        im = ImageOps.invert(im)
    elif style == "glitch":
        im = glitch(
            im, h["sha"], max(y0, 120), min(y0 + height, top - 90 if classic else top)
        )
    info = PngInfo()
    if not classic:
        info.add_text("Layout", layout)
    if "source" in h:
        info.add_itxt(
            "ZinePress",
            json.dumps(
                {
                    k: h[k]
                    for k in (
                        "title",
                        "artist",
                        "source",
                        "image",
                        "public_domain",
                        "provider",
                        "record_id",
                        "id",
                        "rights",
                        "sha",
                        "query",
                    )
                    if k in h
                }
            ),
        )
    im.save(path, dpi=(300, 300), pnginfo=info)


def demo(root):
    im = Image.new("L", (750, 950), 18)
    d = ImageDraw.Draw(im)
    r = random.Random(18)
    for i in range(850):
        a = r.random() * 6.283
        l = r.randrange(175, 620)
        d.line(
            (375, 450, 375 + l * math.cos(a), 450 + l * math.sin(a)),
            fill=r.randrange(50, 255),
            width=r.randrange(1, 5),
        )
    for i in range(210, 0, -1):
        d.ellipse(
            (375 - i, 450 - i, 375 + i, 450 + i), fill=int(255 * (1 - i / 210) ** 0.18)
        )
    d.ellipse((197, 263, 560, 626), fill=0)
    im.save(root / "sample.png")
    return dict(
        name="Sol Ring",
        mana_cost="{1}",
        type_line="Artifact",
        oracle_text="{T}: Add {C}{C}.",
    )
