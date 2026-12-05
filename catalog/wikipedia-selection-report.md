# Wikipedia article selection and collection

Completed 2026-11-25. Applied the [approved topic policy](wikipedia-topics-review.md): N01–N30 included, Q01–Q22 bounded as reviewed, X01–X22 excluded by default. Selection is an explicit allowlist; no category or link recursion. No biographies, entertainment catalogs, weapon manufacturing or military tactics were added. The core is general-purpose; geography, owned equipment and household-specific extensions remain deferred.

## Collected files and storage

| Artifact | Measured bytes | Decimal MB | Role |
| --- | ---: | ---: | --- |
| Indexed ZIM | 49,474,660 | 49.47 | Selected for the 64 GB image |
| Portable HTML, assets and license | 309,329,921 | 309.33 | Alternative on the build host |
| Both output formats | 358,804,581 | 358.80 | Actual collected payload on build host |
| Original source ZIM | 52,690,706,555 | 52690.71 | Preserved, excluded from image |

The indexed ZIM occupies 0.0495 GB (47.18 MiB), 0.49% of the provisional 10 GB Wikipedia allowance. These are file lengths; filesystem allocation and the eventual SD-card filesystem add overhead. Build tools and metadata are separate from the collected payload.

- [Portable topic index and title filter](../content/library/wikipedia/LIB-001-focused/html/index.html)
- [Searchable ZIM](../content/library/wikipedia/LIB-001-focused/apocalypi-wikipedia-focused_en_2026-06.zim)
- [Explicit requested titles by topic](wikipedia-articles.txt)
- [Resolved article inventory, hashes and topic mappings](../content/metadata/wikipedia-selection.json)
- [Machine-readable measurements and verification](../content/metadata/wikipedia-focused-summary.json)
- [Omitted Wikipedia link targets](../content/metadata/wikipedia-omitted-links.json)

## Content and verification

Collected **1,176 unique full articles**, with zero unresolved requested titles. Native ZIM redirects and HTML section redirects were resolved before deduplication. Retained basic science and health prerequisites; reviewed potentially ambiguous names and selected the relevant subject articles. Every retained topic ID has coverage in the table below. Repeated topic assignments share a single article.

Preserved article text, references, tables and embedded styles. Adapted the page shell, navigation and links, removed scripts and replaced unavailable source media with a visible notice. Each article retains its exact source revision attribution. The complete CC BY-SA 4.0 license is included offline. A topic index, title filter and ZIM full-text search support discovery.

Validated the finished ZIM's internal checksum, SHA256, every article's readback hash, full-text index and 53,477 local links, with **zero broken local file links**. Source archive length and modification time were unchanged. Original full archive: 52,690,706,555 bytes. ZIM SHA256: `0bd4ac26537944b4a880cbb1e46814e164925c252d61baf2ea4924c48a825850`.

This is the **no-picture edition**. No identification photographs or diagrams were added; use the separate illustrated guides for identification. 0 media references could not be supplied by the source archive. Links to omitted articles and external references are visibly marked as online; their destination pages were not collected. This is a focused reference, not a closed copy of every cited source. Pi 1 Kiwix-reader performance and the final image remain untested.

## Coverage by approved topic

| ID | Topic | Retained articles |
| --- | --- | ---: |
| N01 | Finding and storing water | 19 |
| N02 | Water quality and treatment | 26 |
| N03 | Sanitation and waste | 22 |
| N04 | First aid and injury concepts | 30 |
| N05 | Common illness and infection | 34 |
| N06 | Essential health background | 48 |
| N07 | Ongoing household care | 34 |
| N08 | Dental and psychological health | 22 |
| N09 | Nutrition and food safety | 29 |
| N10 | Food preservation and cooking | 30 |
| N11 | Soil and gardening | 29 |
| N12 | Staple crops and horticulture | 45 |
| N13 | Pests and plant disease | 27 |
| N14 | Regional edible and hazardous organisms | 29 |
| N15 | Livestock and animal care | 34 |
| N16 | Shelter and building repair | 31 |
| N17 | Materials and hand tools | 35 |
| N18 | Plumbing and mechanical systems | 26 |
| N19 | Electricity and power safety | 30 |
| N20 | Local energy systems | 28 |
| N21 | Heating, fuels and fire | 32 |
| N22 | Equipment and transport repair | 33 |
| N23 | Communications | 33 |
| N24 | Navigation and regional geography | 29 |
| N25 | Weather and natural hazards | 32 |
| N26 | Hazardous substances and contamination | 30 |
| N27 | Practical mathematics and science | 98 |
| N28 | Clothing and everyday fabrication | 34 |
| N29 | Community recovery | 29 |
| N30 | Literacy and teaching fundamentals | 21 |
| Q01 | Specialist surgery, anesthesia and intensive care | 6 |
| Q02 | Rare diseases and specialist medicine | 2 |
| Q03 | Advanced drug manufacturing | 5 |
| Q04 | Wild or medicinal plant remedies | 4 |
| Q05 | Hunting, fishing and trapping | 10 |
| Q06 | Firearms, archery and ammunition | 5 |
| Q07 | Sailing, boating and seamanship | 9 |
| Q08 | Aquaculture and specialized livestock | 6 |
| Q09 | Forestry, sawmills and woodland management | 10 |
| Q10 | Mining, smelting, foundries and industrial chemistry | 11 |
| Q11 | Machine tools, welding and precision fabrication | 13 |
| Q12 | Advanced electronics, computing and programming | 25 |
| Q13 | Utility-scale infrastructure | 8 |
| Q14 | Advanced mathematics and theoretical science | 8 |
| Q15 | Astronomy | 12 |
| Q16 | World geography beyond the operating region | 6 |
| Q17 | History, civics, law and economics | 18 |
| Q18 | Languages and translation | 6 |
| Q19 | Religion, philosophy, music and visual arts | 13 |
| Q20 | Games, exercise and recreation | 15 |
| Q21 | Historical technology and scientific biographies | 9 |
| Q22 | Arctic, tropical, desert and high-altitude survival | 4 |

## Reproduction

Use the bundled Python runtime and project-local libraries in `build/tools/python` (versions pinned in `scripts/prepare/wikipedia-requirements.txt`). From the project root, run `scripts/prepare/wikipedia-select.py`, then `scripts/prepare/wikipedia-package.py`, then `scripts/verify/wikipedia-focused.py`, then `scripts/prepare/wikipedia-register.py`, then `node scripts/collect/organize.mjs`. The packaging step expects the saved CC license text in `downloads/software/cc-by-sa-4.0-legalcode.txt`. Do not run concurrent manifest writers. Regenerating the selection must be followed by packaging before registration.
