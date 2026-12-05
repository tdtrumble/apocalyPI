# Offline image validation

A testing image has passed ARM-emulated software/core and reader preflights, installed-file hashes, boot/storage structure, clean offline filesystem and partition checks. Build records are in `output/images/`. Physical Pi acceptance remains pending; these checks do not establish board boot, performance or failure recovery.

## Storage and printed booklet

November 29 attachment-hole revision: both booklet PDFs now reserve a 17 mm top strip, with 6 mm punch guides centered 8 mm from the top and spine edges. Odd/even guides are mirrored and blank imposition padding has matching guides. The unchanged cover JPEG is fitted below the strip. All 75 reading pages and 21 print pages were rendered and visually checked; six storage/booklet checks pass, including text clearance and long-edge duplex hole alignment. Print pages 2-21 on 10 Letter sheets. Physical printer/punch alignment and stack capacity still require an actual assembly check; instructions specify punching the paper only and using an external pouch attachment point.

### Development-card checks, November 28, 2026

These observations apply to the writable development installation, not a freshly flashed release image. The attached USB Gamepad identifies as VID 0810/PID 0001, SDL2 GUID `0300605b100800000100000010010000`. Bullseye pygame 1.9.6/SDL1 controller polling passes with the saved name/mapping. A restarted ES session logs the gamepad as known, and the on-device screenshot shows the supplied Library artwork after reducing its display texture to 1024 x 341 pixels. The unmodified supplied original is retained under `image/assets/library-source.png`.

The focused Wikipedia ZIM opens in approximately four seconds; localhost search and the full GUI worker/native text-reader path pass. A sample Navit map (Prince Edward Island) remains alive for ten seconds without the prior `ns0:include` parse failure. This does not establish every map's rendering, routing or large-archive performance. GUI geometry/help visibility checks pass at 640 x 480, 1024 x 768, 1920 x 1080 and 2560 x 1080 window sizes; the latter two are simulated windows, not validated physical output modes. The physical output currently reports 1024 x 768 on an ultrawide display, so monitor-side stretching must also be addressed using its aspect controls.

Booklet reading and Letter-imposed proofs were regenerated, passed storage/booklet checks, and all pages were rendered and visually reviewed. Physical printing, cold boot with the finalized root overlay, hands-on button verification and release-image acceptance remain outstanding.

Repeat the development smoke check with `DISPLAY=:0 python3 scripts/verify/pi-feedback.py --gui` after copying that script onto the Pi. It briefly displays test windows; run while no game or reader is active.

The second feedback pass verifies actual rendered Texas streets near Austin, not merely process survival: the initial blank background also required bundling the absent Navit drawing layout. `pi-browsing-feedback.py` checks the 40-book Literature shelf, repaired UTF-8 labels, LIB-004 X/select/A image opening, and LIB-114 article-link navigation. Its `--maps-only` mode opens Texas through the launcher and rejects a uniform map interior; screenshots were visually checked. Local GUI regressions cover navigation, visible links, literature, User Files, EPUB and PDF rendering. Display parsing and mocked keep/revert tests pass; actual monitor selection remains a user-visible check. Regenerated booklet proofs include these navigation and screen-selection instructions.

A subsequent startup regression was reproduced at 1920 x 1080: ES segfaulted with kernel GEM/CMA allocation failures. A 1280 x 720 test kept the ES process alive but exposed a VC4 modesetting divide-by-zero, GPU resets and incomplete rendering after reboot; process survival alone did not establish a usable UI. Automatic was therefore reduced to the previously working 1024 x 768 pixel budget. ES runs with a 24 MB texture-cache budget, and the session uses RetroPie's inner launcher so crashes retain their real exit status and receive one safe-mode retry. These observations remain development-card checks, not finalized-image acceptance.

The final clean reboot at 1024 x 768 successfully rendered the ES carousel with the controller recognized. The same ES process remained alive for over a minute, and the new boot's kernel log contained none of the prior allocation failures, divide-by-zero reports or GPU resets. The screenshot is retained at `build/preview/pi-es-safe-check.png`. The subsequent resolution-cap change removes all modes above 1024 pixels wide or 768 high from the selector and apply path, resets oversized saved choices to Automatic, and refuses an oversized fallback. Selector visibility, direct-apply rejection, saved-choice migration and no-safe-mode detection have regression coverage.

- [ ] Apply [SD architecture and failure tests](sd-card-architecture.md): actual card capacity, MBR/EBR boundaries, correct FAT32 boot, clean read-only library, root RAM overlay and read-only boot.
- [ ] Confirm 50% MemTotal ZRAM, LZ4 where available, priorities 100/10, and no swap files.
- [ ] Boot with missing swap, missing data, unrecoverable data, recoverable data journal, and both optional partitions unavailable. Keep original library usable and temporary essential state available.
- [ ] Verify game saves, states and controller/desktop settings persist normally; temporary fallback is clearly indicated and resets on reboot.
- [ ] Verify both interfaces' User Files browsing, input methods and separation from the curated index.
- [ ] Run host `scripts/verify/storage-booklet.py`, GUI preparation tests and target `scripts/verify/storage-runtime.py`; save results.
- [ ] Regenerate the [booklet](booklet/README.md), inspect all rendered pages, compare its index/hashes to the mounted release image, review emergency/power guidance and confirm actual accessories/controls.
- [ ] Print the instructed page range at 100% on Letter, long-edge duplex; measure 65 x 105 mm finished size and verify cutting, folding, nesting and saddle stapling on actual paper.

## Content checks

