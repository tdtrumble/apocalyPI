# apocalyPI offline reference device

apocalyPI is an offline reference library, map reader and controller-friendly launcher for Raspberry Pi. This repository contains the application, image builder, hardware notes, source catalogs, preparation tools, and library files that fit in Git. Purchased editions, oversized library files, user-supplied ROMs, and finished disk images stay local. Find the original publishers and download locations in the [source references](catalog/SOURCE-REFERENCES.md) and the [large-file download list](content/LARGE-FILE-DOWNLOADS.md).

Start with [BUILDING.md](BUILDING.md) for prerequisites and image generation, and [public archive contents](docs/public-archive.md) for exclusions and checks before publishing.

```bash
python3 scripts/verify/public-archive.py
python3 build-image.py --plan --pi pi1 --sd-card-gb 64 --size-gb 52
sudo python3 build-image.py
```

Use the SD card's actual reported capacity, expressed in decimal GB. The builder checks the measured library and ROMs against the image layout and card capacity. A fresh checkout needs the selected content supplied or prepared before a full-library image can be built. It never downloads game ROMs or writes a physical card.

## Raspberry Pi compatibility

apocalyPI was built for the original Raspberry Pi 1 Model B. It should also run on the original Pi Zero and Zero W, Pi 2, Pi 3 and Zero 2 W, and Pi 4 and Pi 400 when you select the matching board in the builder. The newer-board configurations have passed host-side tests and still need testing on physical hardware. Pi 5 and newer require a newer base OS. See the [build instructions](BUILDING.md#hardware-and-display-policy) for board selection and display limits.

## Pack the offline kit

Shut down the assembled Pi, disconnect its cables, and store it in a closed Faraday bag or shielding case. Keep a printed copy of the operating manual with the Pi, along with the wired controller or a compact keyboard and mouse. A mini keyboard with a built-in touchpad can stand in for both. [Printable operating manual](docs/booklet/README.md)

## Controller setup

The image is preconfigured for the **Rii GP100 wired USB controller**, sold on Amazon. Plug it in before starting the Pi. If you want a different controller as your default, connect it before boot and check the bindings. Recognized USB models may load a built-in profile. Follow the setup prompts for an unknown controller, or use **Start → Configure Input** in EmulationStation to change its mapping. [Controller setup details](docs/emulationstation.md) · [Rii GP100 on Amazon](https://www.amazon.com/dp/B073Z9MKKH) · [Rii product page](https://www.riitek.eu/IT/Prodotti/GP100_Black.html)

## 3D-printing the case

Use the public model page when requesting a print, since some print providers require a link they can open to retrieve the files. The case fits the original Raspberry Pi 1 Model B. [apocalyPI case on Printables](https://www.printables.com/model/1927338-raspberry-pi-model-1-b-case-apocalypi)

Many public library makerspaces offer low-cost 3D printing. Some charge just a dollar or two per hour of print time with standard filament included. Fees and library-card requirements vary. [Longwood Public Library makerLAB](https://www.longwoodlibrary.org/makerLAB) · [Patchogue-Medford Library Makerspace](https://pmlib.org/makerspace/)

## Documentation

- [Image build instructions](BUILDING.md)
- [Public archive exclusions and audit](docs/public-archive.md)
- [SD card architecture and recovery](docs/sd-card-architecture.md)
- [Writing an image from Windows](docs/write-sd-card-windows.md)
- [EmulationStation and library setup](docs/emulationstation.md)
- [ROM staging instructions](content/roms/README.md)
- [Materials and source catalog](catalog/materials.md)
- [Original Pi 1 hardware notes](docs/hardware/pi-1-model-b.md)
- [Validation checklist](docs/validation.md)
- [Development updates](docs/development-loop.md)
- [Optional printed operating booklet](docs/booklet/README.md)

## Layout

```text
catalog/             Source lists, navigation and acquisition notes
content/metadata/    Provenance, expected paths, hashes and selection metadata
content/source/      Acquired originals and maps
content/library/     Prepared offline library
content/roms/        Optional user-provided ROMs (ignored)
image/               Base/content profile, hardware policies and target overlay
scripts/             Collection, preparation, build and verification tools
docs/                Build, hardware, operation and historical validation notes
hardware/            Public case-model link
downloads/           Local OS/software downloads (ignored)
build/               Local assembly, tools and logs (ignored)
output/              Generated images and documents (ignored)
tmp/                 Local scratch and legacy preparation inputs (ignored)
```

The original Pi 1 testing image passed the recorded emulated software, reader, content and filesystem checks. Physical-board acceptance of a flashed release remains pending. Historical documents describe that development state; they do not certify the new model policies. Retained third-party software notices apply to their respective files. Library source URLs and online availability do not grant redistribution rights.

## License

The original project code, documentation, and artwork may be used, modified, and shared for noncommercial purposes under the terms in [LICENSE.md](LICENSE.md).
