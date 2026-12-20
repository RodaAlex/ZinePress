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
    failed = 0
    for entry in parse(rows):
        name = entry.name
        print(name)
        try:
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
                        args.fresh,
                        get,
                        search,
                        session.legacy,
                    )
                )
                layout = rendering.layout_for(
                    c["name"], getattr(args, "layout", "auto"), getattr(args, "seed", 0)
                )
                for style in args.styles:
                    slug = re.sub("[^a-zA-Z0-9]+", "-", c["name"]).strip("-")
                    suffix = "" if layout == "classic" else "-" + layout
                    path = output / f"{slug}-{style}-{h['sha'][:9]}{suffix}.png"
                    rendering.render(c, h, style, path, root, layout)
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
    return int(bool(failed))