November 29 format acceptance: [all 13 listed library formats](library-format-acceptance.md) passed representative rendering and controller-action checks on the development Pi, including actual Navit redraws, PDF paging, Kiwix search and inline illustrations. Screenshot review found and prompted fixes for CRLF glyph boxes, small-image enlargement and a stale links hint; PGW/PRJ now open as plain text. Physical button presses and alternate physical controllers remain untested. Navit needs time to redraw on this board. See the linked report for evidence and limitations.

November 29 library feedback: the shared raster reader now supports controller X zoom/fit, L/R zoom and D-pad pan across PNG/JPEG/GIF/WebP images. ZIM images with extensionless or `.standard` paths are dispatched using the HTTP image MIME type, preventing WebP RIFF bytes from appearing as text. Illustration labels are explicit and repeated destinations are removed. Local GUI regression checks and the development Pi's actual iFixit Mac thumbnail MIME/decode check pass. The launcher update is installed on the development card; reopen Library to load it. See [file type test examples](library-file-type-testing.md) for the complete inventory and remaining manual checks. No release image was rebuilt.

- Navit control-guide check: actual Pi screenshot confirms the four-line gamepad/keyboard guide and zoom/close buttons. `pi-map-controls.py` verifies the gamepad R action redraws the map at a changed zoom and keyboard Q returns to Library. Generated configuration checks verify explicit +/- zoom bindings, the qualified `gui.quit()` shortcut and a full-width help panel.

- [ ] Every selected catalog ID has an acquired-file manifest record, actual byte size, and SHA256.
- [ ] Every included item has recorded usage terms and required attribution.
- [ ] All selected chapter collections include front matter, appendices, tables, and indexes.
- [ ] Documents open without authentication, expired loans, vendor apps, or internet access.
- [ ] Offline HTML includes local images, styles, and working internal links.
- [ ] Wikipedia opens, follows links, and searches offline using an ARMv6-compatible reader.
- [ ] Maps show street names at metro scale and rural roads between regions.
- [ ] Any advertised search or routing works offline and across included region boundaries.
- [ ] Fonts, icons, scripts, map styles, and other runtime assets are present locally.
- [ ] Private records are absent from default or shared releases.

## Image checks

- [x] Base OS archive matches the pinned publisher checksum.
- [ ] Executables and dependencies support ARMv6; no accidental ARMv7 or ARM64 binaries.
- [ ] Boot partition, firmware, and kernel support the original Model B.
- [ ] Large ZIM files are on a filesystem supporting files larger than 4 GiB.
- [ ] Installed software and library fit the actual minimum target card with free-space headroom.
- [ ] First boot and normal use do not depend on internet downloads.
- [ ] Local services and the reference index start after a cold boot.
- [ ] Compressed output verifies against the release checksum and decompresses correctly.

## Physical board checks

- [ ] Record board revision, RAM, power supply, display, SD card/adapter, and USB peripherals.
- [ ] Flash and boot the actual intended storage device.
- [ ] Test with external internet disconnected from power-on onward.
- [ ] Measure idle and peak memory, boot time, document access, Wikipedia search, and metro-map interaction.
- [ ] Verify the chosen local display, LAN, hotspot, and GPS features independently.
- [ ] Verify orderly shutdown and document recovery from an interrupted write or damaged boot card.
- [ ] Publish remaining limitations in the release notes.

## EmulationStation and library acceptance

November 29 ROM import: 29 user-provided uncompressed ROMs were copied to the development card (16 NES, 7 Game Gear, 6 TurboGrafx-16). Each installed SHA256 matched the local inventory, and all 29 were accepted by their cores and ran three frames in a headless libretro smoke check. This does not establish gameplay, visible game rendering, sound or saves. Results are retained in `build/preview/rom-load-smoke.json`; the Pi retains `/var/lib/apocalypi-dev/rom-install-receipt.json`. The library partition was restored to read-only. EmulationStation was restarted, its process remained running, and its rendered carousel shows the new PC Engine system (`build/preview/pi-new-roms.png`). The booklet reading/Letter PDFs were regenerated with the Faraday pouch explanation and double-fold Velcro/no holes/no cables instructions on reading pages 5-6; five assembly/storage checks passed and all 67 reading pages and 19 print pages were rendered and visually reviewed.

November 29 additions: HTML/ZIM pages now embed bounded 400 × 240 illustration previews, with click or controller illustration links opening the zoomable image. The installed Pi decoded three live iFixit previews; local inline-image and 18 preparation/GUI regression checks passed. NES (QuickNES), Game Gear (Genesis Plus GX) and TurboGrafx-16 cartridge (Beetle PCE Fast) cores are installed on the development card and passed libretro API load checks. Development cores use official RetroPie Buster ARMv6 binaries load-tested on Bullseye; their URLs and hashes are recorded on the Pi at `/home/pi/apocalypi-emulator-build/binary-receipt.json`. Release provisioning builds the three newly pinned sources. Game launch, speed, sound and saves await ROMs and hands-on testing. New ROM folders are `content/roms/nes`, `content/roms/gamegear` and `content/roms/pcengine`; the corresponding Pi folders exist and its library partition was restored to read-only. No release image was rebuilt.

- [ ] Offline cold boot starts ES as the configured non-root user; empty ROM systems stay hidden and apocalyPI remains visible.
- [ ] GB/GBC launch using the selected cores; sound, hotkey exit and save persistence work.
- [ ] ES controller mapping carries into the library; navigation, search keyboard, PDF pages/zoom, images and back/close work.
- [ ] Launching and closing the X11 controller library returns to ES reliably.
- [ ] Quitting ES starts the Raspberry Pi desktop and leaves it visible.
- [ ] Desktop library shortcut opens its compact keyboard/mouse layout and closes back to desktop.
- [ ] Kiwix archive reading/search and Navit map navigation work with no network; document simplified reader and controller limits.
- [ ] Record source lock, installed packages, licenses, ROM inventory and target-side runtime preflight with the release.
