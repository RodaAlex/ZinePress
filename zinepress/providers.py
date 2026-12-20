import hashlib
import json
import time
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


def get(url, **params):
    url += "?" + urlencode(params, doseq=True) if params else ""
    for delay in (1, 3, 0):
        time.sleep(0.35)
        try:
            with urlopen(
                Request(
                    url,
                    headers={
                        "User-Agent": "ZinePress/1.0 (personal deck renderer)",
                        "Accept": "application/json,image/jpeg,*/*",
                    },
                ),
                timeout=25,
            ) as r:
                data = r.read()
            return data if not params else json.loads(data)
        except HTTPError as e:
            if not delay or e.code not in (429, 500, 502, 503, 504):
                raise
            time.sleep(max(delay, int(e.headers.get("Retry-After", "0"))))


def digest(b):
    return hashlib.sha256(b).hexdigest()


def lookup(name, session, refresh, get):
    key = digest(name.lower().encode())
    card = None if refresh else session.card(key)
    if card is None:
        card = get("https://api.scryfall.com/cards/named", exact=name)
        session.save_card(key, card)
    return card


def search(get, q):
    result = get(
        "https://api.artic.edu/api/v1/artworks/search",
        limit=40,
        fields="id,title,artist_title,image_id,is_public_domain,thumbnail",
        **{
            "query[bool][filter][term][is_public_domain]": "true",
            "query[bool][must][multi_match][query]": q,
            "query[bool][must][multi_match][fields][]": ["title", "thumbnail.alt_text"],
        },
    )
    return result
