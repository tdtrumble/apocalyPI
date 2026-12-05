# Storage and booklet host validation

26 November 2026. This records host validation, not Pi or printer acceptance.

- `scripts/verify/emulation-preparation.py --gui`: 11 tests passed, including source checksums, selected-content link closure, ROM inventory, controller-style folder/document/back actions in User Files, library navigation, EPUB reading, PDF page/zoom handling and desktop/controller layout capture.
- `scripts/verify/storage-booklet.py`: 5 tests passed for aligned MBR/EBR layout across 63/64 GB capacities, rejection of undersized cards, folder containment, damaged essential-state rejection, complete selected-manual coverage, cover hash preservation, physical PDF dimensions and long-edge imposition/page coverage.
- `bash -n`: state, ZRAM and provisioning shell syntax checked. Windows sandbox shared-memory restrictions required the read-only Bash check outside the sandbox.
- Python syntax compilation passed for the new build/runtime scripts and edited capacity-report generators.
- Release generation without a release ID, installed root and verification record was rejected as intended. No verified release build was attempted.
- Both PDFs were rendered with Poppler and all 67 reading pages / 19 printing-PDF pages reviewed through numbered contact sheets. Cover artwork, body headings, page numbers, high-contrast diagrams, complete index, crop/fold marks, padding and administration page were checked. The duplex layout contains 72 finished pages including five padding blanks, nine Letter sheets, and printable PDF range **2-19**. Artwork SHA256 matches the original supplied JPEG.

The bundled Tcl scripts could not initialize directly from the WindowsApps runtime path. Copying those unchanged runtime Tcl/Tk resources to `tmp/booklet-tcl` and setting `TCL_LIBRARY`/`TK_LIBRARY` allowed the GUI checks to pass. No launcher dependency workaround is installed on the Pi by this host setup.

Remaining: pin and assemble the base image, execute target finalization, boot the original Model B, test both memory revisions where available, verify initramfs lower/upper mounts and memory use, inject data/swap failures, exercise actual save/core overrides and power interruption, review individual manufacturer titles/model coverage and distribution rights, verify supplied accessories, and perform an actual 100% duplex cut/fold/staple print test. See [storage architecture](sd-card-architecture.md), [booklet maintenance](booklet/README.md) and the generated administrative page.
