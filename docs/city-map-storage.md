# Storage estimate: five largest cities in each U.S. state

This is a planning estimate, not a measured build of 250 selected cities. Interpret “largest” as city population, rather than metropolitan-area population. Exact boundaries, suburban buffers, merged overlapping areas and output format must be fixed before measuring a final package.

## Existing image

The current image-content plan already contains 91 OSM-derived Navit `.bin` regional maps, totaling **20,194,226,023 bytes (20.19 GB)**. The 51 U.S.-named files total **10,123,267,877 bytes (10.12 GB)**: 49 states, District of Columbia and Puerto Rico. Hawaii is excluded by the existing profile. Therefore separate city maps would largely duplicate geography already installed. Actual street-level completeness and navigation still need visual checks in those maps; merely having a state file does not prove each desired feature is present.

## Separate city extracts

[BBBike's city extract index](https://download.bbbike.org/osm/bbbike/) describes typical OSM city/region extracts as **2–50 MB each**. Multiplying that benchmark by 250 gives **0.5–12.5 GB**. This is a rough raw-data comparison, not a forecast of 250 specific Navit maps. Large metropolitan buffers can exceed the benchmark, while small city limits may be much smaller. Source sizes were checked on November 28, 2026.

The Pi's Navit reader uses its own [converted binfile format](https://navit.readthedocs.io/en/latest/user/configuration/maps/osm.html). Raw `.osm.pbf` files are build inputs, not files this launcher can display. Conversion, retained feature types and geographic overlap change the installed size; raster map tiles at multiple zoom levels have a different storage budget entirely. No fixed PBF-to-Navit size multiplier has been measured here.

The development Pi currently reports approximately **3.6 GiB free on the library partition**. Maintaining the project's 1 GiB free-space floor leaves roughly **2.6 GiB** for additional installed payload. Its free root/data space is on separate partitions. The full 0.5–12.5 GB raw-data range cannot be assumed to fit that remaining library budget.

## Practical choice

First verify the existing state maps at street scale. City bookmarks or a city-selection index could reuse those maps with very little added data. Separate city extracts are useful if we need smaller files for faster selection or want to replace larger regions; they do not automatically add street detail. A literal all-50-state selection would also require adding Hawaii, which is a change from the present geographic profile.

To obtain a defensible installed-size total, select 250 cities using a stated Census population year, define city limits or a consistent suburban buffer, merge overlaps, convert the extracts using the intended Navit feature rules, and sum the resulting `.bin` files. This task estimated space only; it did not download or select a new city collection.
