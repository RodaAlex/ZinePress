# Zine Press
Run in this folder with Python 3.10+ and a standard system font (Arial or DejaVu Sans). On Windows substitute py for python if needed.

    python -m pip install -r requirements.txt
    python press.py --demo --styles xerox dots inverse
    python test_press.py
    python press.py deck.txt --styles xerox dots inverse

Demo and tests are offline. Normal runs send card names to Scryfall and keywords to the Art Institute of Chicago. Use for personal playtesting. Public domain filtering applies to art only. Check the linked record in studio/history.jsonl before sharing. No official logos or mana graphics.

Use one English name per line, optionally prefixed by a quantity. Quantities are ignored to produce one design per name. Remove deck section labels. Optional | visual search hint takes priority on first selection. Separate face hints with a semicolon. Example in deck.txt. Matching uses museum search ranking and a keyword check on titles and image descriptions. Review results visually. If nothing matches, try a concrete noun.

To replace art for just one card, put its line in retry.txt and run

    python press.py retry.txt --fresh

Re-run without --fresh to use the newest cached choice even if hints change. --refresh updates Scryfall data. Preserve studio including JSONL and JPGs between sessions. Run one process at a time. History records successful renders only. New selections skip image IDs, matching SHA256 and similar 64-bit difference hashes (up to four differing bits). Cropped duplicates may escape detection. Same art/style rerenders overwrite their PNG. Failed cards print errors, batch continues and returns nonzero.

750 x 1050 grayscale at 300 dpi, no bleed. Mana uses letter tokens. Each card_faces entry renders separately, including split and adventure cards. Specialized frames, flavor text, watermarks and some unusual mechanics are omitted. Inspect dense rules before printing. The bundled eclipse is procedural. Live APIs require internet access and were not tested against the live services in development.
