# Public source archive

This repository preserves code, editable project documentation, reference files, source URLs, hashes and preparation instructions. The [source references](../catalog/SOURCE-REFERENCES.md) identify upstream websites. Consult their terms for permission to redistribute individual works.

The ignore rules keep these on the workstation:

- Purchased books and their local conversions and page caches, plus personal files, ROMs, BIOS files and saves.
- Library files larger than 100 MiB. Restore the public ones from the [large-file download list](../content/LARGE-FILE-DOWNLOADS.md).
- Local software and OS downloads and the intro video script.
- Build tools, logs, temporary imports, exported images, generated PDFs and local ROM/import inventories.
- The manually supplied booklet source kit/cover, downloaded case meshes and historical scripts tied to particular local image snapshots.
- Credentials, local environment files and editor caches.

The archive includes the approved boot and Library artwork, the Printables case link, editable booklet HTML and third-party software notices. Downloaded case meshes and the supplied booklet cover are kept local. To generate the optional booklet, supply a cover at `docs/booklet/source/cover.jpeg`.

Before publishing, run from the repository root:

```bash
python3 scripts/verify/public-archive.py
```

The audit works before Git initialization. It checks files selected by the ignore rules, detects common credential and machine-specific patterns and flags unexpected payloads or large files. In an existing repository it also checks tracked files: adding a path to `.gitignore` does not remove it from the index or history. This folder had no Git repository when prepared for this archive. The audit does not review remote history or establish redistribution rights.

The included library may exceed GitHub’s 2 GiB limit for a single push. Stage the initial publication in batches if the compressed push would exceed that limit. [GitHub’s guide to splitting large pushes](https://docs.github.com/en/get-started/using-git/troubleshooting-the-2-gb-push-limit)

A fresh clone does not contain the complete library. Collection/preparation scripts and `content/metadata/manifest.json` retain provenance and expected paths. Missing selected originals with verified direct HTTPS downloads can be acquired by the builder after confirmation; manually sourced books, prepared map/Wikipedia outputs and other unavailable inputs must be supplied locally. The full-library build stops if selected inputs are absent. ROMs are optional and are never downloaded by the builder.

Only a Pi 1 testing image had previously undergone the documented emulated software checks. New model policies and every freshly built image require physical-board acceptance. This archive is a historical project, with a pinned Bullseye base and offline/local-use assumptions; see `BUILDING.md` for target choices and build requirements.
