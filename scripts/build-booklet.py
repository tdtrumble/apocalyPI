#!/usr/bin/env python3
"""Render the retained editable HTML master, selected index and Letter imposition.

Default builds are staging proofs. --release requires a mounted installed tree,
release ID and signed-off verification JSON; all selected payload hashes are checked.
Dependencies: reportlab, pypdf, pillow. No network or Word installation required.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import io
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

from pypdf import PdfReader, PdfWriter, Transformation
from pypdf.generic import BooleanObject, DictionaryObject, NameObject
from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String, Circle, Group
from reportlab.lib.utils import simpleSplit
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import (BaseDocTemplate, Frame, KeepTogether, PageBreak, PageTemplate,
                               Paragraph, Spacer)
from reportlab.platypus.tableofcontents import TableOfContents

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'docs/booklet/source'
W, H = 65*mm, 105*mm
LETTER = (612, 792)
PUNCH_DIAMETER = 6*mm
PUNCH_INSET = 8*mm
TOP_CLEARANCE = 17*mm
CHECKS = ('pi1_boot', 'controller_navigation', 'desktop_navigation', 'shutdown',
          'storage_failure', 'swap_failure', 'power_sources', 'inventory',
          'catalog_titles', 'rights', 'printer_fold_test', 'emergency_review')


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024*1024), b''):
            h.update(chunk)
    return h.hexdigest()


def clean(text):
    # Some imported catalog titles were decoded as Windows-1252 upstream.
    # Recover that reversible encoding before normalizing print punctuation.
    if any(marker in text for marker in ('\u00c3', '\u00e2\u20ac')):
        try:
            text = text.encode('cp1252').decode('utf-8')
        except (UnicodeEncodeError, UnicodeDecodeError):
            pass
    text = re.sub(r'\[([^]]+)\]\([^)]+\)', r'\1', text)
    for a, b in [('—',' - '), ('–','-'), ('’',"'"), ('‘',"'"), ('“','"'), ('”','"'), ('→',' to '), ('\u00a0',' ')]:
        text = text.replace(a, b)
    return text


def group(identifier):
    n = int(identifier.split('-')[1])
    navigation = json.loads((ROOT/'catalog/navigation.json').read_text(encoding='utf-8'))
    return next((name for name, numbers in navigation['groups'].items() if n in numbers),
        'Classic literature' if 72 <= n <= 111 else 'Additional library files')


def index_records(catalog, plan, manifest):
    selected = {f['source'] for f in plan['files']}
    metadata = {}
    for item in manifest['items']:
        for key in ('original_path', 'curated_path'):
            if item.get(key): metadata[item[key]] = item
    records = []
    covered = set()
    # Large archive/map collections can be represented by collection name.
    collections = {'LIB-001','LIB-003','LIB-004','LIB-005','LIB-061'} | {f'LIB-{n:03}' for n in range(112,124)}
    title_overrides = json.loads((SOURCE/'titles.json').read_text(encoding='utf-8'))
    for entry in catalog['entries']:
        files = [f for f in entry['files'] if f['path'] in selected]
        if entry['id'] == 'LIB-061':
            known = {f['path'] for f in files}
            files += [dict(path=p, title=metadata[p]['title']) for p in sorted(selected-known)
                      if metadata.get(p, {}).get('catalog_id') == 'LIB-061']
        if not files: continue
        if entry['id'] in collections:
            description = clean('; '.join(dict.fromkeys(f['title'] for f in files)))
            if entry['id'] == 'LIB-001':
                description = 'Focused offline Wikipedia archive and available companion article files. Browse and search the collection in the Library.'
            if entry['id'] == 'LIB-061':
                description = 'Equipment operation, maintenance, repair and parts references. Browse manufacturers, models and documents in the Library.'
            if entry['id'] == 'LIB-003': description = f"{sum(f['format']=='bin' for f in files)} regional Navit maps of the Americas and nearby islands; Hawaii excluded. Regional gaps remain."
            elif entry['id'] == 'LIB-004': description = 'North American elevation and contour atlas with regional detail, Greenland, Central America and nearby islands. See atlas for resolution and coverage.'
            elif entry['id'] == 'LIB-005': description = f"{sum(f['format']=='pdf' for f in files)} public highway maps: 49 U.S. states and Puerto Rico; Hawaii excluded."
            records.append(dict(id=entry['id'], category=group(entry['id']),
                title='Equipment operation, maintenance, repair and parts manuals' if entry['id']=='LIB-061' else clean(entry['title']), description=description,
                paths=[f['path'] for f in files]))
            covered.update(f['path'] for f in files)
            continue
        candidates = [f for f in files if f['format'] not in ('png','jpg','jpeg','gif','webp')]
        # Add linked manuals even if they are only reached through packet HTML.
        known = {f['path'] for f in candidates}
        for path in sorted(selected-known):
            item = metadata.get(path, {})
            if item.get('catalog_id') == entry['id'] and Path(path).suffix.lower() in ('.pdf','.epub','.txt','.djvu'):
                candidates.append(dict(path=path, title=item['title'], format=Path(path).suffix[1:]))
        names = defaultdict(list)
        for f in candidates:
            title = clean(title_overrides.get(f['path'], f['title']))
            if re.match(r'LIB-\d+ offline reference index$',title) or title == 'Open reference packet':
                title = clean(entry['title'])
            # Catalog-level literature titles retain the author.
            if 72 <= int(entry['id'][4:]) <= 111: title = clean(entry['title'])
            names[title].append(f)
        for title, variants in names.items():
            # Collapse alternate formats; distinguish separate manuals with identical metadata titles.
            pdfs = [f for f in variants if f['format'] == 'pdf']
            chapter_books = {'LIB-012','LIB-013','LIB-014','LIB-015','LIB-016','LIB-026','LIB-046'}
            if len(pdfs) > 1 and entry['id'] in chapter_books:
                records.append(dict(id=entry['id'],category=group(entry['id']),title=title,
                    description=f'Book supplied in {len(pdfs)} PDF parts',paths=[f['path'] for f in variants]))
            elif len(pdfs) > 1:
                for f in pdfs:
                    subtitle = Path(f['path']).stem
                    if entry['id'] == 'LIB-059':
                        subtitle = {'DC':'Volume I DC','AC':'Volume II AC','SEMI':'Volume III Semiconductors',
                            'DIGI':'Volume IV Digital','REF':'Volume V Reference','EXP':'Volume VI Experiments'}[subtitle]
                    elif entry['id'] == 'LIB-025':
                        subtitle = re.sub(r'^who-tn-(\d+)-',r'Technical note \1: ',subtitle).replace('-',' ')
                    records.append(dict(id=entry['id'], category=group(entry['id']),
                        title=title, description=subtitle, paths=[f['path']]))
                rest = [f for f in variants if f not in pdfs]
                if rest:
                    records.append(dict(id=entry['id'], category=group(entry['id']), title=title,
                        description='Other formats / reference packet', paths=[f['path'] for f in rest]))
            else:
                records.append(dict(id=entry['id'], category=group(entry['id']), title=title,
                    description='', paths=[f['path'] for f in variants]))
            covered.update(f['path'] for f in variants)
    # A selected PDF/ebook must never disappear merely because it lacks a launcher entry.
    for path in sorted(selected-covered):
        if Path(path).suffix.lower() not in ('.pdf','.epub','.djvu'): continue
        item = metadata.get(path)
        if not item: raise ValueError('Selected manual lacks title metadata: '+path)
        records.append(dict(id=item['catalog_id'], category=group(item['catalog_id']),
            title=clean(item['title']), description=Path(path).name, paths=[path]))
    order = ['Knowledge and maps','Survival and community','First aid and health','Water and sanitation',
        'Growing food and animal care','Foraging and food storage','Shelter and practical crafts',
        'Energy and fuel','Equipment and workshop','Radio and communication','Education and rebuilding','Classic literature','Additional library files']
    return sorted(records, key=lambda r: (order.index(r['category']), r['id'], r['title'], r['description']))


CHAINS = {
    'hotkey':['Hold Select on the gamepad','While holding, press Start','Return to EmulationStation'],
    'shutdown':['Close Library or exit game','Start > Quit > Shutdown System','Wait for shutdown and SD activity to stop','Disconnect power'],
    'wall':['Wall outlet','5V USB charger','Supplied cord','Pi micro-USB'],
    'bank':['USB power bank','Supplied cord','Pi micro-USB'],
    'vehicle':['Vehicle socket','5V USB car adapter','Supplied cord','Pi micro-USB'],
    'battery':['Vehicle battery','Fused 5V converter','Supplied cord','Pi micro-USB'],
    'solar':['Regulated USB panel','Charge power bank','Supplied cord','Pi micro-USB'],
    'solar-battery':['Solar panel','Charge controller','Matched battery','Fused 5V USB adapter','Pi via supplied cord'],
    'aa':['Specified AA cells','Regulated 5V USB pack','Supplied cord','Pi micro-USB'],
    'generator':['Outdoor generator','USB wall charger','Supplied cord','Pi micro-USB'],
    'crank':['USB crank charger','Charge power bank','Supplied cord','Pi micro-USB'],
    'usb':['Adequate 5V USB port','Supplied cord','Pi micro-USB'],
    'ports':['5V USB supply > micro-USB','Screen < HDMI or RCA video','Gamepad > USB port','SD card > underside slot','Screen > separate power'],
}


def pictogram(label):
    """Original monochrome equipment illustrations, not wiring schematics."""
    g=Group(); text=label.lower()
    def box(x,y,w,h): g.add(Rect(x,y,w,h,strokeWidth=.8,fillColor=None))
    def line(x,y,xx,yy): g.add(Line(x,y,xx,yy,strokeWidth=.8))
    if 'wait for' in text:
        g.add(Circle(17,18,13,fillColor=None,strokeWidth=.8));line(17,18,17,27);line(17,18,24,14)
    elif 'disconnect' in text:
        box(2,10,10,12);box(22,10,10,12);line(0,16,2,16);line(32,16,34,16)
        line(12,14,16,14);line(12,18,16,18)
    elif 'sd card' in text:
        g.add(Polygon([7,2,27,2,27,30,14,30,7,23],fillColor=None,strokeWidth=.8))
        for x in (15,18,21,24):box(x,24,1,4)
        g.add(String(17,12,'SD',fontSize=7,textAnchor='middle'))
    elif 'return to' in text or 'shutdown' in text or 'close library' in text:
        box(1,9,31,22);line(17,9,17,3);line(9,3,25,3)
        if 'shutdown' in text:
            g.add(Circle(17,20,6,fillColor=None));line(17,20,17,28)
        else:
            line(9,19,25,19);line(9,19,14,24);line(9,19,14,14)
    elif 'select' in text or 'press start' in text or 'gamepad' in text:
        g.add(Polygon([2,5,5,25,28,25,32,5,25,4,21,10,12,10,8,4],fillColor=None,strokeWidth=.8))
        line(7,19,15,19);line(11,15,11,23)
        for x,y in ((24,19),(28,15)):g.add(Circle(x,y,1.5,fillColor=None))
        line(16,16,20,16)
    elif 'panel' in text or 'solar' in text:
        box(2,7,28,20)
        for x in (9,16,23): line(x,7,x,27)
        for y in (14,21): line(2,y,30,y)
        line(16,7,16,2);line(8,2,24,2)
    elif 'vehicle socket' in text:
        g.add(Polygon([1,8,1,17,7,17,11,25,23,25,28,17,33,15,33,8],fillColor=None,strokeWidth=.8))
        for x in (8,26):g.add(Circle(x,8,4,fillColor=None,strokeWidth=.8))
        line(12,23,12,17);line(12,17,24,17)
    elif 'pi ' in text:
        box(2,3,28,25);box(25,6,8,10);box(25,19,8,6);box(10,0,9,5)
        box(10,12,10,10)
        for x in (5,9,13,17,21):g.add(Circle(x,26,.7))
    elif 'generator' in text or 'crank' in text:
        box(1,4,31,24);box(5,8,22,15)
        g.add(Circle(12,15,5,fillColor=None));box(23,14,3,4)
        line(5,28,9,32);line(9,32,24,32);line(24,32,28,28)
        if 'crank' in text:line(12,15,17,23);line(17,23,25,23)
    elif 'screen' in text or 'computer' in text or 'television' in text:
        box(1,10,31,20);box(4,13,25,14);line(17,10,17,4);line(8,4,26,4)
    elif 'cells' in text:
        for x in (3,13,23):box(x,4,7,23);box(x+2,27,3,3)
    elif 'battery' in text or 'bank' in text:
        box(4,4,25,25);box(11,29,10,3)
        line(9,21,15,21);line(12,18,12,24);line(21,21,26,21)
        for x in (11,16,21):g.add(Circle(x,10,.8))
    elif 'cord' in text:
        box(2,19,10,10);box(4,29,6,3);line(7,19,7,8);line(7,8,25,8)
        line(25,8,25,15);box(21,15,8,6)
    elif 'wall outlet' in text:
        box(5,2,23,31)
        for y in (10,24):
            g.add(Circle(16,y,6,fillColor=None));line(13,y,13,y+3);line(19,y,19,y+3)
    else:
        # Regulated adapters/controllers: distinct input, enclosure and USB output.
        box(6,7,22,20);line(0,17,6,17);line(28,17,34,17)
        box(12,10,10,5);g.add(String(17,20,'5V' if '5v' in text else 'USB',fontSize=5,textAnchor='middle'))
    return g


def diagram(kind):
    labels = CHAINS[kind]
    width, step = W-12*mm, 43
    height = len(labels)*step+5
    d = Drawing(width, height)
    for i, label in enumerate(labels):
        y = height-36-i*step
        symbol=pictogram(label);symbol.translate(2,y);d.add(symbol)
        lines=simpleSplit(label,'Helvetica',7.4,width-43)
        for j,text in enumerate(lines):
            d.add(String(42,y+21-j*9,text,fontName='Helvetica',fontSize=7.4))
        if i < len(labels)-1 and kind != 'ports':
            d.add(Line(18,y-1,18,y-7,strokeWidth=.7))
            d.add(Polygon([15,y-5,21,y-5,18,y-9],fillColor=None,strokeWidth=.7))
    return d


STYLES = {
    'p': ParagraphStyle('body',fontName='Helvetica',fontSize=8.5,leading=11,spaceAfter=6,allowWidows=0,allowOrphans=0),
    'h1': ParagraphStyle('section',fontName='Helvetica-Bold',fontSize=12.5,leading=15,spaceAfter=10,keepWithNext=True),
    'h2': ParagraphStyle('subhead',fontName='Helvetica-Bold',fontSize=9.3,leading=11.5,spaceBefore=7,spaceAfter=5,keepWithNext=True),
    'index': ParagraphStyle('index',fontName='Helvetica',fontSize=8,leading=10.2,spaceAfter=6),
}


def punch_position(page_number):
    # Opposite faces of the same leaf mirror about the closed booklet's spine.
    return (PUNCH_INSET if page_number % 2 else W-PUNCH_INSET, H-PUNCH_INSET)


def draw_punch_guide(c, page_number, label=False):
    x, y = punch_position(page_number)
    c.saveState()
    c.setStrokeColorRGB(.45,.45,.45)
    c.setLineWidth(.35)
    c.circle(x,y,PUNCH_DIAMETER/2,stroke=1,fill=0)
    c.line(x-1.5,y,x+1.5,y);c.line(x,y-1.5,x,y+1.5)
    if label:
        c.setFillColorRGB(.3,.3,.3)
        c.setFont('Helvetica',5.5)
        c.drawString(14*mm,y-2,'PUNCH 6 mm')
    c.restoreState()


class Book(BaseDocTemplate):
    def __init__(self, filename, proof):
        super().__init__(filename,pagesize=(W,H),leftMargin=6*mm,rightMargin=6*mm,
            topMargin=TOP_CLEARANCE,bottomMargin=8*mm,title='apocalyPI operating instructions and resource index',author='apocalyPI')
        self.proof = proof
        self.addPageTemplates(PageTemplate(id='pocket',frames=[Frame(6*mm,8*mm,W-12*mm,H-TOP_CLEARANCE-8*mm,
            leftPadding=0,rightPadding=0,topPadding=0,bottomPadding=0)],onPage=self.decorate))

    def decorate(self,c,doc):
        if doc.page == 1:
            # Fit the unmodified artwork below the reserved attachment strip.
            c.drawImage(str(SOURCE/'cover.jpeg'),0,0,width=W,height=H-TOP_CLEARANCE,preserveAspectRatio=True,anchor='c')
            draw_punch_guide(c,doc.page,label=True)
            return
        draw_punch_guide(c,doc.page)
        c.setFont('Helvetica',6)
        c.drawString(6*mm,H-14*mm,'apocalyPI' + (' | STAGING PROOF' if self.proof else ''))
        c.drawRightString(W-6*mm,4*mm,str(doc.page))

    def afterFlowable(self,flowable):
        if isinstance(flowable,Paragraph) and flowable.style.name == 'section':
            self.notify('TOCEntry',(0,flowable.getPlainText(),self.page))


def reading_order(path, records, proof, release_id):
    doc = Book(str(path),proof)
    toc_title = ParagraphStyle('toc-title',parent=STYLES['h1'])
    story = [Spacer(1,1),PageBreak(),Paragraph('Table of contents',toc_title)]
    if proof:
        story.append(Paragraph('Staging proof. Hardware and final installed contents have not been verified. Do not distribute as a released device manual.',STYLES['p']))
    story.append(Paragraph('Edition: '+escape(release_id or 'development')+'. Keep this booklet with the computer and accessories.',STYLES['p']))
    toc = TableOfContents()
    toc.levelStyles = [ParagraphStyle('toc',fontName='Helvetica',fontSize=8,leading=10,spaceBefore=1,rightIndent=12)]
    story.append(toc)
    tree = ET.fromstring((SOURCE/'master.html').read_text(encoding='utf-8').replace('<!DOCTYPE html>',''))
    for node in tree.find('body'):
        if node.tag == 'toc': continue
        if node.tag == 'h1': story.append(PageBreak())
        if node.tag in ('h1','h2','p'):
            story.append(Paragraph(escape(node.text or ''),STYLES[node.tag]))
        elif node.tag == 'diagram':
            story.append(diagram(node.attrib['kind']))
            story.append(Spacer(1,6))
        elif node.tag == 'index':
            last = None
            for record in records:
                heading = None
                if record['category'] != last:
                    heading = Paragraph(escape(record['category']),STYLES['h2'])
                    last = record['category']
                label = f"<b>{record['id']}</b> {escape(record['title'])}"
                if record['description'] and record['description'] != record['title']:
                    label += '<br/><font size="7">'+escape(record['description'])+'</font>'
                story.append(KeepTogether(([heading] if heading else []) + [Paragraph(label,STYLES['index'])]))
    doc.multiBuild(story)


def pairs(n, piece, back=False):
    return (2*piece+1,n-2*piece-2) if back else (n-2*piece-1,2*piece)


def admin_page(n, unpadded, proof, release_id):
    buf=io.BytesIO(); c=canvas.Canvas(buf,pagesize=LETTER)
    c.setTitle('apocalyPI duplex booklet')
    y=748
    def para(text,bold=False):
        nonlocal y
        p=Paragraph(escape(text),ParagraphStyle('admin',fontName='Helvetica-Bold' if bold else 'Helvetica',fontSize=10,leading=13))
        _,h=p.wrap(516,700)
        if y-h<85: raise ValueError('Administrative instructions overflow')
        p.drawOn(c,48,y-h); y-=h+9
    para('apocalyPI printing and assembly',True)
    para('ADMINISTRATIVE PAGE - EXCLUDE FROM BOOKLET PRINTING',True)
    para(f"Edition {release_id or 'development'} | {'STAGING PROOF' if proof else 'release candidate'} | {unpadded} content pages, {n-unpadded} blank padding pages.")
    para(f'Print PDF pages 2-{1+n//4} ONLY: {n//8} US Letter sheets, four booklet pages per side, eight per sheet.')
    para('US Letter portrait; actual size (100%); duplex; flip on long edge. Disable Fit, booklet mode and multiple pages per sheet. Print this administrative page separately if needed; excluding it keeps front/back pairs aligned.')
    para('Test the first front/back pair. Each spread must measure 130 x 105 mm, folding to 65 x 105 mm. Check front/back crop marks align. A printed-side scale reference also appears outside the trims.')
    para('Cut around the solid rectangular outlines to make two 130 x 105 mm spreads per sheet. Do not cut the center fold. Fold each piece at the center tick marks, outside face outward. Nest pieces by number, piece 01 outermost. Check page sequence, then saddle staple twice through the fold (or sew). Use care with cutting tools.')
    para('Attachment hole: after trimming, folding and binding, close the booklet with the front cover facing you. Punch a 6 mm hole at its upper-left guide, centered 8 mm from the top and spine edges. Back-side guides are mirrored so one hole aligns through all leaves. Keep the upper staple at least 20 mm below the top. If the stack exceeds your punch capacity, align and punch smaller groups using the printed guides; reinforce the finished hole as needed.')
    para('Attach the booklet to an existing external pouch loop or tab. Punch the paper booklet only. Never puncture the Faraday pouch, sew through its shielding or trap a cord in its seal; its shielding must remain intact and fully closed.')
    para('Outstanding editorial and technical verification',True)
    tasks = (SOURCE/'checklist.txt').read_text(encoding='utf-8').strip()
    if proof:
        for line in tasks.splitlines():
            if line.strip(): para(line)
    else:
        para('Required verification flags passed; recheck printer alignment and assembly for this print run. Retain the release verification record and synchronized catalog digest.')
    c.line(48,55,48+50*mm,55)
    for x in (48,48+50*mm): c.line(x,51,x,59)
    c.setFont('Helvetica',9);c.drawString(48,40,'50 mm scale check')
    c.save(); return buf.getvalue()


def impose(src,dst,proof,release_id):
    source=PdfReader(src); n=(len(source.pages)+7)//8*8
    out=PdfWriter()
    out.add_page(PdfReader(io.BytesIO(admin_page(n,len(source.pages),proof,release_id))).pages[0])
    x=(LETTER[0]-2*W)/2; gap=33; top=(LETTER[1]-2*H-gap)/2
    mapping=[]
    for sheet in range(n//8):
        for back in (False,True):
            page=out.add_blank_page(*LETTER)
            marks=io.BytesIO(); c=canvas.Canvas(marks,pagesize=LETTER)
            for row in range(2):
                piece=2*sheet+row
                y=LETTER[1]-(top+row*(H+gap))-H
                pair=pairs(n,piece,back)
                mapping.append(dict(pdf_page=len(out.pages),piece=piece+1,back=back,booklet_pages=[p+1 for p in pair]))
                for col,index in enumerate(pair):
                    if index<len(source.pages):
                        page.merge_transformed_page(source.pages[index],Transformation().translate(x+col*W,y),expand=False)
                    else:
                        c.saveState();c.translate(x+col*W,y)
                        draw_punch_guide(c,index+1)
                        c.restoreState()
                for xx in (x,x+2*W):
                    for yy in (y,y+H):
                        dx=-1 if xx==x else 1; dy=-1 if yy==y else 1
                        c.line(xx+dx*2,yy,xx+dx*10,yy)
                        c.line(xx,yy+dy*2,xx,yy+dy*10)
                # A continuous perimeter is easier to follow with hand scissors.
                # The shared center is a fold, never a cut line.
                c.setLineWidth(0.45)
                c.rect(x,y,2*W,H,stroke=1,fill=0)
                for yy,dy in ((y,-1),(y+H,1)): c.line(x+W,yy+dy*2,x+W,yy+dy*9)
                c.setFont('Helvetica',8)
                c.drawString(x,y+H+12,f"Piece {piece+1:02} | {'inside' if back else 'outside'} | pages {pair[0]+1}, {pair[1]+1}")
            c.setFont('Helvetica',7); c.line(48,30,48+50*mm,30)
            for xx in (48,48+50*mm): c.line(xx,27,xx,33)
            c.drawString(48,18,'50 mm at actual size (100%)')
            c.save();page.merge_page(PdfReader(marks).pages[0])
    out.root_object[NameObject('/ViewerPreferences')]=DictionaryObject({
        NameObject('/Duplex'):NameObject('/DuplexFlipLongEdge'),
        NameObject('/PrintScaling'):NameObject('/None'),
        NameObject('/PickTrayByPDFSize'):BooleanObject(True)})
    with dst.open('wb') as stream: out.write(stream)
    return n,mapping


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,default=ROOT/'output/pdf')
    p.add_argument('--release',action='store_true')
    p.add_argument('--release-id')
    p.add_argument('--installed-root',type=Path,help='Mounted target root, with library partition also mounted')
    p.add_argument('--verification',type=Path)
    a=p.parse_args()
    catalog_path=ROOT/'image/overlay/opt/apocalypi/catalog.json'
    catalog=json.loads(catalog_path.read_text(encoding='utf-8'))
    plan=json.loads((ROOT/'content/metadata/image-content-plan.json').read_text(encoding='utf-8'))
    manifest=json.loads((ROOT/'content/metadata/manifest.json').read_text(encoding='utf-8'))
    if plan['missing'] or plan['blocked_links']: raise SystemExit('Resolve missing/blocked content first')
    if a.release:
        if not all((a.release_id,a.installed_root,a.verification)):
            raise SystemExit('--release requires --release-id, --installed-root and --verification')
        v=json.loads(a.verification.read_text(encoding='utf-8'))
        if v.get('release_id') != a.release_id or v.get('catalog_sha256') != digest(catalog_path):
            raise SystemExit('Verification does not match release/catalog')
        for key,path in [('master_sha256',SOURCE/'master.html'),('profile_sha256',ROOT/'image/profiles/pi1b.json'),
                         ('plan_sha256',ROOT/'content/metadata/image-content-plan.json'),('titles_sha256',SOURCE/'titles.json')]:
            if v.get(key) != digest(path): raise SystemExit('Verification is stale: '+key)
        if any(v.get(k) is not True for k in CHECKS): raise SystemExit('Required verification tasks remain incomplete')
        installed=a.installed_root/'opt/apocalypi'
        if digest(installed/'catalog.json') != digest(catalog_path): raise SystemExit('Installed catalog differs')
        expected={f['destination'] for f in plan['files'] if f['destination'].startswith('content/')}
        actual={f.relative_to(installed).as_posix() for f in (installed/'content').rglob('*') if f.is_file()
                and not f.relative_to(installed/'content').as_posix().startswith(('roms/','lost+found/'))}
        if actual != expected:
            raise SystemExit('Installed content tree differs from selection: '+str(sorted(actual^expected)[:20]))
        for f in plan['files']:
            dest=installed/f['destination']
            if not dest.is_file() or digest(dest) != digest(ROOT/f['source']):
                raise SystemExit('Installed payload differs: '+f['destination'])
    records=index_records(catalog,plan,manifest)
    a.output.mkdir(parents=True,exist_ok=True)
    reading=a.output/'apocalypi-booklet-reading.pdf'
    printing=a.output/'apocalypi-booklet-print-letter.pdf'
    reading_order(reading,records,not a.release,a.release_id)
    n,mapping=impose(reading,printing,not a.release,a.release_id)
    report=dict(status='release' if a.release else 'staging-proof',release_id=a.release_id,
        finished_mm=[65,105],reading_pages=len(PdfReader(reading).pages),padded_pages=n,
        physical_sheets=n//8,print_range=f'2-{1+n//4}',
        attachment_hole=dict(diameter_mm=6,inset_top_mm=8,inset_spine_mm=8,
            front_corner='upper-left',verso_corner='upper-right',top_clearance_mm=17),
        cover_sha256=digest(SOURCE/'cover.jpeg'),master_sha256=digest(SOURCE/'master.html'),
        profile_sha256=digest(ROOT/'image/profiles/pi1b.json'),titles_sha256=digest(SOURCE/'titles.json'),
        generator_sha256=digest(Path(__file__)),checklist_sha256=digest(SOURCE/'checklist.txt'),
        catalog_sha256=digest(catalog_path),plan_sha256=digest(ROOT/'content/metadata/image-content-plan.json'),
        index_records=records,imposition=mapping)
    (a.output/'apocalypi-booklet-build.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k not in ('index_records','imposition')},indent=2))


if __name__=='__main__': main()
