# Printed apocalyPI booklet

Public archive note: the imported kit, cover JPEG and generated PDFs are local-only and excluded from Git. The editable HTML, title overrides, checklist and generator remain public. Supply your own `source/cover.jpeg` before generating a booklet from a checkout; the historical cover description below refers to the original workstation input. See [archive contents](../public-archive.md).

The imported `apocalypi_booklet_source/` kit is retained unchanged as the baseline: editable Word draft, final cover JPEG, reference proofs and original imposition script. Its old index/editorial status is historical. The active editable master is [source/master.html](source/master.html), derived from that text with storage, controls, power and User Files updates. Edit this UTF-8 HTML with a text/HTML editor; it is an XML-compatible document using headings, paragraphs and diagram/index markers. It is independent of Word pagination.

The final cover is copied byte-for-byte to `source/cover.jpeg`; SHA256 `d685629794ba6a6663fc11528c17fdcee6e275b5fc38dcaa9b719e4f28c369b2`. The renderer embeds the original JPEG proportionally without cropping, retouching, annotations or changes. Black-and-white vector connection diagrams are defined by the labeled chains and drawing functions in `scripts/build-booklet.py`. No externally fetched images/fonts are required.

The diagrams now use original vector equipment illustrations for the connection checklist, every listed power chain, the controller hotkey and orderly shutdown. They show equipment flow, not electrical wiring. LIB-061 machine/equipment manuals are represented by a single booklet index item; individual titles remain available in the on-device Library, and every selected manual remains covered by the build report.

## Repeatable generation

The finished booklet reserves a 17 mm top strip for a 6 mm attachment hole, centered 8 mm from the top and spine edges: upper-left on the front cover, mirrored to upper-right on even pages. The cover artwork is fitted proportionally below this strip, retaining the original JPEG unchanged. All content and running headers clear the hole. Padding pages in the Letter layout receive matching punch guides. Trim, fold, nest and bind before punching; smaller aligned groups may be needed for the stack thickness. Keep the upper staple at least 20 mm below the top. The administrative print page gives the assembly and attachment instructions. Attach only to an existing external pouch loop/tab; never punch the shielding or put a cord through its seal.

Use Python with the dependencies in `requirements.txt`. On the current workstation the bundled Codex Python provides them. Run from the repository root:

```text
python scripts/prepare/launcher-catalog.py
python scripts/build-booklet.py
python scripts/verify/storage-booklet.py
python scripts/verify/booklet-render.py
```

Outputs:

- `output/pdf/apocalypi-booklet-reading.pdf`: one 65 x 105 mm finished page per PDF page; normal reading order, unchanged cover first.
- `output/pdf/apocalypi-booklet-print-letter.pdf`: a separate administrative page followed by US Letter portrait imposition; two 130 x 105 mm spreads per side, eight finished pages per physical sheet. Long-edge duplex, 100% scale, no printer booklet mode. Solid perimeter cut lines surround each spread for hand cutting; the center is a fold, not a cut. Fold marks and scale checks lie outside trims. The first page gives the exact printable range and assembly order. Exclude it from duplex booklet printing.
- `output/pdf/apocalypi-booklet-build.json`: input digests, index-to-selected-file mapping, page counts and complete imposition map. Blank padding is added to the print layout to reach a multiple of eight; the reading PDF retains only content pages.

Review every rendered page in `tmp/pdfs/booklet-qa/` before distributing a changed proof. Test an actual duplex front/back pair, measure 65 x 105 mm after trimming, fold and nest pieces with piece 01 outermost, and check reading order. At this small format the detailed index creates a substantial signature; confirm fold creep and the stapler's capacity on actual paper. The script preserves exact dimensions without shrinking inner pieces. Production binding/trim tolerances need the physical print test.

## Index synchronization and release gate

Default generation labels the booklet **STAGING PROOF**. There is no released image yet. The index uses the generated launcher catalog, dependency-closed content plan and acquisition manifest; it omits unselected/build-host-only sources and lists books by title. Chapter PDFs for one book share an entry; equipment manuals, circuit volumes and WASH technical notes remain individual. Map/archive collections are described together. All selected PDF/EPUB/DjVu paths are accounted for in the build report, including linked manuals outside the launcher list. IDs are stable; there is no LIB-065.

`source/titles.json` supplies corrections for generic metadata. Its Practical Action titles were read from the PDFs' title metadata and first-page text. Manufacturer/model descriptions and publication codes still need the editorial title review listed on the administrative page; do not infer exact model coverage from a generic manual name. The current document uses the source kit's proposed pouch inventory; confirm the actual packed equipment before release. Games are supported, with no claim that commercial ROMs are included.

To remove proof labeling, mount the exact release root and its library partition read-only and supply a verification record based on `source/verification.example.json`:

```text
python scripts/build-booklet.py --release --release-id VERSION --installed-root MOUNTED_ROOT --verification VERIFIED_JSON
```

The generator requires matching release/catalog/master/profile/plan/title-override digests and every required review flag to be true. It compares the installed catalog and every selected payload file's SHA256 to the sources and rejects extra installed content files (ROMs are separate). The flags are a human acceptance record, not a claim that hardware can be tested by a PDF generator. Keep that record with the released image. Do not set flags true without performing the named checks.

Regenerate when hardware, accessories, controls, power requirements, software or the resource catalog changes. The administrative checklist is `source/checklist.txt`; it stays outside the booklet. Review the master and diagrams against the physical Pi and actual software before release.

## Editorial reference sources

Power output requirements were checked against [Raspberry Pi hardware documentation](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html); the original Model B recommendation is 1.2 A. Generator placement and outage precautions were checked against [FEMA's power outage guidance](https://www.ready.gov/sites/default/files/2024-08/ready.gov_power-outage_info-sheet.pdf) and [American Red Cross outage safety](https://www.redcross.org/get-help/how-to-prepare-for-emergencies/types-of-emergencies/power-outage.html). The baseline emergency priorities remain subject to qualified review; this booklet is a practical navigation aid and does not replace emergency services or training.

Emergency priorities were also checked against [CDC radiation emergency response](https://www.cdc.gov/radiation-emergencies/response/), [CDC emergency water safety](https://www.cdc.gov/water-emergency/about/), and the [AHA/Red Cross first-aid guidelines](https://cpr.heart.org/en/resuscitation-science/2024-first-aid-guidelines), accessed 26 November 2026.
