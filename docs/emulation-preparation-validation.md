# Emulation and catalog preparation validation

Completed November 26, 2026 on the Windows build host.

- Ten host checks passed: selected-content/dependency closure, source archive hashes and pinned submodules, archive extraction, local path containment, HTML links/images, ROM inventory, GUI navigation/back, controller search keyboard and EPUB reading, PDF rendering/page changes/zoom, and window captures.
- Python compilation and Bash provisioning syntax checks passed.
- Generated catalog: 125 entries, 124 with local files. LIB-002 remains visible with its build-host-only raw-map status.
- Content copy plan: 1,361 files, 35,156,234,342 bytes, no missing dependencies or blocked links.
- Fourteen selected emulator/frontend/theme source archives and submodules verified against the source lock, approximately 77.7 MB. These are source inputs; target binaries and OS dependencies remain to be built/installed.
- ROM inventory is empty. Supply game files in `content/roms/{gb,gbc}/` before provisioning or directly in the installed user's `RetroPie/roms/` folders afterward.
- Desktop and enlarged catalog captures were inspected. Native-window capture succeeded; whole-screen capture was unavailable in this execution session.

Run `python3 scripts/verify/emulation-preparation.py --gui` to repeat host checks with Tk, Pillow and Poppler installed. The source extraction check reuses an already extracted test tree when present. These tests exercise application actions and virtual-keyboard navigation; they do not establish physical gamepad compatibility.

No Pi OS was installed here and no SD-card image was captured. Exact base-image pinning, ARMv6 compilation/dependency availability, cold boot, console/X11/desktop transitions, physical controller behavior, Kiwix/Navit compatibility, audio and game/save performance remain hardware acceptance requirements in [the setup guide](emulationstation.md).
