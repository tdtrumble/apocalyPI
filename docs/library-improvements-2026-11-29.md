# Library improvements, 2026-11-29

## Topographical maps (LIB-004)

The active collection is **American Topographical Maps**. It uses a single
elevation source: [NOAA ETOPO 2022 surface elevation](https://www.ncei.noaa.gov/products/etopo-global-relief-model).
The build downloads 47 official 15-by-15-degree GeoTIFF cells and renders 47
regional overviews and 423 five-by-five-degree detail sheets. The image contains
about 98 MB of JPEG maps and local HTML navigation; the source GeoTIFFs stay in
`build/work/etopo/`, outside the installed image. Prior Natural Earth maps and
archives are retained locally but deselected in the manifest.

Coverage includes the United States (except Hawaii), Canada, Mexico, Greenland,
Central America, the Caribbean, Bermuda and both sides of the Aleutian date-line
crossing. Ocean cells around these areas are included to avoid dropping small
islands through a guessed land mask. Exact bounds are recorded per sheet in
`content/metadata/topographic-atlas.json`; this is not worldwide ocean coverage.

The atlas opens through a local index, then a region, then an overview or detail
sheet. Regional links list nearby landmark cities where available. Maps have
decimal-degree graticules, north-up orientation, shaded elevation, an elevation
colour key, 200-metre contour boundaries and representative index-height labels.
Every detail sheet preserves the source's 1,200-by-1,200 elevation samples and
is 1,320-by-1,350 pixels including its border and legend, keeping Pi memory low.

ETOPO's 15-arc-second spacing is approximately 460 metres north-south, with
east-west spacing varying by latitude. This is **regional terrain coverage**,
not a local survey or street/trail topographic map. It does not resolve buildings,
ditches or small embankments. City dots provide orientation, not routing. Road
navigation remains in LIB-003. Elevation alone is not a flood hazard assessment.
The same limits are stated in the offline collection itself.

Rebuild with Python 3.12+, NumPy and Pillow:

```powershell
python scripts/prepare/topographic-atlas.py
python scripts/prepare/launcher-catalog.py
```

Downloads are resumable by completed source cell, use atomic `.part` replacement,
and decoded source dimensions are checked. Source SHA256 values and derived-file
hashes are recorded. Only a completed atlas below the default 750 MB ceiling is
registered for image inclusion. Original floating-point heights remain on the
build host; the offline atlas deliberately ships pre-rendered images.

## PDF page turns

LIB-039 has 392 scanned pages and contains 392 JBIG2 and 784 JPEG2000 (`JPXDecode`)
image streams. The old reader launched `pdfinfo` again and a fresh `pdftoppm`
process on every uncached page turn. Repeated document parsing and expensive scan
decoding on an ARMv6 Pi are consistent with the reported 30–40-second delay.
A sample uncached page took about 0.19 seconds on the development PC; that is
not a measurement of the Pi's speed.

The reader now caches page counts by source path, size and modification time.
For large installed PDFs, build-host preparation renders all pages once at a
2,200-pixel maximum edge into a ZIP_STORED JPEG companion. The runtime loads only
the requested JPEG and resizes for the current zoom. It gets page counts from
the companion index, so page turns and arbitrary jumps avoid both Poppler tools.
The original PDF stays installed, with its original resolution and metadata,
and remains the fallback for missing, stale or damaged companions. The existing
bounded temporary JPEG cache still serves ordinary PDFs and User Files.

Prepare selected PDFs at least 10 MB and 100 pages containing JPEG2000 or JBIG2
images (the codecs responsible for LIB-039's expensive decoding):

```powershell
python scripts/prepare/pdf-reader-pages.py
python scripts/prepare/launcher-catalog.py
```

To limit preparation, repeat `--catalog-id LIB-039` with desired collection IDs.
An explicit collection ID also allows preparing ordinary PDFs in that collection.
`--all-large` prepares ordinary large PDFs too; check the image fit afterward.
The default keeps companions focused on expensive scan formats and retains any
previous exploratory companions under `build/work/pdf-reader-pages/` rather than
shipping them automatically.
The utility requires Poppler's `pdfinfo` and `pdftoppm`; there is no new runtime
PDF dependency. Companions are hash-named, reuse completed work, are registered
as resource-only manifest entries, and are included in the measured image copy
plan. LIB-039's companion alone is 165,975,419 bytes. The preparation receipt is
`content/metadata/pdf-reader-pages.json`. Run these two commands again after
changing original PDFs. Page-count caching also helps PDFs without companions.

## Names and subject-area navigation

`catalog/navigation.json` defines understandable collection title overrides and
the same subject groups as the printed booklet. Source/book titles, authors,
filenames and IDs remain available, and original collection titles and narrow
subjects stay searchable. Collection labels no longer expose acquisition notes
such as “replacement for unavailable …” or unexplained product acronyms.

The top-level launcher displays each item's category before its title so the
category remains visible on small displays. The dropdown filters subject areas;
controller L/R cycles categories at catalog level. Filtering and search combine.
The 40-book Literature shelf remains intact. The portable desktop HTML catalog
also displays categories and has a subject dropdown. The booklet generator reads
the same category definitions, preventing a separate taxonomy from drifting.

## Verification

`scripts/verify/library-navigation-topo-pdf.py` exercises real Tk navigation,
all subject filters, controller category cycling, the Literature shelf, search
by old source name, prepared LIB-039 opening/page turns/jumps/zoom with Poppler
forbidden, missing/stale/corrupt companion fallback selection, the actual atlas
index/region/image/back path, every sheet's dimensions and the atlas size limit.
Its host timings and verification receipt are saved under `build/preview/`.

The existing `scripts/verify/pdf-page-picker.py` continues to cover normal
Poppler rendering, tap/hold controls, jump/cancel/boundaries and the temporary
page cache. Use `python build-image.py --plan --size-gb 52` to verify the complete
updated payload still fits the current target. Actual SD-card I/O and page-turn
timing on the original Pi remain hardware acceptance checks. Existing exported
disk images and physical cards are not modified by these preparations.

Final preparation selected five companions (LIB-031, LIB-037, LIB-039, LIB-040,
LIB-051), covering 1,983 pages in 1,082,312,957 bytes. The complete selected library
is 36,328,171,906 bytes, with zero missing files and zero blocked dependencies.
The 52 GB image plan passes with a 39.330 GB library reservation and 2.153 GB
writable data, after its filesystem allowance and required library headroom.
LIB-039's host GUI page turns measured about 0.11–0.13 seconds, with zero Poppler
calls for prepared opening, navigation and zoom. The normal PDF picker regression
and all six storage/booklet checks pass. Refreshed booklet staging proofs have
74 reading pages and 21 Letter pages; the index and print layouts were rendered
and visually checked.

## Installed development Pi

Deployed to the development Pi on November 29, 2026. The
535-file content update passed archive SHA256 validation and post-install
per-file SHA256 verification. All five companion fingerprints match. The
library mount returned to `ro,noatime,norecovery`. The launcher and catalog
were updated through the existing allowlisted updater; controller files were
retained unchanged. Both booklet proofs are available in the update directory
under `/home/pi/apocalypi-emulator-build/library-improvements-20261129/`.

Actual Pi GUI tests passed category filtering/cycling, Literature, original-title
search, PDF page/jump/zoom/fallback selection, atlas links and sheet checks.
LIB-039's first open measured 10.76 seconds; subsequent page turns/jumps measured
8.02–8.82 seconds, with no Poppler calls. These replace the host-only timings
as the evidence for physical-device performance; the JPEG path is faster than
the reported 30–40 seconds but does not provide instant page turns.

Content backup: `/home/pi/apocalypi-emulator-build/library-backup-20261129-205745`.
Launcher backup: `/var/lib/apocalypi-dev/updates/20261130T030320.632250Z` (UTC ID;
November 29 local time). Original PDFs remain installed. Previous Natural
Earth payloads remain on the card as inactive files; the current catalog opens
the NOAA atlas. No exported disk image was rebuilt.

Device verification receipts are retained locally under
`build/library-improvements-deploy/{integrity-result,runtime-result}.json`.
Reproduce the read-only device checks with
`scripts/verify/installed-library-improvements.py` and the installed-root options
of `scripts/verify/library-navigation-topo-pdf.py`. The temporary uploaded content
archive was removed after verification; backups and receipts remain.
