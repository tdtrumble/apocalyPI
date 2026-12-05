"""Prepare a bounded Americas terrain overview from public-domain Natural Earth data."""
from pathlib import Path
import json,zipfile,hashlib,shutil
import os
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[2]
work=ROOT/'build/work/americas-terrain'
out=ROOT/'content/library/maps/topographic/LIB-004-overview';out.mkdir(parents=True,exist_ok=True)
with zipfile.ZipFile(work/'NE2_50M_SR_W.zip')as z:
 source=work/'NE2_50M_SR_W.tif'
 if not source.exists():
  with z.open('NE2_50M_SR_W/NE2_50M_SR_W.tif')as src,source.open('wb')as dst:shutil.copyfileobj(src,dst)
world=Image.open(source).convert('RGB')
# Equirectangular 30 pixels per degree; crop -180..-10 longitude, -60..85 latitude.
box=(0,150,5100,4500);image=world.crop(box);mask=Image.new('L',image.size);pen=ImageDraw.Draw(mask);borders=[];labels=[]
data=json.loads((work/'countries.geojson').read_text(encoding='utf8'))
for feature in data['features']:
 prop=feature['properties'];g=feature['geometry'];polys=g['coordinates'] if g['type']=='MultiPolygon' else [g['coordinates']]
 largest=None
 for poly in polys:
  ring=poly[0];lon=sum(p[0]for p in ring)/len(ring);lat=sum(p[1]for p in ring)/len(ring)
  in_americas=prop['CONTINENT']in('North America','South America') or (prop['NAME']=='France'and -82<lon<-34 and -56<lat<60)
  if not in_americas or not(-180<lon<-10 and -60<lat<85):continue
  if -163<lon<-152 and 17<lat<25:continue # Hawaii is outside the approved immediate surroundings.
  xy=[((p[0]+180)*30,(85-p[1])*30)for p in ring];pen.polygon(xy,fill=255)
  for hole in poly[1:]:pen.polygon([((p[0]+180)*30,(85-p[1])*30)for p in hole],fill=0)
  borders.append(xy)
  area=abs(sum(xy[i][0]*xy[(i+1)%len(xy)][1]-xy[(i+1)%len(xy)][0]*xy[i][1]for i in range(len(xy))))/2
  if largest is None or area>largest[0]:largest=(area,lon,lat)
 if largest and largest[0]>12000:labels.append((prop['NAME'],largest[1],largest[2]))
ocean=Image.new('RGB',image.size,'#d8e6ef');ocean.paste(image,mask=mask);image=ocean
draw=ImageDraw.Draw(image)
font_path = (Path(os.environ['WINDIR']) / 'Fonts/arial.ttf' if os.name == 'nt'
             else Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'))
font = ImageFont.truetype(font_path, 22) if font_path.is_file() else ImageFont.load_default()
for lon in range(-170,-9,10):
 x=(lon+180)*30;draw.line((x,0,x,image.height),fill='#a5bac9',width=1);draw.text((x+4,4),f'{lon}°',fill='#24384a',font=font)
for lat in range(-50,81,10):
 y=(85-lat)*30;draw.line((0,y,image.width,y),fill='#a5bac9',width=1);draw.text((4,y+4),f'{lat}°',fill='#24384a',font=font)
for poly in borders:draw.line(poly,fill='#73745c',width=1)
for name,lon,lat in labels:draw.text(((lon+180)*30,(85-lat)*30),name,fill='#172819',font=font,anchor='mm',stroke_width=2,stroke_fill='#f6f2df')
image.save(out/'americas-relief-overview.png',optimize=True)
(out/'americas-relief-overview.pgw').write_text('0.0333333333333333\n0\n0\n-0.0333333333333333\n-179.98333333333333\n84.98333333333333\n')
(out/'americas-relief-overview.prj').write_text('GEOGCS["WGS 84",DATUM["WGS_1984",SPHEROID["WGS 84",6378137,298.257223563]],PRIMEM["Greenwich",0],UNIT["degree",0.0174532925199433]]')
(out/'index.html').write_text('''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Americas terrain overview</title><body style="font:18px/1.5 sans-serif;max-width:90rem;margin:2rem auto;padding:1rem"><h1>Americas terrain overview</h1><p>Continental relief context from Natural Earth, 1:50 million source data. This overview does not provide detailed contour lines, trail surveying or nautical soundings. Use detailed local topographic sheets for off-road route planning.</p><p>Extent: 180°W–10°W, 60°S–85°N. Country outlines and graticule added; unrelated land masked; remote Pacific islands excluded. The eastern Aleutians are shown; the western Aleutians beyond 180°W require a separate inset. Public-domain source: <a href="https://www.naturalearthdata.com/downloads/50m-raster-data/50m-natural-earth-2/">Natural Earth II shaded relief</a> and <a href="https://github.com/nvkelso/natural-earth-vector">Natural Earth country boundaries</a>. Prepared for apocalyPI, 2026-11-25. Image dimensions: 5100 × 4350 pixels. The accompanying PGW/PRJ files retain WGS84 coordinates.</p><p><a href="americas-relief-overview.png">Open full-resolution map</a></p><img src="americas-relief-overview.png" alt="Shaded relief of North, Central and South America, Greenland and nearby islands" style="width:100%;height:auto"></body></html>''',encoding='utf8')
records=[]
for file in out.iterdir():
 b=file.read_bytes();records.append({'catalog_id':'LIB-004','title':'Americas terrain overview — '+file.name,'source_url':'https://www.naturalearthdata.com/downloads/50m-raster-data/50m-natural-earth-2/','original_path':file.relative_to(ROOT).as_posix(),'curated_path':file.relative_to(ROOT).as_posix(),'acquired_at':'2026-11-25','bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'media_type':'text/html'if file.suffix=='.html'else'image/png'if file.suffix=='.png'else'text/plain','selected':True,'geography_in_scope':True,'offline_entrypoint':file.name=='index.html','resource_only':file.name!='index.html','usage_terms':'Natural Earth public domain; source credit retained','offline_verification':'Raster decoded and cropped; georeference retained; final visual check pending','image_inclusion':'included'})
(ROOT/'content/metadata/americas-terrain.json').write_text(json.dumps({'records':records,'limits':'Continental relief overview only; detailed topo sheets not acquired; western Aleutians inset pending'},indent=2)+'\n')
print('Prepared terrain overview:',sum(r['bytes']for r in records),'bytes',flush=True)
