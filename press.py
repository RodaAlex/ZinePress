"""CLI and compatibility functions for the original prototype."""

import argparse
import io
import os
import sys
from pathlib import Path

from PIL import Image

from zinepress import artwork, matching, rendering, services
from zinepress.providers import get
from zinepress.storage import run_folder, session

root = Path("studio")


def demo():
    return rendering.demo(root)


def choose(c, hints, history):
    return matching.choose(c, hints, history, root, args.fresh, get)


def render(c, h, style, path):
    return rendering.render(c, h, style, path, root)


def run():
    with session(root, args.persistent) as current:
        output = run_folder(root, args.deck, args.demo)
        print("Output folder", output)
        return services.generate(args, current, output, get)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("deck", nargs="?", default="deck.txt")
    p.add_argument(
        "--copies",
        choices=("same", "unique", "mixed"),
        default="same",
        help="reuse, find distinct artwork, or vary layouts and styles for copies",
    )
    p.add_argument(
        "--unique-lands",
        action="store_true",
        help="find distinct artwork for each basic land copy",
    )
    for option in ["demo", "fresh", "refresh"]:
        p.add_argument("--" + option, action="store_true")
    p.add_argument(
        "--styles",
        nargs="+",
        choices=["xerox", "inverse", "glitch", "dots"],
        default=["xerox"],
    )
    p.add_argument(
        "--persistent",
        action="store_true",
        help="reuse card data and artwork history in studio/zinepress.sqlite3",
    )
    p.add_argument(
        "--providers",
        nargs="+",
        choices=tuple(artwork.SOURCES),
        default=artwork.DEFAULT,
    )
    p.add_argument("--layout", choices=("auto", *rendering.LAYOUTS), default="auto")
    p.add_argument(
        "--seed", type=int, default=0, help="stable layout variation for auto"
    )
    args = p.parse_args()
    if "smithsonian" in args.providers and not os.getenv("SMITHSONIAN_API_KEY"):
        p.error("Smithsonian requires SMITHSONIAN_API_KEY")
    sys.exit(run())
