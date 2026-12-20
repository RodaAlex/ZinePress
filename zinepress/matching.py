import io
from dataclasses import asdict
from pathlib import Path

from PIL import Image

from .artwork import Search
from .providers import digest


def terms(c):
    t = c["type_line"].split("—")[-1].split()
    n = c["name"].split(",")[0]
    mapping = {
        "wizard": "magician",
        "dinosaur": "prehistoric",
        "goblin": "grotesque",
        "zombie": "skeleton",
        "island": "seascape",
        "swamp": "marsh",
        "plains": "landscape",
        "elf": "fairy",
        "vampire": "bat",
        "knight": "armored knight",
        "merfolk": "mermaid",
        "druid": "sacred grove",
        "angel": "winged angel",
        "cleric": "priest",
        "rogue": "thief",
        "warrior": "battle",
        "shaman": "ritual",
        "elemental": "tempest",
        "golem": "stone statue",
        "sphinx": "sphinx sculpture",
        "phoenix": "firebird",
        "kraken": "giant squid",
        "leviathan": "sea monster",
        "treefolk": "ancient tree",
        "fungus": "mushroom",
        "equipment": "armor",
    }
    words = [
        w.lower()
        for w in n.split()
        if len(w) > 3 and w.lower() not in ("with", "from", "into", "that")
    ]
    keys = (
        [
            k
            for k in reversed(t)
            if k.casefold()
            not in {"elder", "legendary", "creature", "human", "artifact"}
        ]
        if "Creature" in c["type_line"]
        else []
    )
    if "lightning" in words:
        words = [w for w in words if w != "bolt"]
    aliases = [mapping[k.lower()] for k in keys + words if k.lower() in mapping]
    if "Equipment" in t:
        aliases.append(mapping["equipment"])
    return list(dict.fromkeys(keys + [n] + words + aliases))


def fingerprint(im):
    a = im.convert("L").resize((9, 8)).tobytes()
    return sum((a[i] > a[i + 1]) << i for i in range(72) if i % 9 != 8)


def restore(h, root, legacy, get):
    filename = h["file"]
    if Path(filename).name != filename or filename in ("", ".."):
        raise ValueError("Invalid artwork filename in history")
    target = root / filename
    if target.is_file():
        return True
    if legacy is None:
        return False
    old = legacy / filename
    data = old.read_bytes() if old.is_file() else None
    if data is None or digest(data) != h["sha"]:
        if not h.get("image"):
            return False
        try:
            data = get(h["image"])
        except OSError as exc:
            raise ValueError(
                "Saved artwork unavailable. Retry or use --fresh for a replacement."
            ) from exc
        if digest(data) != h["sha"]:
            raise ValueError("Saved artwork changed. Use --fresh for a replacement.")
    target.write_bytes(data)
    return True


def choose(c, hints, history, root, fresh, get, search=None, legacy=None):
    search = search or Search(get, ("artic",))
    if not fresh:
        for h in reversed(history):
            if h["name"] == c["name"] and restore(h, root, legacy, get):
                return h
    seen = {(h.get("provider", "artic"), h["id"]) for h in history}
    queries = {}
    extra = {
        "eclipse": "solar eclipse",
        "dinosaur": "tyrannosaurus",
        "lightning storm": "lightning strike",
    }
    for term in hints + terms(c):
        queries.setdefault(term.casefold(), term)
        if term.casefold() in extra:
            queries.setdefault(extra[term.casefold()], extra[term.casefold()])
    for q in queries.values():
        if not q:
            continue
        print("  Searching", q)
        for a in search.candidates(q):
            key = (a.provider, a.id)
            if key in seen:
                continue
            seen.add(key)
            try:
                b = get(a.image)
                sha = digest(b)
                if any(h["sha"] == sha for h in history):
                    continue
                with Image.open(io.BytesIO(b)) as im:
                    f = fingerprint(im)
                    suffix = ".png" if im.format == "PNG" else ".jpg"
            except (OSError, ValueError, Image.DecompressionBombError) as e:
                print("  Image skipped", a.provider, e)
                continue
            if any((h["hash"] ^ f).bit_count() <= 4 for h in history):
                continue
            file = sha + suffix
            (root / file).write_bytes(b)
            print("  Selected", a.provider, a.source)
            data = asdict(a)
            data.pop("description")
            return dict(
                data,
                name=c["name"],
                sha=sha,
                hash=f,
                file=file,
                query=q,
                public_domain=True,
            )
        if search.disabled == set(search.names):
            raise ValueError("All artwork providers unavailable")
    raise ValueError("No unused public-domain match. Add a visual hint after |")
