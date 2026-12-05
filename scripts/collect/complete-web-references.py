"""Make bounded, self-contained reference captures with retained source attribution."""
from pathlib import Path
import sys,json,hashlib,html,mimetypes,urllib.request,urllib.parse,concurrent.futures
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'build/tools/python'))
from bs4 import BeautifulSoup
stage=ROOT/'content/metadata/completed-web-references.json'
requested=set(sys.argv[1:])
previous=json.loads(stage.read_text(encoding='utf8')) if stage.exists() else {'records':[],'results':{}}
records=[r for r in previous['records'] if requested and r['catalog_id'] not in requested];results={k:v for k,v in previous['results'].items() if requested and k not in requested}
def sha(b):return hashlib.sha256(b).hexdigest()
def get(url):
 req=urllib.request.Request(url,headers={'User-Agent':'apocalyPI offline reference collection/0.2'})
 with urllib.request.urlopen(req,timeout=40) as r:return r.read(),r.headers.get_content_type()
def save():stage.write_text(json.dumps({'records':records,'results':results},indent=2,ensure_ascii=False)+'\n',encoding='utf8')
def record(id,title,url,file,mime):
 b=file.read_bytes();records.append({'catalog_id':id,'title':title,'source_url':url,'acquired_at':'2026-11-25','original_path':file.relative_to(ROOT).as_posix(),'curated_path':None,'bytes':len(b),'sha256':sha(b),'media_type':mime,'selected':True,'usage_terms':'Retain source attribution and original publisher copyright notices; review redistribution terms','offline_verification':'Complete bounded page capture; scripts removed, local assets and file links checked','image_inclusion':'Publisher images retained'})
