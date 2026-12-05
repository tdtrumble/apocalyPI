# Pi 1 application compatibility

The Pi 1 Model B uses ARMv6 and has 256 or 512 MB RAM. Verify each application and all its shared libraries on that architecture before including it in a bootable image. A modern ARM64 or ARMv7 binary will not work merely because Linux itself boots.

## Candidate software

| Component | Intended role | Pi 1 status | Next verification |
| --- | --- | --- | --- |
| Raspberry Pi OS Lite 32-bit Bullseye plus X11 Raspberry Pi desktop | Initial emulation experiment | Provisioner targets this ARMv6 environment; board boot test pending. | Base archive/checksum is pinned; boot the physical board. |
| Official Kiwix tools 3.8.2 ARMv6 release | Read or serve full-text Wikipedia | Bullseye tools 3.1.2 reject the newer archives. The checksum-pinned official ARMv6 release passes all 13 installed archive page/search checks under ARM1176 emulation. | Physical Pi CPU, memory and response-time checks remain pending. |
| Navit | Native offline road-map viewing and routing | Linux support documented; exact ARMv6 package and performance unverified. | Test regional `.bin` maps, metro detail, cross-region routes, and UI responsiveness. |
| Native Tk catalog/reader, Poppler and Pillow | Controller and desktop catalog; PDF, EPUB, HTML, text and images | Implemented; host navigation checks added; ARMv6 package/runtime test pending. | Measure memory and readability with large color manuals and maps. |
| EmulationStation, RetroArch, Gambatte | Boot frontend, Game Boy and Game Boy Color | Pinned sources compiled for ARM1176; software/core preflight passes under emulation. Physical gameplay remains pending. | Verify display transitions, gameplay, audio, controls and saves. Genesis and SNES cores were removed after hardware testing. |
| Kiwix localhost HTTP server | Native catalog reads ZIM content/search on demand | Official 3.8.2 binary overrides the stock CLI through `/usr/local/bin`; one thread, bound to localhost. All selected ZIMs passed headless requests/searches. | Confirm physical-board reading and peak RAM with networking disconnected. |
| MapLibre and PMTiles | Alternative browser map interface | Optional; modern browser and graphics requirements may exceed a Pi 1 local UI. | Evaluate on phone/laptop clients if LAN access is selected; package fonts, styles, scripts, and icons locally. |

Sources: [Kiwix downloads](https://get.kiwix.org/en/solutions/applications/download-options/), [Navit features](https://www.navit-project.org/), [PMTiles local serving](https://docs.protomaps.com/pmtiles/), and [MapLibre offline assets](https://docs.protomaps.com/basemaps/maplibre).

## Initial operating choices

Use console EmulationStation at boot and load the lightweight Raspberry Pi desktop when ES exits. The controller library uses a temporary X11 session; the desktop shortcut uses the desktop session. A local screen, controller and keyboard/mouse are the selected interface; an external phone is not required. See [setup and pending hardware checks](emulationstation.md).

Use wired Ethernet for initial setup. A hotspot needs a USB Wi-Fi adapter with a working access-point driver. GPS is optional for browsing maps; live positioning needs compatible receiver hardware and a tested input configuration.

Prepare and index large content on the build host. Keep document and map data on storage, and measure peak memory and response time under the intended workload. Record results for both the board revision and selected storage media.

The official ARMv6 Kiwix binary has merged ELF v7 attributes despite its upstream ARMv6 target. Its exact attributes, SHA256 and successful ARM1176 archive tests are retained in `downloads/software/kiwix/kiwix-binary.lock.json` and the image build records. Physical Pi acceptance remains a release gate. The testing image uses Bullseye vc4 KMS/Mesa with `cma-64`, one framebuffer and 64 MiB firmware GPU memory; graphics/VT transitions have not been tested on the board.
