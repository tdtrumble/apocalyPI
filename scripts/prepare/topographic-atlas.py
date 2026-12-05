#!/usr/bin/env python3
"""Build a bounded, offline North American contour atlas from NOAA ETOPO 2022.

Build dependencies: numpy, Pillow. Downloads official 15 arc-second GeoTIFFs
to build/work/etopo (not the image); ships only small, pre-rendered JPEG sheets.
No tile-server scraping, runtime GIS, web service or online links are needed.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import html
import json
import math
import os
from pathlib import Path
import shutil
import time
from urllib.request import urlopen

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
BASE = 'https://www.ngdc.noaa.gov/mgg/global/relief/ETOPO2022/data/15s/15s_surface_elev_gtif/'
SOURCE = 'https://www.ncei.noaa.gov/products/etopo-global-relief-model'
OUT = ROOT/'content/library/maps/topographic/LIB-004-atlas'
# Each key is the NORTH edge of a 15-degree tile; values are WEST edges.
# Bounding cells deliberately overlap neighbouring seas; E165 includes the
# western Aleutians across the date line. Hawaii is outside this selection.
CELLS = {
    15: [-90, -75, -60],
    30: [-120, -105, -90, -75, -60],
    45: [-135, -120, -105, -90, -75, -60],
    60: [165, -180, -165, -150, -135, -120, -105, -90, -75, -60, -45],
    75: [-180, -165, -150, -135, -120, -105, -90, -75, -60, -45, -30, -15],
    90: [-150, -135, -120, -105, -90, -75, -60, -45, -30, -15]
}
AREAS = {
    15: 'Central America and southern Caribbean',
    30: 'Mexico, Gulf of Mexico and Caribbean islands',
    45: 'United States and southern Canada',
    60: 'Alaska, Aleutians and central Canada',
    75: 'Northern Canada, Alaska and Greenland',
    90: 'Canadian Arctic and northern Greenland'
}
# Orientation landmarks only; these are not a street gazetteer.
PLACES = [
    ('Anchorage',61.22,-149.90),('Fairbanks',64.84,-147.72),('Nome',64.50,-165.41),('Unalaska',53.87,-166.54),
    ('Vancouver',49.28,-123.12),('Whitehorse',60.72,-135.05),('Yellowknife',62.45,-114.38),
    ('Calgary',51.05,-114.07),('Edmonton',53.55,-113.49),('Winnipeg',49.90,-97.14),
    ('Toronto',43.65,-79.38),('Ottawa',45.42,-75.70),('Montreal',45.50,-73.57),
    ('Quebec City',46.81,-71.21),('Halifax',44.65,-63.57),('St Johns',47.56,-52.71),
    ('Iqaluit',63.75,-68.52),('Nuuk',64.18,-51.72),('Bermuda',32.30,-64.78),
    ('Seattle',47.61,-122.33),('Portland',45.52,-122.68),('San Francisco',37.77,-122.42),
    ('Los Angeles',34.05,-118.24),('Las Vegas',36.17,-115.14),('Phoenix',33.45,-112.07),
    ('Salt Lake City',40.76,-111.89),('Denver',39.74,-104.99),('Helena',46.59,-112.04),
    ('Boise',43.62,-116.20),('Cheyenne',41.14,-104.82),('Albuquerque',35.08,-106.65),
    ('Bismarck',46.81,-100.78),('Pierre',44.37,-100.35),('Lincoln',40.81,-96.68),
    ('Topeka',39.05,-95.68),('Oklahoma City',35.47,-97.52),('Dallas',32.78,-96.80),
    ('Austin',30.27,-97.74),('Houston',29.76,-95.37),('Minneapolis',44.98,-93.27),
    ('Des Moines',41.59,-93.62),('Chicago',41.88,-87.63),('St Louis',38.63,-90.20),
    ('Little Rock',34.75,-92.29),('New Orleans',29.95,-90.07),('Detroit',42.33,-83.05),
    ('Indianapolis',39.77,-86.16),('Columbus',39.96,-83.00),('Nashville',36.16,-86.78),
    ('Atlanta',33.75,-84.39),('Miami',25.76,-80.19),('Raleigh',35.78,-78.64),
    ('Washington DC',38.91,-77.04),('New York',40.71,-74.01),('Boston',42.36,-71.06),
    ('Havana',23.11,-82.37),('Nassau',25.04,-77.35),('Kingston',18.02,-76.80),
    ('Port au Prince',18.54,-72.34),('Santo Domingo',18.49,-69.93),('San Juan',18.47,-66.11),
    ('Mexico City',19.43,-99.13),('Monterrey',25.69,-100.32),('Guadalajara',20.67,-103.35),
    ('Tijuana',32.51,-117.04),('La Paz',24.14,-110.31),('Merida',20.97,-89.59),
    ('Guatemala City',14.63,-90.51),('Belize City',17.50,-88.20),('San Salvador',13.69,-89.19),
    ('Tegucigalpa',14.07,-87.19),('Managua',12.14,-86.25),('San Jose',9.93,-84.08),
    ('Panama City',8.98,-79.52),('Port of Spain',10.66,-61.52),('Bridgetown',13.10,-59.62)
]


def name(north, west):
    return f'N{north:02}{"W" if west < 0 else "E"}{abs(west):03}'


def bounds(north, west, span):
    def lon(value):
        return f'{abs(value):g}{"W" if value<0 else "E"}'
    return f'{north-span:g} to {north:g} N, {lon(west)} to {lon(west+span)}'


def get_source(cell):
    north, west = cell
    filename = f'ETOPO_2022_v1_15s_{name(north, west)}_surface.tif'
    path = ROOT/'build/work/etopo'/filename
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        for attempt in range(4):
            try:
                with urlopen(BASE+filename, timeout=120) as response, path.with_suffix('.part').open('wb') as stream:
                    shutil.copyfileobj(response, stream)
                with Image.open(path.with_suffix('.part')) as image:
                    if image.size != (3600,3600):
                        raise ValueError(f'Unexpected grid: {image.size}')
                    image.load()
                path.with_suffix('.part').replace(path)
                break
            except Exception:
                if attempt == 3:
                    raise
                time.sleep(2)
    with path.open('rb') as stream:
        digest = hashlib.file_digest(stream,'sha256').hexdigest()
    print('Source ready:', filename, flush=True)
    return dict(north=north, west=west, path=path.relative_to(ROOT).as_posix(), url=BASE+filename, sha256=digest, bytes=path.stat().st_size)


def font(size):
    if os.name == 'nt':
        filename = Path(os.environ['WINDIR']) / 'Fonts/arial.ttf'
    else:
        filename = Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')
    if filename.is_file():
        return ImageFont.truetype(filename, size)
    return ImageFont.load_default()


def render(grid, north, west, span, dest):
    z = np.asarray(grid,dtype=np.float32)
    height,width = z.shape
    # Colour ramp in metres; water stays blue (no bathymetry contours).
    stops = np.array([0,200,500,1000,2000,3000,4500,6500],dtype=float)
    colours = np.array([(203,224,174),(172,204,136),(220,217,153),(213,190,129),
        (185,157,118),(166,141,126),(205,196,188),(250,250,250)])
    rgb = np.stack([np.interp(np.maximum(z,0),stops,colours[:,i]) for i in range(3)],axis=-1)
    dy,dx = np.gradient(z)
    metres_y = span/height*111320
    metres_x = max(100,metres_y*math.cos(math.radians(north-span/2)))
    shade = np.clip(.91 + .65*(-dx/metres_x - dy/metres_y), .55,1.18)
    rgb *= shade[...,None]
    rgb[z<=0] = (171,211,229)
    bands = np.floor(np.maximum(z,0)/200)
    contours = np.zeros(z.shape,dtype=bool)
    contours[1:,:] |= bands[1:,:] != bands[:-1,:]
    contours[:,1:] |= bands[:,1:] != bands[:,:-1]
    contours &= z>0
    rgb[contours] = rgb[contours]*.68
    coast = np.zeros(z.shape,dtype=bool)
    coast[1:,:] |= (z[1:,:]>0) != (z[:-1,:]>0)
    coast[:,1:] |= (z[:,1:]>0) != (z[:,:-1]>0)
    rgb[coast] = (63,106,118)
    image = Image.new('RGB',(width+120,height+150),'#faf7eb')
    image.paste(Image.fromarray(np.clip(rgb,0,255).astype('uint8')),(60,60))
    draw = ImageDraw.Draw(image)
    draw.text((14,8),f'North American Topographical Atlas | {bounds(north,west,span)}',font=font(17),fill='black')
    # Geographic graticule. Plate carree projection: horizontal distances vary
    # with latitude; avoid presenting a misleading constant-distance scale bar.
    for i in range(6):
        x,y = 60+i*width/5,60+i*height/5
        draw.line((x,60,x,60+height),fill='#82988b',width=1)
        draw.line((60,y,60+width,y),fill='#82988b',width=1)
        longitude = west+i*span/5
        draw.text((x-22,40),f'{abs(longitude):g}{"W" if longitude<0 else "E"}',font=font(12),fill='black')
        draw.text((4,y-6),f'{north-i*span/5:g} N',font=font(11),fill='black')
    for label,lat,lon in PLACES:
        if north-span <= lat < north and west <= lon < west+span:
            x=60+(lon-west)/span*width;y=60+(north-lat)/span*height
            draw.ellipse((x-3,y-3,x+3,y+3),fill='black')
            draw.text((min(x+6,width-100),y-14),label,font=font(13),fill='black',stroke_width=2,stroke_fill='white')
    # Label representative index elevations so contour heights can be read
    # without relying solely on the colour ramp. Labels sit on source samples
    # within 20 metres of the named index height.
    for level in range(1000,7000,1000):
        candidates=np.argwhere(np.abs(z[40:-40,40:-40]-level)<20)
        if len(candidates):
            y,x=candidates[len(candidates)//2]+40
            draw.text((int(x)+60,int(y)+60),f'{level}m',font=font(12),fill='#543c2b',stroke_width=1,stroke_fill='#faf7eb')
    for i,elevation in enumerate((0,200,500,1000,2000,3000,4500)):
        x=60+i*(width/7)
        draw.rectangle((x,height+80,x+width/7-3,height+94),fill=tuple(colours[i].astype(int)))
        draw.text((x,height+98),f'{elevation}m',font=font(12),fill='black')
    draw.text((14,height+122),'NOAA ETOPO 2022 | 15 arcsec (~460m N-S) | 200m contours | Geographic WGS84 | North up',font=font(13),fill='black')
    image.save(dest,quality=88,optimize=True)


def page(path,title,body):
    path.write_text('<!doctype html><html lang="en"><meta charset="utf-8"><title>'+html.escape(title)+
        '</title><body><h1>'+html.escape(title)+'</h1>'+body+'</body></html>',encoding='utf-8')


def build(download_only=False, max_bytes=750_000_000):
    cells=[(north,west) for north,westerns in CELLS.items() for west in westerns]
    with ThreadPoolExecutor(max_workers=3) as pool:
        sources=list(pool.map(get_source,cells))
    if download_only:
        return
    OUT.mkdir(parents=True,exist_ok=True)
    regions=[];coverage=[]
    for source in sources:
        north,west=source['north'],source['west'];key=name(north,west)
        folder=OUT/key;folder.mkdir(exist_ok=True)
        links=[]
        with Image.open(source['path']) as image:
            grid=np.asarray(image,dtype=np.float32)
        if grid.shape != (3600,3600):
            raise ValueError(f'Unexpected dimensions {grid.shape}')
        # Include all nine cells, even apparently empty low islands: no guessed
        # land mask can silently remove small islands from the claimed bounds.
        render(grid[::3,::3],north,west,15,folder/'overview.jpg')
        for row in range(3):
            for col in range(3):
                n,w=north-row*5,west+col*5
                filename=f'detail-{row+1}-{col+1}.jpg'
                render(grid[row*1200:(row+1)*1200,col*1200:(col+1)*1200],n,w,5,folder/filename)
                landmarks=', '.join(label for label,lat,lon in PLACES if n-5<=lat<n and w<=lon<w+5)
                label=bounds(n,w,5)+(' - '+landmarks if landmarks else '')
                links.append(f'<li><a href="{filename}">{html.escape(label)}</a></li>')
                coverage.append(dict(path=(folder/filename).relative_to(ROOT).as_posix(),north=n,south=n-5,west=w,east=w+5))
        title=AREAS[north]+' | '+bounds(north,west,15)
        page(folder/'index.html',title,'<p><a href="overview.jpg">Open regional overview</a></p><p>Choose a five-degree sheet for full source detail. X zooms, arrows pan, B returns.</p><ul>'+''.join(links)+'</ul>')
        landmarks=', '.join(label for label,lat,lon in PLACES if north-15<=lat<north and west<=lon<west+15)
        regions.append((north,f'<li><a href="{key}/index.html">{html.escape(bounds(north,west,15))}'+(' - '+html.escape(landmarks) if landmarks else '')+'</a></li>'))
        print('Rendered:',key,flush=True)
    sections=''.join('<h2>'+html.escape(area)+'</h2><ul>'+''.join(link for n,link in regions if n==north)+'</ul>' for north,area in AREAS.items())
    page(OUT/'index.html','American Topographical Maps',
        '<p>Offline North American elevation and contour atlas: United States, Canada, Mexico, Greenland, Central America, Caribbean, Bermuda and Aleutians. '
        'Select an area below, open its overview, then choose a five-degree detail sheet by coordinates or landmark city. Search this page with Ctrl+F / Y. '
        'All map images and links are stored on the card.</p>'
        '<p>Source: NOAA ETOPO 2022 surface elevation, 15 arc seconds (about 460 metres north-south; east-west spacing varies with latitude). '
        'Colours show height in metres above sea level; dark lines are 200-metre contour boundaries. North is up. Grid labels are decimal degrees; '
        'W means west longitude; E means east. Regional overviews are reduced; detail sheets preserve every source sample.</p>'
        '<p>These maps show regional hills, mountain ranges and valleys. They do not resolve streets, trails, buildings, ditches or small changes in elevation. '
        'City dots are orientation landmarks only. Use LIB-003 for streets. This is not a flood hazard map. Polar ocean coverage ends at the listed coordinate cells; '
        'Hawaii and remote Pacific islands are excluded.</p>'+sections)
    paths=sorted(p for p in OUT.rglob('*') if p.is_file())
    total=sum(p.stat().st_size for p in paths)
    if total>max_bytes:
        raise ValueError(f'Atlas {total} bytes exceeds image allowance {max_bytes}; not selected')
    metadata=ROOT/'content/metadata';manifest_path=metadata/'manifest.json'
    manifest=json.loads(manifest_path.read_text(encoding='utf-8'))
    for item in manifest['items']:
        if item['catalog_id']=='LIB-004':
            item['selected']=False
    records=[]
    for path in paths:
        relative=path.relative_to(ROOT).as_posix()
        records.append(dict(catalog_id='LIB-004',title='North American elevation and contour atlas',
            original_path=relative,curated_path=relative,selected=True,resource_only=path!=OUT/'index.html',
            offline_entrypoint=path==OUT/'index.html',bytes=path.stat().st_size,
            sha256=hashlib.sha256(path.read_bytes()).hexdigest(),source_url=SOURCE,acquired_at='2026-11-29',
            usage_terms='NOAA ETOPO 2022 public data; credit NOAA NCEI; derived cartography by apocalyPI',
            offline_verification='Decoded official 3600x3600 elevation grid; native-resolution 5-degree JPEG sheets'))
    registered={i['original_path'] for i in records}
    manifest['items']=[i for i in manifest['items'] if i.get('original_path') not in registered]+records
    manifest_path.write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    status_path=metadata/'acquisition-status.json';status=json.loads(status_path.read_text(encoding='utf-8'))
    status['LIB-004']=dict(status=f'Acquired: {len(coverage)} regional contour sheets; NOAA ETOPO 2022, 15 arcsec; not street-level topo',
        offline_index=(OUT/'index.html').relative_to(ROOT).as_posix(),offline_index_label='Open North American topographical atlas',
        report='content/metadata/topographic-atlas.json')
    status_path.write_text(json.dumps(status,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    report=dict(source=SOURCE,source_resolution_arcseconds=15,contour_interval_metres=200,
        atlas_bytes=total,source_tiles=sources,detail_sheets=coverage,
        limits='Regional terrain only; no street/trail layers or local survey detail. Geographic cells listed explicitly.')
    (metadata/'topographic-atlas.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(atlas_bytes=total,source_tiles=len(sources),detail_sheets=len(coverage))))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--download-only',action='store_true')
    parser.add_argument('--max-bytes',type=int,default=750_000_000)
    args=parser.parse_args();build(args.download_only,args.max_bytes)
