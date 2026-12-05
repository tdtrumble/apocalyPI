# Library file type testing

Inventory checked November 29, 2026 against the generated catalog and image content plan. Paths below are relative to `/opt/apocalypi/` on the Pi, or the project root on the build PC. Images are usually opened from their parent HTML page using X, D-pad selection and A. They need not appear as separate catalog entries.

| Format | Example to open | Test |
| --- | --- | --- |
| `.bin` | LIB-003 → `north-america-us-texas-2026-11-12.bin` | Navit map drawing, D-pad pan, L/R zoom, Select close |
| `.epub` | Literature → LIB-072, The Iliad → EPUB (`content/library/books/LIB-072/pg6130.epub`) | Text rendering, scrolling, search, Back |
| `.txt` | Literature → LIB-072, The Iliad → TXT (`content/library/books/LIB-072/pg6130.txt`) | Text rendering, scrolling, search, Back |
| `.html` | LIB-004 → Open reference packet (`content/library/maps/topographic/LIB-004-overview/index.html`) | Text, X selects links, A follows links, B returns |
| `.pdf` | LIB-005 → Alaska STRAHNET map (`content/source/maps/road-atlases/LIB-005/us-army-sddc-strahnet-public-highway-map-alaska.pdf`) | Rendering, zoom and pan; use a multipage equipment manual in LIB-061 to also check L/R page changes |
| `.zim` | LIB-112, Illustrated equipment repair / iFixit (`content/source/kiwix/LIB-112/ifixit_en_all_2025-12.zim`) | Mac → Mac Laptop article, illustrations, search and Back |
| `.png` | LIB-004 → Open full-resolution map (`content/library/maps/topographic/LIB-004-overview/americas-relief-overview.png`) | X zoom/fit, L/R zoom out/in, D-pad pan and B return |
| `.jpg` | LIB-030 → A Seed Saving Guide for Gardeners and Farmers → illustration of a flower (`content/source/manuals/LIB-030/complete-reference/asset-2cb3dd6791d25df76220.jpg`) | Image opens, zoom/pan and Back |
| `.gif` | LIB-036 → Chapter 3: Cattle, sheep, goats and buffalo → illustration near “Difficulties in calving” (`content/source/manuals/LIB-036/complete-reference/asset-02b5acc1ab148591c51f.gif`) | Image opens, zoom/pan and Back; the reader displays a static frame |
| WebP inside ZIM | LIB-112 → Mac → **Illustration: Mac Laptop** | Image opens instead of RIFF text. Actual ZIM asset: `images/https/guide-images.cdn.ifixit.com/igi/XQJIWNshSM2T2wRV.standard`; MIME type `image/webp` |
| `.md` | `catalog/remaining-acquisition-report.md` | Auxiliary report included in the content plan, without a separate catalog entry. Open through the desktop file manager/text editor |
| `.pgw` | `content/library/maps/topographic/LIB-004-overview/americas-relief-overview.pgw` | Coordinate sidecar for the PNG; accepted as plain text by the reader, without a separate catalog entry |
| `.prj` | `content/library/maps/topographic/LIB-004-overview/americas-relief-overview.prj` | Projection sidecar for the PNG; accepted as plain text by the reader, without a separate catalog entry |

There are no standalone `.webp`, `.jpeg`, `.htm`, `.djvu` or `.djv` files in the current image content plan. WebP is tested through iFixit above. DjVu reading is not bundled; use the PDF companion for any retained source DjVu. The native EPUB reader extracts chapter text and does not expose EPUB illustrations.

The shared image reader initially fits the image to the screen. L/R (or +/-) zoom out/in, X cycles zoom and returns to fit, and the D-pad pans after zooming. Displayed bitmaps are capped at eight million pixels to bound memory use. HTML/ZIM pages show up to 40 small inline previews; click a preview or use its illustration link to open the zoomable image. B returns to the parent page. Images omitted by the preview count, size or decode limits remain available through their links.

## Verification

`scripts/verify/library-format-acceptance.py` opens the real examples on the development Pi in the full controller layout, injects the same actions used by mapped controllers, checks the resulting viewer state and saves screenshots. It includes the on-screen search keyboard, actual Kiwix results, multipage PDF navigation and visual Navit redraw checks. `--only-text` and `--only-map` repeat individual checks. See [acceptance results](library-format-acceptance.md) for the observed results and evidence boundaries. `scripts/verify/controller-mappings.py` separately checks raw button/axis/hat states against saved mappings and fallback behavior.

`scripts/verify/library-reader-feedback.py` checks real terrain zoom/pan, an extensionless WebP response, Back navigation, and the archived iFixit Mac page/thumbnail when local libzim is available. Local GUI checks passed. The installed development Pi also passed a headless check of the actual served Mac page, distinct article/illustration labels, image MIME dispatch and Pillow WebP decoding. Physical controller acceptance remains a hands-on check. Existing release images have not been rebuilt.
