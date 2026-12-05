# Remaining-material acquisition pass

Completed 2026-11-25. Acquired available public selections within the approved Americas boundary. User supplied five books on 2026-11-25; four requested titles and a Lee Peterson alternative plant guide are now registered. A later equipment import supplied 13 PDFs: eight of the 13 equipment actions were resolved by imports. The user subsequently closed the other five equipment requests and the exact Thayer request; all collected files remain. LIB-065 was removed earlier at user request. This pass does not constitute a built SD-card image or complete detailed topographic coverage of the Americas.

## Storage

| Measurement | Decimal GB |
| --- | ---: |
| Selected library payload | 35.156 |
| Provisional OS/application reservation | 6.000 |
| Library plus OS reservation | 41.156 |
| Installed payload ceiling | 48.000 |
| Remaining below ceiling after OS reservation | 6.844 |
| All registered completed files, including excluded sources | 88.094 |

The complete 52.69 GB Wikipedia source remains excluded. Raw map inputs, superseded web captures, build tools, the alternate Wikipedia HTML copy and incomplete downloads are not additional selected SD-card payload. Registered-file storage excludes unregistered alternatives, tools and intermediates. Filesystem allocation and the final OS image still need measurement. The former 12 GB map allowance has been replaced by measured component totals in the [capacity plan](materials.md#capacity-planning); the overall 48 GB ceiling is unchanged.

## Acquired and validated

- User-supplied books: five files (251.5 MB), preserved under `content/source/books/` and linked in the offline index. Four PDFs parsed (4,233 pages total); EPUB ZIP entries read and package resources checked. Covers/title pages reviewed. LIB-028 is the 40th anniversary edition, LIB-060 is the third edition, and LIB-039 is a Lee Peterson alternative rather than the requested Thayer guide. Full content and Pi reader review remain pending. [Import inventory](../content/metadata/local-book-import.json).

- LIB-061 follow-up: 125 selected equipment documents plus 6 local illustration assets (715.5 MB); further acquisition closed by user; scope limitations retained. All 13 supplied PDFs parsed and all 590 pages decoded. Twelve new source files registered, including one unverified Victoria guide retained on the build host; Wonder Junior was an exact duplicate and reused. The illustrated EcoFlow PDF supersedes its incomplete HTML capture. [Import review](../content/metadata/local-equipment-import.json) · [Manual index](../content/library/manuals/LIB-061/index.html).

- 40 additional Navit maps, bringing the selected total to 91 regional maps (20.194 GB). Publisher byte sizes, SHA256, ZIP structure and every ZIP entry CRC checked for all 40 new files. Hawaii remains excluded. [Map acquisition inventory](../content/metadata/americas-map-acquisition.json).
- 50 official public U.S. Army SDDC STRAHNET highway-map PDFs covering 49 U.S. states and Puerto Rico (124.844 MB). These are highway-network backups, not complete county-road atlases; map vintages vary. [Publisher](https://www.army.mil/artrans/) and [file inventory](../content/metadata/remaining-public.json).
- An 8.23 MB [Americas terrain overview](../content/library/maps/topographic/LIB-004-overview/index.html), cropped and masked from public-domain Natural Earth relief and country boundaries. Raster decoded, coordinates retained, source credit included, visual preview checked. It provides continental context, not detailed contours. Western Aleutians beyond 180°W require a separate inset.
- Complete bounded captures of 73 reference pages and 576 publisher images: seed saving (1 page), fruit growing (20), FAO animal health (17), FAO fish farming (32), game processing (2), vegetable harvesting/storage (1). Retained source text and images, removed scripts, provided local indexes and rewrote collected links. All 1,405 new local links passed file-existence checks. External citations remain online links. [Capture inventory](../content/metadata/completed-web-references.json).
- A UC ANR plant-safety PDF replaces the unavailable NCPC PDF, and the UAF *Drying Fruits and Vegetables* PDF replaces the MSU PDF blocked by the publisher's browser challenge. These are explicit source substitutions, not claims to have acquired the original editions. All 52 new PDFs parsed successfully, totaling 300 pages; sizes and SHA256 verified.
- The midwifery book's 31 core publisher PDFs are present. The broken `en_midw_2026_bm.pdf` link is labeled **Other resources from Hesperian** in the publisher's index; it is a promotional resource listing, not a missing clinical chapter. It was omitted.
- Raw Panama, Guyana and French Guiana extracts (66.797 MB) were acquired to fill gaps in the ready-made Navit release. OSM PBF headers, publisher MD5 and SHA256 verified. They remain on the build host until converted into a compatible reader format. [Raw inventory](../content/metadata/map-gap-sources.json).

Library indexing was rebuilt and checked: no missing registered files or broken library-index links. Device reader behavior, navigation/routing and assembled-image boot remain untested.

## Remaining dependencies and coverage limits

The six named book/equipment acquisition requests have been closed by the user. No outstanding exact Thayer or named equipment-manual requests remain. See the retained collection notes below.

All in-scope Navit files offered in the checked publisher release were collected; this does not establish complete coverage of every nearby island. Panama/Guyana/French Guiana have raw inputs only, awaiting conversion. Smaller islands need coverage review. Detailed topo sheets require a specific home/travel region. PDF highway backups currently cover the U.S./Puerto Rico subset; other Americas countries and county-level maps remain future selections. A broad raw Central America transfer was interrupted; its resumable `.part` remains on the build host and is neither registered nor selected.

[Machine-readable pass summary](../content/metadata/remaining-acquisition-summary.json) · [Current acquisition status](../content/metadata/acquisition-summary.md) · [Library index](../content/library/index.html)

## Retained book and equipment collections

On November 25, 2026, the user closed further acquisition of the exact Thayer guide, Victoria GRN-101 manufacturer instructions, Vissani MDCF7WH5 exact-suffix confirmation, the Massey Ferguson GC1725M tractor manual, original SINGER 4423 instructions and current Wonder Junior Deluxe+ instructions. These are no longer outstanding catalog obligations. Every related collected file, hash and inclusion choice is preserved. [Recorded decision](../content/metadata/acquisition-decisions.json).

Coverage notes remain factual: the Lee Peterson guide is a different title; Victoria's unverified summary stays on the build host; Vissani's family manual does not establish WH5 applicability; the Tektite manual covers the cab; Yale's 4423 guide is supplemental; Wonder Junior is the older edition. Closure does not claim missing editions were acquired.

Eight previous actions are closed for the acquired editions: All American 921, GrainMaker 99, Frigidaire FFCL1562AW, John Deere 1025R, SINGER 4411, SINGER 4432, Drolet DB03105 Part 1 and EcoFlow DELTA 3 illustrations. The SINGER 4432 file is a reformatted third-party reproduction, labeled accordingly. Original manufacturer provenance would improve that reference.

The Frigidaire support page links publication A31283301 as its English owner guide ([model support](https://www.frigidaire.ca/Owner-Centre/Product-Support/FFCL1562AW)); the supplied 16-page December 2025 PDF carries that publication number. Drolet's [DB03105 page](https://www.drolet.ca/us/en/parts-and-manuals/db03105/manuals/) links the supplied 30-page 46231_UA Part 1 (2024-09-10). These publisher mappings resolve the earlier document-identity gaps.

Applicability checks remain separate from acquisition: the John Deere operator manual is the October 2013 1023E/1025R edition and must match the actual tractor PIN/generation; Drolet Part 1 must be paired with the correct Part 2 and stove revision. An incompatible actual machine would require another edition. Additional factory repair manuals, wiring diagrams and serial-specific supplements remain future equipment-dependent selections. A cab manual, parts list or third-party overview does not establish complete operating or repair coverage.

[Acquired manuals index](../content/library/manuals/LIB-061/index.html) · [Model-by-model inventory](../content/metadata/equipment-manuals.json) · [Import decisions and hashes](../content/metadata/local-equipment-import.json)

## Library review — useful additions

Review date: November 25, 2026. The catalog, approved Wikipedia selections, selected archive title indexes and embedded Zimgit document catalogs were reviewed. This is a coverage assessment, not a line-by-line review of every book or archive. [Machine-readable discovery results](../content/metadata/library-coverage-review.json). Keyword absence is not proof a subject is missing; embedded PDFs and broad books can cover it without a matching title.

The title scan examined 377,236 archive entries across the 13 selected ZIMs. The four Zimgit archives expose only one main article each, so their embedded document catalogs were inspected separately. Those already include fermentation, food drying, knots and additional foraging references; audit their editions and quality before acquiring duplicates.

The collection already has strong general coverage: survival and CERT; first aid, medicine, dentistry and childbirth; water and sanitation; farming and preservation; shelter, tools and energy; navigation and radio; practical science, rebuilding and literature. iFixit, Appropedia and the DIY/gardening/radio archives add substantial depth. More broad survival books would be a lower priority than these focused additions. Workshop and radio packets below have now been acquired as LIB-125 and LIB-126; the other suggestions remain proposals, not new catalog obligations. LIB-065 remains removed.

| Priority | Suggested addition | Existing coverage and remaining value |
| --- | --- | --- |
| 1 | **A local operating-area field packet** | Detailed topo sheets, watercourses, water-source locations, seasonal climate, locally suitable crops, color plant/pest/lookalike identification and soils for the eventual home/travel area. Continental maps and Oregon/Minnesota/Eastern-Central US references cannot establish local suitability across the Americas. In the U.S., [NRCS Web Soil Survey](https://www.nrcs.usda.gov/resources/data-and-reports/web-soil-survey) can supply printable soil reports; use the corresponding local authority elsewhere. Choose geography before collecting large datasets. |
| 2 | **An offline device operation and recovery kit** | Exact Pi startup/shutdown and reader instructions, a printed troubleshooting card, tested SD-card restore steps, configuration backups, compatible installation packages and a second bootable card. Linux/Wikipedia concepts and project build plans exist; the finished, board-tested recovery kit does not. This protects access to every other reference. |
| 3 | **A modern illustrated workshop lookup manual** | Fastener/thread identification, drill/tap sizes, materials-specific joint guidance, bearing/seal recognition, lubrication, multimeter fault finding and practical plumbing repairs. TM 9-867, electric-circuit textbooks, equipment manuals and large repair archives provide background; compact task-oriented tables and diagnostic paths would be easier to use under pressure. Torque values must identify the actual fastener/joint and applicable manufacturer specification. First extract/index useful existing material before adding another large archive. |
| 4 | **A well and small-water-system field supplement** | Pump/pressure-tank fault finding, sanitary well inspection, test-result interpretation and post-flood recovery. Existing water-treatment notes and pump manuals are strong; a single coherent maintenance reference would connect them. [CDC well-emergency guidance](https://www.cdc.gov/water-emergency/about/how-to-disinfect-wells-after-an-emergency.html) is a specific source to review for an updated offline supplement. |
| 5 | **A ready-to-use radio operating packet** | Manuals for radios actually selected, front-panel programming without vendor software, antenna construction/tuning sheets, message forms and dated local receive/channel plans appropriate to the jurisdiction. LIB-063 and the radio archive already cover concepts and many questions; the gap is a tested setup someone else can operate. [FEMA ICS forms](https://training.fema.gov/emiweb/is/icsresource/icsforms/) provide blank operational templates, including ICS 213. |
| 6 | **Current illustrated smoke, air-quality and cleanup sheets** | Wildfire smoke, indoor filtration, respirator limitations, carbon monoxide and post-flood/mold cleanup. General CERT, Ready.gov and encyclopedia coverage exists; short, current, printable instructions add operational value. Start with EPA's [cleaner-air-room fact sheet](https://www.epa.gov/wildfires/how-create-cleaner-air-room-home) and [indoor filtration guidance](https://www.epa.gov/wildfires/indoor-air-filtration); check overlap with existing captures. |
| 7 | **Blank working forms and a task index** | Maintenance and fuel logs, crop/seed records, food inventory/ration worksheets, water checks, repair measurements and page-level links for common tasks. These turn existing references into usable routines. Keep forms blank and generic; this does not reinstate private household/community records. Link each checklist to the relevant authoritative source rather than inventing medical or engineering instructions. |
| 8 | **A small teaching and language shelf** | Modern beginner reading/math exercises with answer keys, an English dictionary and a bilingual dictionary/phrasebook selected for expected communities (English/Spanish is a candidate for the Americas). Existing OpenStax books and McGuffey's reader cover different levels and eras; encyclopedia articles are not a graded curriculum or a practical translation tool. Useful for long interruptions, children and mixed-language groups. |

For the growing packet, [UMN planting guidance](https://extension.umn.edu/garden-and-home/yard-and-garden/gardening-in-minnesota/planting-the-vegetable-garden) and [illustrated crop pest references](https://extension.umn.edu/agriculture/specialty-crops/vegetable-farming/common-insects-in-vegetable-crops) are examples of the desired format, not a choice of Minnesota as the operating area. Match climate and species before acquisition. The exact Thayer acquisition request is closed; the collected Lee Peterson and other foraging references remain.

Suggested order: settle the operating region, complete local illustrated references, then build the device recovery kit and compact workshop/radio packets. Prefer small PDFs and local HTML suitable for the Pi 1. Current selected content plus the provisional 6 GB OS reservation leaves about 6.844 GB below the 48 GB ceiling; assembled-image size and actual reader performance remain untested.

## Workshop and radio additions

The workshop and radio proposals are now developed and acquired as LIB-125 and LIB-126. See the [source list, download outcomes and limitations](workshop-radio-acquisition-report.md), [workshop task index](../content/library/manuals/LIB-125/index.html) and [radio operating packet](../content/library/manuals/LIB-126/index.html). The radio proposal is priority 5 in the longer table above and item 4 in the chat reply; the well-water proposal remains a separate suggestion.
