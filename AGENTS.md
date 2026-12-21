# ZinePress

Build a procedural Magic: The Gathering proxy generator for personal playtesting, inspired by the photocopied zine aesthetic of MSCHF Zeta. Keep the offline CLI useful as the web application grows. Read README.md, press.py and test_press.py before changing behavior.

## Working baseline

Python 3.10+, Pillow >=10 and Arial or DejaVu Sans. From the project root run

```sh
python -m pip install -r requirements.txt
python test_press.py
python -m unittest test_sessions
python -m unittest test_exports test_quantities
python -m unittest test_retry
python press.py --demo --styles xerox inverse glitch
```

The test script uses assertions and fake museum responses. It checks public-domain filtering, reuse, fresh selection and dimensions for all styles. The demo draws a procedural eclipse. Compare with the tracked demo PNGs visually. Fonts can change pixels across machines.

For an opt-in live check, run `python /path/to/press.py /path/to/deck.txt --persistent --styles xerox inverse glitch` from an empty temporary directory using absolute paths. The CLI writes studio/ under the working directory. Check the CLI exit code, stderr, four faces, twelve PNGs and twelve history events on full success. Do not run live tests against a user's history.

### Live check on 2026-12-20

Windows, Python 3.12.16, offline test passed. Scryfall /cards/named returned Sol Ring, Lightning Bolt and both Etali faces. Art Institute of Chicago search returned HTTP 403 with an HTML challenge for all three hints and a minimal q=eclipse request. The [documented IIIF JPEG example](https://api.artic.edu/docs/) also returned 403 here. Only metadata was cached. Search response parsing, live art selection and end-to-end output remain unverified. This result does not establish a query defect. Moxfield has no client yet.

## Compatibility and conventions

- Preserve press.py arguments, default deck.txt, UTF-8 BOM support, blank lines and # or // comments. Parse positive quantities (5, 5x or 5X followed by whitespace). Strip optional set/collector suffixes. Keep the first-choice hint after | and per-face hints separated by semicolons. Render each card_faces entry separately.
- Write one manifest.json per deck run with successful filenames and print quantities. Default same mode reuses designs. Unique requests separate artwork and mixed rotates treatments and layouts. --unique-lands overrides basic lands. PDF export follows the manifest unless --ignore-manifest is set. Legacy folders print each matching file once.
- Append failed deck entries to retry.txt in the run folder with commented diagnostics and editable hints. Preserve remaining single-face quantities and all face hints. Successful runs should not create a retry file.
- One CLI invocation is one session. Use in-memory SQLite for successful renders and a temporary metadata and artwork cache. Keep only PNGs with embedded provenance by default. Scope future review, deduplication and CLIP caches to a session too. Release temporary assets on completion or expiry. Never delete existing user files.
- With --persistent, keep --refresh for metadata and --fresh for replacing artwork. Otherwise reuse the newest available selection by face name even when hints change. Preserve the single-card retry workflow.
- Treat studio/ as persistent user data. With --persistent, store card metadata and history in studio/zinepress.sqlite3. Import legacy JSON and history.jsonl once, leaving existing files untouched. Keep downloads temporary in both modes. Verify restored originals against the saved digest. Use one writer. Append a history event only after each successful PNG. Continue after a card fails and return nonzero if any failed.
- Require explicit public-domain status for artwork before selection. Preserve artist, title, query, source record, image URL and rights evidence. Verify records before sharing. Art status does not cover card text or branding. Retain PLAYTEST labeling and use appropriately licensed fonts and symbols.
- Reject reused image IDs, equal SHA-256 digests and difference hashes within four bits for new selections. The current 64 comparisons use sparse bit positions up to 70. Preserve these integers losslessly (e.g. hex TEXT in SQLite) and test migration before changing the algorithm. Crops may evade detection.
- Preserve seeded texture, 750 x 1050 at 300 dpi without print bleed, and existing filenames. Inverse flips the entire finished card. Glitch uses RGB stripes and image plate offsets. Other treatments remain grayscale. Each CLI run creates a unique studio subfolder, preserving earlier PNGs. Check dense text and unusual cards visually. Mana currently uses letters and specialized frames are incomplete.

## Layout and relevance checks

Use `python -m unittest test_design` alongside existing tests. Auto selects classic, folio or broadside from the face name and integer seed. Use --layout classic for comparison with the tracked demo PNGs. New layouts append their name to the filename. Keep typography independent of the art treatment. Check panoramic crops, long names and dense rules visually. Ranking uses metadata in artwork.py and query fallbacks in matching.py. CLIP remains planned.

## Architecture and planned modules

press.py delegates to zinepress/services.py. imports, providers, matching, storage and rendering are implemented for the CLI. Future FastAPI endpoints should call the same services. Pass settings, storage and clients explicitly so tests can substitute local fixtures.

| Module | Responsibility |
| --- | --- |
| domain | Deck entries, cards, faces, candidates, selections and render specifications |
| imports | Plain text and Moxfield exports, then authorized URL imports. Keep quantities and sections separate from design identity |
| providers | Scryfall metadata, museum search and IIIF downloads. Isolate HTTP headers, pacing, timeouts, retries and response validation |
| matching | Hints and keyword baseline, rights and duplicate filters, optional CLIP ranking of eligible images |
| storage | Metadata and image cache, history repository, SQLite schema and migrations |
| rendering | Pillow treatments, typography, mana, layout and deterministic composition |
| exports | Batch PNGs and printable PDF sheet placement at physical size |
| services | Import, candidate review, per-face approval and regeneration, render jobs and per-card failures |
| api | FastAPI request validation, job status, previews and downloads |

Keep Angular in frontend/ and consume the API through typed clients. Keep model loading and rendering outside HTTP handlers. Start with a single worker until transactional reservations prevent concurrent duplicate choices.

## Artwork search expansion

zinepress/artwork.py implements Chicago, The Met (v1.1 search), Commons and optional Smithsonian (SMITHSONIAN_API_KEY). Run `python -m unittest test_artwork test_sessions` and `python test_press.py`. For live checks, pass deck.txt then --providers and a single provider from README.md in an isolated directory. Check image decoding and embedded ZinePress metadata. A subsequent multi-provider live run generated twelve sample PNGs via The Met despite Chicago HTTP 403 and intermittent Commons failures. Commons and Smithsonian also delivered images in isolated checks. Review keyword matches visually.

Remaining planned sources include

- Rijksmuseum
- Biodiversity Heritage Library
- Library of Congress

Add providers independently behind a common search and image retrieval interface. Verify each provider's current access requirements, rate limits and rights metadata before enabling it. Map results to a shared candidate with provider, record ID, image ID, source page, download URL, title, creator, attribution and original rights statement or URL. Exclude ambiguous rights from automatic selection. Collection membership alone does not establish public-domain status.

Scope external IDs to their provider and compare image digests and perceptual hashes across all providers. Merge eligible candidates before ranking. If one source fails, continue searching the others and report which sources were unavailable. Test each adapter with offline fixtures for eligible, restricted and missing-rights records plus an opt-in live check.

## Development roadmap

1. Add offline fixtures for deck parsing, multi-face metadata, missing fields, blocked requests, cache flags, near duplicates and partial failures. Separate HTTP errors from empty searches. Retest museum access from a supported environment before changing query syntax.
2. Extract the CLI pipeline behind the module boundaries above. Add Moxfield text fixtures first. Verify permitted API access and test a public deck before enabling URL imports.
3. Extend session SQLite with asset and face selection tables as review features land. Keep persistent history opt-in. Default sessions must remain isolated.
4. Add FastAPI jobs and Angular review. Track proposed, approved and rejected choices separately from successful renders. Regenerating one face must leave other approvals intact.
5. Expand artwork search one provider at a time. Compare optional CLIP ranking with keyword results on reviewed examples. Cache embeddings by image digest and model version. Keep offline rendering independent of model downloads.
6. Extend xerox, inverse and glitch with engraving and collage. Test accurate mana symbols, typography and text fit.

## Printing and web review

The offline PDF CLI is pdf.py or the installed zinepdf command. Run python -m unittest test_exports. Keep the shared zinepress/exports.py exporter independent of deck generation. Default A4 with 5 mm minimum margin fits nine 63.5 × 88.9 mm cards at 100%. Preserve input order and duplicates in export_pdf. The future web editor should accept pasted lists, cycle variants per face, regenerate or link custom artwork, and offer individual PNGs or a PDF of the selected versions.

Run offline checks after each change. Keep network tests explicit and update README.md when user-facing behavior changes.
