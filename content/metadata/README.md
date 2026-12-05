# Acquired content metadata

`manifest.json` records actual acquired files. Collection status is summarized in `acquisition-summary.md`, with detailed attempt results in `acquisition-status.json` and file checks in `file-audit.json`. The working list lives in `catalog/materials.md`; a source link alone is not proof of acquisition or inclusion.

Each future file record should contain its catalog ID, title, edition, source URL, acquisition date, original relative path, curated relative path, byte size, SHA256, media type, usage terms, required attribution, offline verification result, and image-inclusion status. Record multiple files for a chapter-based book under the same catalog ID.

Keep original and prepared file hashes separately when a transformation changes bytes. Resolve redistribution and export restrictions for purchased books before including them in a shared image. Do not put private document contents in metadata committed to source control.
