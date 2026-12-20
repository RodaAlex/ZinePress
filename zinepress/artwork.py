"""Normalize eligible artwork records before ranking or downloading images."""

import html
import json
import os
import re
import sys
from dataclasses import dataclass
from urllib.error import HTTPError

from .providers import search


@dataclass(frozen=True)
class Candidate:
    provider: str
    record_id: str
    id: str
    title: str
    artist: str
    source: str
    image: str
    rights: str
    description: str = ""


def chicago(get, q):
    result = search(get, q)
    for a in result["data"]:
        key = a.get("image_id")
        if key and a.get("is_public_domain") is True and a.get("title"):
            yield Candidate(
                "artic",
                str(a["id"]),
                key,
                a["title"],
                a.get("artist_title") or "Unknown",
                f"https://www.artic.edu/artworks/{a['id']}",
                f"{result['config']['iiif_url']}/{key}/full/843,/0/default.jpg",
                "is_public_domain=true",
                (a.get("thumbnail") or {}).get("alt_text") or "",
            )


def met(get, q):
    base = "https://collectionapi.metmuseum.org/public/collection"
    results = get(base + "/v1.1/search", q=q, hasImages="true", title="true", limit=3)
    for key in results["objectIDs"] or []:
        if not isinstance(key, int):
            continue
        a = json.loads(get(f"{base}/v1/objects/{key}"))
        url = a.get("primaryImageSmall")
        if (
            a.get("isPublicDomain") is True
            and url
            and a.get("title")
            and a.get("objectURL")
        ):
            yield Candidate(
                "met",
                str(key),
                str(key),
                a["title"],
                a.get("artistDisplayName") or "Unknown",
                a["objectURL"],
                url,
                "isPublicDomain=true",
            )


def plain(value):
    return " ".join(html.unescape(re.sub("<[^>]*>", " ", value or "")).split())


class CommonsError(ValueError):
    pass


def commons(get, q):
    try:
        yield from commons_pages(get, q + " haswbstatement:P6216=Q19652")
    except CommonsError as exc:
        if str(exc) != "cirrussearch-too-busy-error":
            raise
        yield from commons_pages(get, q)


def commons_pages(get, q):
    result = get(
        "https://commons.wikimedia.org/w/api.php",
        action="query",
        format="json",
        generator="search",
        gsrsearch=q + " filetype:bitmap",
        gsrnamespace=6,
        gsrlimit=24,
        prop="imageinfo",
        iiprop="url|extmetadata|mime",
        iiurlwidth=843,
        iiextmetadatafilter="License|LicenseShortName|Copyrighted|Restrictions|Artist|ImageDescription",
    )
    if "error" in result:
        raise CommonsError(result["error"].get("code", "unknown"))
    pages = result.get("query", {}).get("pages", {})
    for page in sorted(pages.values(), key=lambda p: p.get("index", 0)):
        for info in page.get("imageinfo", []):
            m = {k: v.get("value") for k, v in info.get("extmetadata", {}).items()}
            if (
                m.get("Copyrighted") != "False"
                or m.get("Restrictions")
                or (m.get("License"), m.get("LicenseShortName"))
                not in {("pd", "Public domain"), ("cc-zero", "CC0")}
            ):
                continue
            url = info.get("thumburl")
            if (
                not url
                or not info.get("descriptionurl")
                or info.get("mime") not in ("image/jpeg", "image/png")
            ):
                continue
            key = str(page["pageid"])
            yield Candidate(
                "commons",
                key,
                key,
                page["title"].removeprefix("File:"),
                plain(m.get("Artist")) or "Unknown",
                info["descriptionurl"],
                url,
                m["LicenseShortName"],
                plain(m.get("ImageDescription")),
            )