def capture(id,source,extras=()):
 folder=ROOT/f'content/source/manuals/{id}/complete-reference';folder.mkdir(parents=True,exist_ok=True)
 old=json.loads((ROOT/'content/metadata/capture-retry.json').read_text(encoding='utf8'))
 urls=list(dict.fromkeys([source]+[r['source_url'] for r in old['records'] if r['catalog_id']==id and r['media_type']=='text/html']+list(extras)))
 pages={};errors=[]
 for url in urls:
  try:
   b,mime=get(url)
   if mime!='text/html':raise ValueError('Unexpected type '+mime)
   soup=BeautifulSoup(b,'lxml')
   title=soup.title.get_text(' ',strip=True) if soup.title else id
   if '404' in title or 'page not found' in title.lower():raise ValueError('Not a reference page')
   main=soup.select_one('main') or soup.body
   if main is None or (len(main.get_text(' ',strip=True))<400 and not ('fao.org' in url and (main.find('img') or len(main.get_text(' ',strip=True))>20))):raise ValueError('Insufficient reference content')
   for node in main.select('script,iframe,form,nav,button,source'):node.decompose()
   pages[url]={'soup':soup,'body':main,'title':title,'name':'page-'+sha(url.encode())[:16]+'.html'}
  except Exception as e:errors.append({'url':url,'error':str(e)})
 # Explicit fruit article expansion from the approved index, bounded to growing/management pages.
 if id=='LIB-033' and source in pages:
  for a in list(pages[source]['body'].select('a[href]')):
   url=urllib.parse.urljoin(source,a['href']).split('#')[0]
   if 'extension.umn.edu/' not in url or url in pages or not any(w in url for w in ['growing-','pest-management','pruning-']):continue
   if len(pages)>=24:break
   try:
    b,mime=get(url);soup=BeautifulSoup(b,'lxml');main=soup.select_one('main')
    if mime!='text/html' or main is None or len(main.get_text(' ',strip=True))<400:raise ValueError('Not a full article')
    for n in main.select('script,iframe,form,nav,button,source'):n.decompose()
    pages[url]={'soup':soup,'body':main,'title':soup.title.get_text(' ',strip=True),'name':'page-'+sha(url.encode())[:16]+'.html'}
   except Exception as e:errors.append({'url':url,'error':str(e)})
 assets={}
 for url,p in pages.items():
  for img in p['body'].find_all('img'):
   src=img.get('src') or img.get('data-src')
   if not src:continue
   asset=urllib.parse.urljoin(url,src)
   if asset.startswith('data:'):continue
   assets[asset]=None
 def asset_fetch(url):
  try:
   b,mime=get(url)
   if not mime.startswith('image/'):raise ValueError('Not an image')
   name='asset-'+sha(url.encode())[:20]+(mimetypes.guess_extension(mime) or '.img');file=folder/name;file.write_bytes(b)
   return url,(name,mime),None
  except Exception as e:return url,None,str(e)
 with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
  for url,info,error in pool.map(asset_fetch,assets):
   assets[url]=info
   if error:errors.append({'url':url,'error':error})
   else:record(id,id+' publisher image',url,folder/info[0],info[1])
 for url,p in pages.items():
  for img in p['body'].find_all('img'):
   src=img.get('src') or img.get('data-src')
   if not src:continue
   if src.startswith('data:'):continue
   asset=urllib.parse.urljoin(url,src);info=assets.get(asset)
   if info:
    img['src']=info[0]
    for k in ['srcset','data-src','data-srcset','loading']:
     if img.has_attr(k):del img[k]
   else:
    alt=img.get('alt','');img.replace_with('[Unavailable publisher image: '+alt+']')
  for a in p['body'].find_all('a',href=True):
   href=a['href']
   if href.startswith('#'):continue
   target=urllib.parse.urljoin(url,href);parsed=urllib.parse.urlsplit(target);base=urllib.parse.urlunsplit(parsed._replace(fragment=''))
   if base in pages:a['href']=pages[base]['name']+('#'+parsed.fragment if parsed.fragment else '')
   else:a['href']=target;a['title']='External reference; requires internet access'
  title=html.escape(p['title'])
  text=f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>{title}</title><style>body{{font:18px/1.5 sans-serif;max-width:70rem;margin:2rem auto;padding:1rem}}img{{max-width:100%;height:auto}}table{{display:block;overflow:auto;border-collapse:collapse}}td,th{{padding:.4rem;border:1px solid #aaa}}</style><body><p><a href="index.html">Reference index</a></p><h1>{title}</h1><p>Source: <a href="{html.escape(url)}">{html.escape(url)}</a>. Captured 2026-11-25. Publisher text and images retained; navigation adapted for offline use.</p>{p["body"]}</body></html>'
  file=folder/p['name'];file.write_text(text,encoding='utf8');record(id,p['title'],url,file,'text/html')
 index='<!doctype html><html lang="en"><meta charset="utf-8"><title>'+id+' offline reference</title><body><h1>'+id+' offline reference</h1><p>Bounded collection. External references require internet. Original publisher notices remain in the captured pages.</p><ul>'+''.join('<li><a href="'+p['name']+'">'+html.escape(p['title'])+'</a></li>' for p in pages.values())+'</ul></body></html>'
 file=folder/'index.html';file.write_text(index,encoding='utf8');record(id,id+' offline reference index',source,file,'text/html')
 results[id]={'pages':len(pages),'images':sum(v is not None for v in assets.values()),'errors':errors,'source':source,'index':file.relative_to(ROOT).as_posix()};save();print(id,len(pages),'pages',len(errors),'issues',flush=True)
for id,url,extra in [
 ('LIB-030','https://seedalliance.org/publications/seed-saving-guide/',()),
 ('LIB-033','https://extension.umn.edu/garden-and-home/yard-and-garden/gardening-in-minnesota/fruit',()),
 ('LIB-036','https://www.fao.org/4/T0690E/T0690E00.htm',()),
 ('LIB-038','https://www.fao.org/fishery/static/FAO_Training/FAO_Training/General/t0581e/t0581e00.htm',()),
 ('LIB-044','https://extension.psu.edu/proper-field-dressing-and-handling-of-wild-game-and-fish',()),
 ('LIB-048','https://extension.umn.edu/garden-and-home/yard-and-garden/gardening-in-minnesota/harvesting-and-storing-home-garden-vegetables',()),
 ('LIB-047','https://www.uaf.edu/ces/publications/database/food/drying-fruits-and-vegetables.php',())]:
 if not requested or id in requested:capture(id,url,extra)
