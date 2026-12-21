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

- Use one English card name per line. Remove section headings. Blank lines and lines starting with `#` or `//` are ignored.
- Add a visual hint after `|` to guide the first search. Separate face hints with `;` in face order. Without a hint, the search uses the card name, creature types and related terms.
- Start with a concrete subject. If a result feels wrong, try a more specific phrase such as `solar eclipse` or `volcanic eruption`.

### Print multiple copies

Save these lines as `lands.txt` and run `python press.py lands.txt`. With all three cards successfully rendered, the folder contains three PNGs and one `manifest.json`. Point `python pdf.py` at that folder to print nine cards on one A4 sheet.

```text
5 Forest | forest
Sol Ring | eclipse
3x Lightning Bolt | lightning storm
```

Use a positive integer followed by a space, optionally with an `x` or `X`. A bare name means one copy. For a name starting with a standalone number, write the quantity explicitly, as in `1 1996 World Champion`. Repeated lines add to the count for the same design.

| Generation option | What happens with five Forests |
| --- | --- |
| `--copies same` (default) | Render one design per requested treatment and print it five times. |
| `--copies unique` | Find five different images, each rendered in every requested treatment. |
| `--copies mixed` | Reuse the same art and rotate auto layouts and requested treatments across five print slots. A fixed layout stays fixed. |
| `--unique-lands` | Override the copy mode for basic lands only, giving each copy its own artwork. |

```sh
python press.py lands.txt --unique-lands
python press.py lands.txt --copies mixed --styles xerox inverse glitch
```

The manifest lists successful designs in first-render order with their filenames, face names, treatments and print quantities. Keep it with the PNGs when moving a deck. You can edit a positive `quantity` to change a print run without generating images again. If a unique search runs out of artwork, the CLI reports the failure and keeps successful designs.

**Multiple treatments and faces count separately.** With `same` or `unique`, five Forests in three treatments give 15 printed cards. Use `zinepdf --style xerox` to print just the five Xerox copies. Both faces of a double-faced card get the requested quantity on separate print slots. The exporter does not align duplex backs.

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

## Retry failed cards

If a deck entry fails, ZinePress writes `retry.txt` beside the PNGs and `manifest.json` in that run's folder. The terminal prints the path. Successful runs skip this file. Each error is a comment that the deck parser ignores, so you can edit the card lines in place.

```text
# Scryfall lookup: HTTP Error 404: Not Found
1 Sol Rign |

# Artwork search: No unused public-domain match. Add a visual hint after |
5 Forest | woodland
```

Correct the spelling to `Sol Ring` or replace the artwork hint with a concrete phrase such as `pine forest`. From the project root, use the printed path and repeat your original generation options. For example:

```sh
python press.py "studio/deck-2026-12-20_12-00-00/retry.txt" --styles xerox inverse glitch
```

The retry creates a separate run folder. For single-face cards, only unfinished copies are requested. For cards with multiple faces the comment identifies the failed face and the whole entry runs again, preserving the semicolon-separated hints. With `--persistent`, use `--fresh` if you want to replace an existing choice.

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

## Export a print-ready PDF

From the project root, point the offline exporter at a single folder of finished cards. Substitute your own run folder for the example.

```sh
python pdf.py studio/layout-review
python pdf.py studio/layout-review --style xerox --page Letter --margin 6 --scale 98
```

To run **zinepdf** inside any card folder, install the command once from the project root in your active Python environment.

```sh
python -m pip install -e .
cd studio/layout-review
zinepdf
```

On Windows with the project virtual environment, you can also run `..\..\.venv\Scripts\zinepdf.exe` directly from a run folder under studio.

The default is a centered **3 × 3 A4** sheet with cut marks outside the grid. At 100% each card measures 63.5 × 88.9 mm. The margins are 9.75 mm left and right and 15.15 mm top and bottom. Print at **Actual size / 100%** with the matching paper size. Disable fit-to-page and check the first sheet with a ruler.

| Option | Effect |
| --- | --- |
| `--page A4` | Portrait A3, A4, A5, Letter or Legal |
| `--margin 5` | Minimum space in millimetres between the card grid and each page edge |
| `--scale 100` | Card size in percent. The grid fits as many cards as possible at this size |
| `--style glitch` | Include only one treatment using ZinePress filenames |
| `--no-marks` | Omit the cutting guides |
| `-o sheets.pdf` | Choose an unused output path relative to the current directory |

The exporter follows `manifest.json` when present. A missing listed image or invalid count stops the export so you can correct the folder. In older folders or with `--ignore-manifest`, the exporter prints each matching PNG or JPEG once in filename order, skipping subfolders and images outside approximately 5:7 proportions. The PDF is saved beside the images by default, with a numeric suffix on repeat runs. Source images stay unchanged.

## Printing and scope

Each PNG is **750 × 1050 pixels at 300 dpi**, or 2.5 × 3.5 inches at actual size, without print bleed. Glitch uses RGB color. The other treatments use grayscale. Check dense rules, artist credits and crops before printing. Mana uses letter tokens. Split and Adventure faces render separately. Specialized frames, flavor text, watermarks and some unusual mechanics are omitted.

ZinePress is an independent project for personal playtesting. Generated cards carry a PLAYTEST label. The artwork filters apply only to the selected images. Check the linked source records before sharing. The project does not include official mana graphics or logos in its generated layouts.

## Development

The working application is a Python CLI. [press.py](press.py) calls the [generation service](zinepress/services.py). The [zinepress package](zinepress/) separates deck parsing, provider requests, artwork matching, session storage and rendering. This lets the offline tests exercise the same pipeline with fixture responses.

```sh
python test_press.py
python -m unittest test_sessions test_artwork test_design test_exports test_quantities test_retry
```

## Roadmap

The following features are planned. The offline command line will remain available as the web editor develops.

### Deck imports and print preparation

- Import Moxfield text exports with quantities and deck sections intact. Add public deck URLs after validating API access.
- Preview sheet counts and placement before export. Explore front and back alignment for double-sided printing.

### Artwork and typography

- Add Rijksmuseum, Biodiversity Heritage Library and Library of Congress searches with per-image rights checks.
- Compare optional CLIP image ranking with the current keyword approach using reviewed examples. Keep model downloads optional.
- Add engraving and collage treatments, improve mana symbols and typography, and check dense rules and unusual frames.

### Web editor

1. Paste a decklist into an Angular editor and adjust quantities per card.
2. Browse versions, regenerate a single face or supply a custom image link. Preserve approved artwork on the other cards.
3. Download individual PNGs or send selected versions and counts to the same PDF exporter used offline.

A FastAPI backend will manage generation jobs and session-scoped artwork, approvals and duplicate checks. Temporary artwork should expire after the session.