def smithsonian(get, q):
    token = os.getenv("SMITHSONIAN_API_KEY")
    if not token:
        raise ValueError("set SMITHSONIAN_API_KEY")
    result = get(
        "https://api.si.edu/openaccess/api/v1.0/search",
        q=f'"{q}" AND online_media_type:Images AND media_usage:CC0',
        rows=25,
        api_key=token,
    )
    for row in result["response"]["rows"]:
        content = row["content"]
        data = content["descriptiveNonRepeating"]
        source = data.get("record_link") or data.get("guid")
        names = content.get("freetext", {}).get("name", [])
        artist = next(
            (
                n["content"]
                for n in names
                if n.get("label") in ("Artist", "Creator", "Photographer", "Maker")
                and n.get("content")
            ),
            "Unknown",
        )
        for media in (data.get("online_media") or {}).get("media", []):
            if (media.get("usage") or {}).get("access") != "CC0" or media.get(
                "type"
            ) != "Images":
                continue
            url = media.get("content")
            if (
                source
                and media.get("id")
                and row.get("title")
                and url
                and url.startswith("https://ids.si.edu/")
            ):
                yield Candidate(
                    "smithsonian",
                    row["id"],
                    media["id"],
                    row["title"],
                    artist,
                    source,
                    url + ("&" if "?" in url else "?") + "max=1000",
                    "CC0",
                )


SOURCES = {"artic": chicago, "met": met, "commons": commons, "smithsonian": smithsonian}
DEFAULT = ("artic", "met", "commons")


def tokens(text):
    return re.findall(r"[^\W_]+", text.casefold())


def relevance(a, q):
    words = [
        w
        for w in tokens(q)
        if w
        not in {"the", "of", "and", "a", "an", "in", "on", "to", "for", "from", "with"}
    ]
    if not words:
        return 0
    title = tokens(a.title)
    body = tokens(a.description)
    matches = [w for w in words if w in title or w in body or w + "s" in title + body]
    if not matches:
        return 0
    # A storm without lightning or a bolt of fabric is a weak match.
    if "lightning" in words and "lightning" not in matches:
        return 0
    score = 12 * len(matches) / len(words) + 4 * sum(w in title for w in matches)
    phrase = " ".join(words)
    if " " + phrase + " " in " " + " ".join(title) + " ":
        score += 5
    if " ".join(title).removeprefix("the ") == phrase:
        score += 3
    context = set(title + body)
    for subject, cues in {
        "eclipse": {"solar", "lunar", "sun", "moon", "corona"},
        "dinosaur": {
            "skeleton",
            "fossil",
            "reconstruction",
            "tyrannosaurus",
            "iguanodon",
        },
        "volcano": {"eruption", "lava", "erupting", "ash"},
        "lightning": {"strike", "sky", "storm", "thunderstorm", "bolts"},
    }.items():
        if subject in words:
            score += 4 * min(2, len(context & cues))
    if set(title) & {
        "map",
        "logo",
        "flag",
        "stamp",
        "diagram",
        "index",
        "contents",
        "newspaper",
    } - set(words):
        score -= 10
    return score


class Search:
    def __init__(self, get, names):
        self.get = get
        self.names = tuple(dict.fromkeys(names))
        self.disabled = set()

    def candidates(self, q):
        ranked = []
        for name in self.names:
            if name in self.disabled:
                continue
            try:
                for a in SOURCES[name](self.get, q):
                    score = relevance(a, q)
                    if score > 0:
                        ranked.append((score, a))
            except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
                reason = type(exc).__name__
                if isinstance(exc, CommonsError):
                    reason = str(exc)
                    if reason in ("ratelimited", "maxlag"):
                        self.disabled.add(name)
                if isinstance(exc, HTTPError):
                    reason = f"HTTP {exc.code}"
                    if exc.code in (401, 403, 410, 429):
                        self.disabled.add(name)
                print(f"  {name} search unavailable ({reason})", file=sys.stderr)
        return [a for _, a in sorted(ranked, key=lambda pair: pair[0], reverse=True)]
