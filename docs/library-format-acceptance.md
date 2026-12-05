# Library format acceptance — November 29, 2026

One real example of each of the 13 listed library formats passed on the development Pi, using its 1024 × 768 display and full controller layout. Screenshots were inspected. The run includes 15 checks because PDF page navigation and ZIM search have additional cases.

These are representative-file checks, not a scan of every document. Controller actions were injected through the application's actual action handler. Saved button/axis/hat mappings were separately exercised with simulated devices. The supplied physical USB Gamepad was detected, but buttons were not physically pressed, and no second physical controller was tested.

| Format | Example | Observed result |
| --- | --- | --- |
| BIN | LIB-003 Texas / Austin | Roads and labels render; L/R zoom, D-pad pan, Select closes Navit and returns to Library |
| EPUB | LIB-072 The Iliad | Text renders; D-pad scroll, L/R page, controller search keyboard and B return work |
| TXT | LIB-072 The Iliad | Text renders with corrected line endings; same text controls pass |
| Markdown | Remaining acquisition report | Readable plain text; paging, search and Back pass |
| PGW | LIB-004 coordinate sidecar | Plain text renders; controller search and Back pass; six lines fit on screen |
| PRJ | LIB-004 WGS84 projection sidecar | Plain text wraps; search and Back pass; content fits on screen |
| PNG | LIB-004 Americas relief overview | Renders; X and L/R enlarge the bitmap; D-pad pan and Back pass |
| JPG | LIB-030 flower illustration | Renders; X/L/R zoom, D-pad controls and Back pass |
| GIF | LIB-036 calving illustration | Static frame renders; X/L/R zoom, D-pad controls and Back pass |
| HTML | LIB-004 reference packet | Text renders; X selects links, D-pad chooses, A opens PNG, B returns |
| PDF | LIB-005 Alaska STRAHNET map | Map renders; X zoom, D-pad pan and Back pass; LIB-007's 106-page survival manual additionally passes L/R page forward/back |
| ZIM | LIB-112 iFixit Mac page | Actual archived HTML and inline previews render; image selection and Back pass; controller keyboard submits “battery” and actual Kiwix results appear |
| WebP within ZIM | iFixit Mac Laptop thumbnail, `.standard` filename | Renders as an image, not RIFF text; controller link selection, L/R zoom and Back pass |

Select also closes Library after returning from Navit. The existing reader was left intact during the tests.

## Fixes and practical limits

- PGW and PRJ were rejected by the reader despite being installed. They are now accepted as plain text; they remain map sidecars without separate catalog entries.
- Small pictures stopped growing at native resolution while the zoom indicator continued changing. Zoom now enlarges them, subject to the existing bitmap memory limit. Additional checks verify actual displayed pixel dimensions and viewport movement on real JPG/GIF examples.
- CRLF text produced visible missing-glyph boxes for carriage returns. Reader text now normalizes line endings; corrected TXT, Markdown and sidecar screenshots were inspected.
- A new page could retain the previous page's “LINKS SELECTED” hint. The hint now resets when a page opens.
- Navit renders asynchronously on this board. Early fixed two/three-second comparisons failed; direct key/button checks showed zoom working, and the bounded redraw test passed both zoom and pan. This is a responsiveness limitation, not instant map interaction. The test explicitly focuses Navit because it runs alongside another Library window.
- Navit logged a missing optional `shop_furnish.xpm` icon. Street geometry, labels and tested map controls still render and work.
- EPUB remains a text-only reader. GIF displays a static frame. Markdown is shown as plain text. HTML/ZIM previews retain their size/count limits; the large LIB-004 raster is available through its link rather than an inline preview. These checks do not establish full browser-style layout, all EPUB media, or animated GIF playback.

The reader fixes are installed on the development Pi; close and reopen Library to load them. Existing release images have not been rebuilt.

## Evidence and repeatability

- [Consolidated 15-check results](../build/preview/library-format-acceptance-results.json)
- [Corrected text screenshots](../build/preview/library-format-text/)
- [PNG/JPG/GIF screenshots](../build/preview/library-format-final/)
- [HTML/PDF/iFixit screenshots](../build/preview/library-format-rest/)
- [Passing Navit screenshot and before/after evidence](../build/preview/library-format-map-final/)

Run `DISPLAY=:0 python3 scripts/verify/library-format-acceptance.py` on the Pi. The full run briefly shows reader/map windows and assumes the iFixit localhost archive service is already running. `--only-text`, `--only-map` and `--skip-text-images` support targeted repeats. Results and screenshots default to `/tmp/library-format-acceptance/`.

`scripts/verify/controller-mappings.py` passes the supplied preset, alternate button indices, GUID/name matching, axis and hat D-pads, shoulder aliases, unknown-pad fallback and held-button suppression. `scripts/verify/library-reader-feedback.py` passes real terrain/JPG/GIF zoom and pan plus actual archived iFixit thumbnail rendering. The 18 preparation/GUI regression checks also passed during this work.

For other controller models, see [controller setup and limitations](emulationstation.md#using-another-controller). Saved configuration is the reliable path; raw button indices are not universal.
