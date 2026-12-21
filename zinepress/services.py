import json
import re
import sys
import time
from pathlib import Path

from . import artwork, matching, providers, rendering
from .imports import parse


def write_retry(path, entry, quantity, stage, error, face, face_count):
    hints = list(entry.hints)
    hints.extend([""] * (face_count - len(hints)))
    # Keep diagnostics on one comment line so the file remains valid deck input.
    reason = " ".join(str(error).splitlines())
    subject = f" ({face})" if face and face != entry.name else ""
    with path.open("a", encoding="utf-8") as retry:
        retry.write(f"# {stage}{subject}: {reason}\n")
        retry.write(f"{quantity} {entry.name} | {' ; '.join(hints)}\n\n")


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
    retry_path = output / "retry.txt"
    for entry in parse(rows):
        name = entry.name
        print(name)
        stage = "Deck entry"
        face_name = None
        face_count = 1
        remaining = entry.quantity
        try:
            if entry.quantity < 1:
                raise ValueError("Quantity must be positive")
            stage = "Scryfall lookup"
            card = (
                rendering.demo(root)
                if args.demo
                else providers.lookup(name, session, args.refresh, get)
            )
            if card["name"].lower() != name.lower() and name.lower() not in [
                f["name"].lower() for f in card.get("card_faces", [])
            ]:
                raise ValueError("Unexpected card")
            faces = card.get("card_faces") or [{}]
            face_count = len(faces)
            for i, face in enumerate(faces):
                c = {**card, **face}
                face_name = c["name"]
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
                    stage = "Artwork search"
                    if face_count == 1:
                        remaining = start + entry.quantity - copy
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
                    stage = "Rendering"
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
                write_retry(retry_path, entry, remaining, stage, e, face_name, face_count)
    if not args.demo:
        if failed:
            print(f"Failed entries: {failed}. Edit {retry_path} and rerun with the same options.", file=sys.stderr)
        (output / "manifest.json").write_text(
            json.dumps({"cards": list(manifest.values())}, indent=2, ensure_ascii=False)
            + "\n",
            encoding="utf8",
        )
    return int(bool(failed))
