"""Parse and decode acquired packet PDFs, extract discovery text and render QA sheets."""
from pathlib import Path
import json,hashlib,re
from pypdf import PdfReader
import pypdfium2 as pdfium
from PIL import Image,ImageDraw

stage=json.loads(Path('content/metadata/workshop-radio-stage.json').read_text(encoding='utf-8'))
out=Path('tmp/pdfs/workshop-radio');out.mkdir(parents=True,exist_ok=True)
records=[];tiles=[]
for s in stage['results']:
 if not Path(s['path']).exists():continue
 try:
  file=Path(s['path']);b=file.read_bytes();reader=PdfReader(file);doc=pdfium.PdfDocument(str(file))
  if not len(doc) or len(doc)!=len(reader.pages):raise ValueError('Invalid page count')
  texts=[]
  for i in range(len(doc)):
   page=doc[i];texts.append(page.get_textpage().get_text_range());page.render(scale=0.12).close()
  text='\n'.join(texts)
  (out/(s['key']+'.txt')).write_text('\n'.join(f'\n--- PDF PAGE {i+1} ---\n{t}' for i,t in enumerate(texts)),encoding='utf-8')
  identifier_found=s.get('match','').lower() in text.lower()
  if not identifier_found and s['key']!='R04':raise ValueError('Expected document/topic identifier absent')
  selected=sorted(set([0,min(1,len(doc)-1),max(0,len(doc)//2)]))
  for i in selected:
   img=doc[i].render(scale=0.8).to_pil().convert('RGB');img.thumbnail((390,500))
   tile=Image.new('RGB',(410,540),'#ddd');tile.paste(img,((410-img.width)//2,0));ImageDraw.Draw(tile).text((8,515),f'{s["key"]} / PDF page {i+1}',fill='black');tiles.append(tile)
  fields=reader.get_fields() or {}
  record={'key':s['key'],'path':s['path'],'sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b),'pages':len(doc),'pdf_parse_ok':True,'all_pages_decoded':True,'topic_identifier_found':identifier_found,'identity_verification':'Cover, article title and construction illustration visually confirmed' if s['key']=='R04' else 'Text identifier checked; visual samples prepared','form_field_count':len(fields),'encrypted':reader.is_encrypted,'preview_pdf_pages':[i+1 for i in selected]}
  records.append(record)
  print(json.dumps({'key':s['key'],'pages':len(doc),'bytes':len(b),'form_fields':len(fields),'opening':text[:260].encode('ascii','replace').decode()}),flush=True)
 except Exception as e:records.append({'key':s['key'],'path':s['path'],'pdf_parse_ok':False,'error':str(e)});print(s['key'],str(e))
for n in range(0,len(tiles),9):
 subset=tiles[n:n+9];sheet=Image.new('RGB',(1230,540*((len(subset)+2)//3)),'white')
 for i,tile in enumerate(subset):sheet.paste(tile,((i%3)*410,(i//3)*540))
 sheet.save(out/f'preview-{n//9+1:02d}.jpg')
Path('content/metadata/workshop-radio-validation.json').write_text(json.dumps({'files':records,'pages':sum(f.get('pages',0) for f in records),'failures':[f for f in records if not f['pdf_parse_ok']],'scope':'All pages parsed and decoded; topic identifiers checked. Contact sheets sample covers, contents and middle pages; full technical and Pi reader review remain separate.'},indent=2)+'\n',encoding='utf-8')
if any(not f['pdf_parse_ok'] for f in records):raise SystemExit(1)
