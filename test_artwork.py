import io
import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.error import HTTPError

from PIL import Image

from zinepress.artwork import Candidate, Search, commons, met, smithsonian
from zinepress.matching import choose


class ArtworkTests(unittest.TestCase):
    def test_cross_provider_duplicates_and_ranking(self):
        def candidate(key, title):
            return Candidate(
                "met", key, key, title, "A", "source", key, "isPublicDomain=true"
            )

        results = [candidate("1", "Eclipse"), candidate("2", "Solar eclipse")]
        requested = []

        def get(url):
            requested.append(url)
            image = Image.new("L", (9, 8))
            if url == "1":
                image.putdata([255, 0, 255, 0, 255, 0, 255, 0, 255] * 8)
            buf = io.BytesIO()
            image.save(buf, "PNG")
            return buf.getvalue()

        history = [dict(provider="artic", id="1", name="Other", sha="other", hash=0)]
        with (
            TemporaryDirectory() as tmp,
            patch.dict("zinepress.artwork.SOURCES", met=lambda *_: results),
        ):
            h = choose(
                dict(name="Sol Ring", type_line="Artifact"),
                ["solar eclipse"],
                history,
                Path(tmp),
                False,
                get,
                Search(get, ["met"]),
            )
        self.assertEqual(requested, ["2", "1"])
        self.assertEqual((h["provider"], h["id"]), ("met", "1"))

    def test_met_and_outage(self):
        calls = []

        def get(url, **params):
            if "artic.edu" in url:
                calls.append(url)
                raise HTTPError(url, 403, "blocked", {}, None)
            if params:
                return {"objectIDs": [1, 2, 3]}
            data = dict(
                title="Solar Eclipse", primaryImageSmall="image", objectURL="source"
            )
            if url[-1] != "3":
                data["isPublicDomain"] = url.endswith("1")
            return json.dumps(data).encode()

        search = Search(get, ["artic", "met"])
        for q in ("Solar", "Eclipse"):
            self.assertEqual([a.id for a in search.candidates(q)], ["1"])
        self.assertEqual(len(calls), 1)

    def test_commons(self):
        def page(i, **fields):
            info = dict(
                mime="image/jpeg",
                thumburl="image",
                descriptionurl="source",
                extmetadata={k: dict(value=v) for k, v in fields.items()},
            )
            return dict(pageid=i, title="File:Eclipse.jpg", imageinfo=[info])

        pd = dict(License="pd", LicenseShortName="Public domain", Copyrighted="False")
        pages = [
            page(1, Artist="<b>A &amp; B</b>", **pd),
            page(2),
            page(3, Restrictions="restricted", **pd),
            page(4, License="cc-by"),
        ]
        results = list(
            commons(
                lambda *a, **k: dict(query=dict(pages=dict(enumerate(pages)))),
                "eclipse",
            )
        )
        self.assertEqual([(a.id, a.artist) for a in results], [("1", "A & B")])

    @patch.dict(os.environ, SMITHSONIAN_API_KEY="fixture")
    def test_smithsonian_media_rights(self):
        media = [
            dict(
                type="Images",
                content="https://ids.si.edu/image",
                id=str(i),
                usage=usage,
            )
            for i, usage in enumerate(
                [{}, dict(access="CC0"), dict(access="restricted")]
            )
        ]
        data = dict(
            record_link="source",
            metadata_usage=dict(access="CC0"),
            online_media=dict(media=media),
        )
        row = dict(id="a", title="Eclipse", content=dict(descriptiveNonRepeating=data))
        self.assertEqual(
            [
                a.id
                for a in smithsonian(
                    lambda *a, **k: dict(response=dict(rows=[row])), "eclipse"
                )
            ],
            ["1"],
        )
