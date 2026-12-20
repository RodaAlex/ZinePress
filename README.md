# ZinePress

**Turn a Magic: The Gathering decklist into a set of photocopied and color-glitched playtest cards.** ZinePress pairs card data with public-domain artwork, then uses Python and Pillow to crop, typeset and print each design to a 300 dpi PNG.

![Four ZinePress cards showing Sol Ring, both faces of Etali and Lightning Bolt in three different layouts](docs/images/review.png)

*One run of [deck.txt](deck.txt), shown in the xerox treatment. From left to right, Sol Ring uses Folio, Etali’s front uses Classic, and its reverse and Lightning Bolt use Broadside. This review sheet was assembled for the README. The CLI exports individual cards.*

## From the archive to the card

What does a mana rock look like through the lens of a space mission? For Sol Ring, the hint `eclipse` led to an image of a dark disc surrounded by a bright corona. The ring survives the loss of color and most of the midtones. That makes it a useful test of the whole process, from the search query to the final photocopy.

These are the four images used above, in the same order. Select a credit to open the original collection record on Wikimedia Commons.

| Sol Ring | Etali, Primal Conqueror | Etali, Primal Sickness | Lightning Bolt |
| --- | --- | --- | --- |
| ![Solar eclipse photographed from Artemis II](docs/images/eclipse.jpg) | ![Apatosaurus reconstruction from The Dinosaur Quarry](docs/images/dinosaur.jpg) | ![Mount Tambora seen from orbit](docs/images/volcano.jpg) | ![Lightning storm over Türkiye at night](docs/images/lightning-storm.jpg) |
| [Artemis II eclipse · NASA](https://commons.wikimedia.org/wiki/File:Solar_eclipse_taken_from_Artemis_II_-_April_2026.jpg) | [The Dinosaur Quarry, 1958 · J. M. Good, G. F. Stucker and T. E. White](https://commons.wikimedia.org/wiki/File:Apatosaurus_reconstruction,_from_US_government_pamphlet_%22The_Dinosaur_Quarry%22,_1958.jpg) | [Mount Tambora · NASA Expedition 20](https://commons.wikimedia.org/wiki/File:Mount_Tambora_Volcano,_Sumbawa_Island,_Indonesia.jpg) | [Lightning over Türkiye · NASA Expedition 70](https://commons.wikimedia.org/wiki/File:Lightning_Storm_over_T%C3%BCrkiye_\(153092\).jpg) |

Etali shows why the two faces get separate searches. The first shows a dinosaur, the second a volcanic crater. The wide dinosaur illustration also exposed a layout problem during development. A portrait crop cut off the animal’s head, so the renderer now fits very wide images inside the available space to preserve the silhouette.

### Design reference

<img src="docs/images/zeta-reference.jpg" alt="The Zeta Set display with several title fonts, inverted cards and different text placements" width="500">

*[Secret Lair × MSCHF, The Zeta Set · reference image source](https://www.ebay.com/itm/137692004918). This promotional image illustrates the design inspiration. It is separate from the public-domain artwork used by the generator.*

The Zeta Set inspired the mix of typefaces, loose alignment and photocopied textures. ZinePress treats **layout** and **print treatment** as independent choices. A deck can mix serif titles, pasted labels and heavy headlines while keeping a consistent ink treatment. The artwork comes from existing collections. The procedural part is how ZinePress finds, combines and prints the ingredients.

## Try it offline

Use Python 3.10 or newer with Arial or DejaVu Sans installed. On Windows, substitute `py` for `python` if needed. From the repository root, install Pillow and render the procedural eclipse.

```sh
python -m pip install -r requirements.txt
python press.py --demo --layout classic --styles xerox inverse glitch
```

| Xerox | Inverse | Glitch |
| --- | --- | --- |
| ![Sol Ring in a dithered photocopy treatment](Sol-Ring-xerox-demo.png) | ![Sol Ring with the entire card inverted](Sol-Ring-inverse-demo.png) | ![Sol Ring with cyan, magenta and yellow stripes](Sol-Ring-glitch-demo.png) |
| High-contrast black and white | Full-card negative including text, background and frame | Cyan, magenta and yellow stripes with offset color channels |

Glitch varies the stripes and image bleed by artwork, keeping the lettering aligned. The older halftone screen remains available with `--styles dots`.

The demo makes no network requests. Each run prints its own output folder under `studio/`. Open the PNGs at full size to compare the texture.

## Render a deck

```sh
python press.py deck.txt --styles xerox inverse glitch
```

The [sample deck](deck.txt) contains three entries and four faces. A successful run with all three treatments produces **12 PNGs**. Live search results can change between runs.

```text
1 Sol Ring | eclipse
1 Etali, Primal Conqueror | dinosaur ; volcano
1 Lightning Bolt | lightning storm
```

- Use one English card name per line. Quantities are optional and do not multiply the output. Remove section headings. Blank lines and lines starting with `#` or `//` are ignored.
- Add a visual hint after `|` to guide the first search. Separate face hints with `;` in face order. Without a hint, the search uses the card name, creature types and related terms.
- Start with a concrete subject. If a result feels wrong, try a more specific phrase such as `solar eclipse` or `volcanic eruption`.

### Choose a layout

| Option | What changes |
| --- | --- |
| `--layout auto` | Default. The face name and seed select a consistent layout across treatments. |
| `--layout classic` | Angled strips and a torn rules panel over the image. |
| `--layout folio` | Serif title, framed image and centered short rules. |
| `--layout broadside` | Condensed headline and a bold type line below the image. |

```sh
python press.py deck.txt --seed 1 --styles xerox inverse glitch
python press.py deck.txt --layout folio
```

Increasing the seed by one rotates the automatic layouts. Fixed layouts ignore the seed. The seed controls layout selection only. Fonts depend on the system, with sans-serif fallbacks. Folio and Broadside add a suffix to the PNG filename.

## How artwork selection works

1. **Resolve the card.** [Scryfall](https://scryfall.com/) receives the card name and supplies rules, mana cost, type and face data. ZinePress handles each face separately.
2. **Search the collections.** The selected providers receive visual keywords. For each query, ZinePress merges eligible results across sources. A provider failure is reported on stderr and other sources can continue.
3. **Rank the results.** Whole words, phrase matches, titles and related subject words influence the score. Unrequested maps, logos and similar items score lower. Ranking currently uses metadata. It cannot tell whether a subject is visible in the final crop.
4. **Check for duplicates.** New selections skip previously used provider/image IDs, matching SHA-256 digests and difference hashes within four bits. Cropped duplicates can slip through. A repeated face normally reuses its selected artwork.
5. **Render and credit.** Pillow fits the art, applies the treatment, wraps the rules and adds seeded texture. The PNG’s `ZinePress` text field includes the source record, artist, rights evidence, search query and image digest for live selections.

### Select providers

| CLI name | Collection | Eligibility check |
| --- | --- | --- |
| `artic` | Art Institute of Chicago | Public-domain flag |
| `met` | Metropolitan Museum of Art | Public-domain flag, up to three title matches per query |
| `commons` | Wikimedia Commons | Public domain or CC0, marked uncopyrighted with no reported restrictions |
| `smithsonian` | Smithsonian Open Access | CC0 on the individual image |

The first three are enabled by default. An explicit list limits the search and sets tie order. Put the deck path first. Smithsonian requires a local `SMITHSONIAN_API_KEY` environment variable. Keep keys out of deck files and version control.

```sh
python press.py deck.txt --providers met commons
python press.py deck.txt --providers smithsonian met commons
```

Chicago returned HTTP 403 during development and Commons occasionally reported busy searches. Some failures disable a provider for the rest of the batch. If a card fails, the CLI continues with the remaining entries and exits with a nonzero status.

## Keep or replace an artwork choice

By default, one invocation is one session. SQLite history lives in memory. Temporary artwork and metadata are cleaned up on exit. The PNGs stay in a unique folder such as `studio/deck-2026-12-20_12-00-00/`. A later run starts with a fresh history and leaves earlier output folders alone.

For a deck you plan to revise, use `--persistent` from the first run. One file, `studio/zinepress.sqlite3`, stores Scryfall metadata, artwork choices and successful render history across sessions. Only the finished cards go in each run folder. Downloaded originals are temporary in both modes. Use one writer at a time.

On first use, persistent mode imports earlier hashed card JSON files and `studio/history.jsonl` without changing them. Existing original images can still be reused. New runs create no per-card JSON files or permanent source images.

```sh
python press.py deck.txt --persistent
```

To replace one card, copy its line into `retry.txt`, adjust the hint and run the following command.

```sh
python press.py retry.txt --persistent --fresh
```

Without `--fresh`, the latest saved choice wins even if hints or providers change. When the original is no longer local, ZinePress downloads it again and checks its SHA-256 digest. This requires internet access. If the image changed or disappeared, use `--fresh` to choose a replacement. Use `--refresh` to update Scryfall metadata.

## Printing and scope

Each PNG is **750 × 1050 pixels at 300 dpi**, or 2.5 × 3.5 inches at actual size, without print bleed. Glitch uses RGB color. The other treatments use grayscale. Check dense rules, artist credits and crops before printing. Mana uses letter tokens. Split and Adventure faces render separately. Specialized frames, flavor text, watermarks and some unusual mechanics are omitted.

ZinePress is an independent project for personal playtesting. Generated cards carry a PLAYTEST label. The artwork filters apply only to the selected images. Check the linked source records before sharing. The project does not include official mana graphics or logos in its generated layouts.

## Development

The working application is a Python CLI. [press.py](press.py) calls the [generation service](zinepress/services.py). The [zinepress package](zinepress/) separates deck parsing, provider requests, artwork matching, session storage and rendering. This lets the offline tests exercise the same pipeline with fixture responses.

```sh
python test_press.py
python -m unittest test_sessions test_artwork test_design
```

Planned work includes Moxfield imports, more collections, optional CLIP image ranking, per-face approval and regeneration, engraving and collage treatments, improved mana typography and printable PDF sheets. A FastAPI backend and Angular review interface will share the generation pipeline with the CLI.
