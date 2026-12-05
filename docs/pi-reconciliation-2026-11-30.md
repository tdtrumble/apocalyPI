# Pi reconciliation — November 30, 2026

Compared the functioning development Pi with the local image sources before the fresh image build.

- All 34 installed overlay files matched SHA256, allowing CRLF/LF normalization. The only absent overlay entry was the empty var/lib/apocalypi/.gitkeep placeholder.
- Checked 692 installed content files identified by retained deployment receipts. 691 matched SHA256 exactly; content/library/desktop.html matched after CRLF/LF normalization. No deployed content changes needed importing.
- Installed emulator registrations use lr-gambatte, lr-quicknes, lr-genesis-plus-gx and lr-beetle-pce-fast. Fresh provisioning builds these same cores and configures the same systems; retired Genesis/SNES systems are excluded.
- Added the hardware-tested escaped-ROM-quote normalization to scripts/build/configure-session.py so fresh builds explicitly retain the development-card repair.
- Compared state-before-autologin ordering, 30-second storage discovery timeouts, triggerhappy masks and Pi graphics baseline with fresh-image scripts. Development SSH access and writable root remain development-card setup; fresh images use the intended protected-root configuration.
- Updated stale build-entry test fixtures for navigation.json and focused_wikipedia_path. Both existing build-entry tests pass; configure-session.py compiles.
- 52 GB preflight passes: 36.328 GB selected library, 0.035 GB ROMs, 39.330 GB library reservation, 8 GB root, 2 GB swap and 2.153 GB writable data.

Evidence: build/reconciliation/pi-overlay-audit.json, pi-content-audit.json, pi-system-config.txt and pi-desktop.html.

Started the public build-image.py entry point in Ubuntu WSL with --yes --size-gb 52 --jobs 2 --timezone <IANA-zone> --raw. Console log: build/logs/image-build-20261130-console.log. Build/export completion is recorded separately by the builder; this reconciliation report does not assert image completion or fresh-card hardware acceptance.

The first source build stopped before compilation because provision-pi.sh had CRLF line endings. image-host-init.sh now normalizes staged shell/shebang scripts (including overlay executables) to LF. The original workspace is retained for diagnosis. A fresh full build was started after bash syntax validation; its console is build/logs/image-build-20261130-retry-console.log.
