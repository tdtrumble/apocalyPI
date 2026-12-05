# Add your ROMs here

| System | Repository folder | Installed folder (user `pi`) | Preferred format |
| --- | --- | --- | --- |
| Game Boy | `content/roms/gb/` | `/home/pi/RetroPie/roms/gb/` | `.gb` |
| Game Boy Color | `content/roms/gbc/` | `/home/pi/RetroPie/roms/gbc/` | `.gbc` |
| NES | `content/roms/nes/` | `/home/pi/RetroPie/roms/nes/` | `.nes` |
| Game Gear | `content/roms/gamegear/` | `/home/pi/RetroPie/roms/gamegear/` | `.gg` |
| TurboGrafx-16 / PC Engine | `content/roms/pcengine/` | `/home/pi/RetroPie/roms/pcengine/` | `.pce` |

Use game files you are authorized to use. No commercial ROMs or console BIOS files are supplied. The selected cores do not require a BIOS for these cartridge systems.

The provisioner copies these files to the chosen user's `RetroPie/roms/` directory. Run `python3 scripts/prepare/roms.py` to inventory them before building. ZIP/7z archives are also recognized; use one game per archive, and prefer uncompressed files for initial testing. Restart EmulationStation after adding files. Empty game systems remain hidden until a matching ROM exists.

Current collection: [roms.md](../../catalog/roms.md) ([JSON](../../catalog/roms.json)). Regenerate the collection catalog and build inventory with `python scripts/prepare/roms.py` after changing files.

Game recommendations: [classic-games.md](../../catalog/classic-games.md). Full setup: [emulationstation.md](../../docs/emulationstation.md).
