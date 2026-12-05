#!/bin/bash
# Render using the exact NanoSVG bundled with the pinned ES source.
set -euo pipefail
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
work=$repo/build/work/boot-artwork
mkdir -p "$work"
cat > "$work/render.cpp" <<'CPP'
#define NANOSVG_IMPLEMENTATION
#include "nanosvg.h"
#define NANOSVGRAST_IMPLEMENTATION
#include "nanosvgrast.h"
#include <cassert>
#include <cstdio>
#include <vector>
int main(int argc, char** argv) {
    auto svg=nsvgParseFromFile(argv[1],"px",96);
    assert(svg && svg->width==640 && svg->height==360);
    std::vector<unsigned char> rgba(640*360*4);
    auto raster=nsvgCreateRasterizer();
    nsvgRasterize(raster,svg,0,0,1,rgba.data(),640,360,640*4);
    auto out=fopen(argv[2],"wb");
    fwrite(rgba.data(),1,rgba.size(),out);fclose(out);
    nsvgDeleteRasterizer(raster);nsvgDelete(svg);
}
CPP
g++ -O2 -I "$repo/build/work/emulation-source-test/tmp/build/emulationstation/external/nanosvg" "$work/render.cpp" -o "$work/render"
"$work/render" "$repo/image/overlay/usr/share/apocalypi/boot.svg" "$work/boot.rgba"
python3 - "$work" <<'PY'
from PIL import Image
from pathlib import Path
import sys
work=Path(sys.argv[1])
im=Image.frombytes('RGBA',(640,360),(work/'boot.rgba').read_bytes())
im.save(work/'boot.png')
assert len(im.getcolors(640*360)) > 20
print('PASS: supplied boot artwork renders with pinned EmulationStation NanoSVG')
PY
