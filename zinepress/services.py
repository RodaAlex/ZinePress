import json
import re
import sys
import time
from pathlib import Path

from . import artwork, matching, providers, rendering
from .imports import parse


def generate(args, session, output, get):
    root = session.root
    search = artwork.Search(get, getattr(args, "providers", artwork.DEFAULT))
    rows = (
        ["Sol Ring"]
        if args.demo
        else Path(args.deck).read_text(encoding="utf-8-sig").splitlines()
    )
    manifest = {}
    face_counts = {}
    styles = list(dict.fromkeys(args.styles))
    failed = 0
    for entry in parse(rows):
        name = entry.name
        print(name)
        try:
            if entry.quantity < 1:
                raise ValueError("Quantity must be positive")
            card = (
                rendering.demo(root)
                if args.demo
                else providers.lookup(name, session, args.refresh, get)
            )
            if card["name"].lower() != name.lower() and name.lower() not in [
                f["name"].lower() for f in card.get("card_faces", [])
            ]:
                raise ValueError("Unexpected card")
            for i, face in enumerate(card.get("card_faces") or [{}]):
                c = {**card, **face}
                hints = entry.hints
                mode = getattr(args, "copies", "same")
                if (
                    getattr(args, "unique_lands", False)
                    and "Basic" in c["type_line"].split()
                    and "Land" in c["type_line"].split()
                ):
                    mode = "unique"
                start = face_counts.get(c["name"], 0)
                face_counts[c["name"]] = start + entry.quantity
                quantity = entry.quantity if mode == "same" else 1
                for copy in range(start, start + entry.quantity, quantity):
                    h = (
                        dict(
                            name=name,
                            file="sample.png",
                            sha="demo",
                            artist="Procedural eclipse",
                        )
                        if args.demo
                        else matching.choose(
                            c,
                            [hints[i].strip()] if i < len(hints) else [],
                            session.history,
                            root,
                            (args.fresh if copy == 0 else mode == "unique"),
                            get,
                            search,
                            session.legacy,
                        )
                    )
                    layout = rendering.layout_for(
                        c["name"],
                        getattr(args, "layout", "auto"),
                        getattr(args, "seed", 0) + (copy if mode == "mixed" else 0),
                    )
                    selected = (
                        [styles[copy % len(styles)]] if mode == "mixed" else styles
                    )
                    for style in selected:
                        slug = re.sub("[^a-zA-Z0-9]+", "-", c["name"]).strip("-")
                        suffix = "" if layout == "classic" else "-" + layout
                        path = output / f"{slug}-{style}-{h['sha'][:9]}{suffix}.png"
                        if path.name in manifest:
                            manifest[path.name]["quantity"] += quantity
                            continue
                        rendering.render(c, h, style, path, root, layout)
                        manifest[path.name] = dict(
                            file=path.name,
                            name=c["name"],
                            style=style,
                            quantity=quantity,
                        )
                        print(path)
                        if not args.demo:
                            event = dict(
                                h,
                                style=style,
                                layout=layout,
                                output=str(path),
                                time=time.time(),
                            )
                            session.record(event)
        except Exception as e:
            failed += 1
            print(name, e, file=sys.stderr)
    if not args.demo:
        (output / "manifest.json").write_text(
            json.dumps({"cards": list(manifest.values())}, indent=2, ensure_ascii=False)
            + "\n",
            encoding="utf8",
        )
    return int(bool(failed))
