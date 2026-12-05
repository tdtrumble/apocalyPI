"""Prepare a lossless, reading-order PDF from the user's DjVu decode.

Run ddjvu -format=pdf on the original first. This script consumes that full
resolution decode; no OCR or image generation is used to reconstruct pages.
"""
from pathlib import Path
from pypdf import PdfReader
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
import pypdfium2 as pdfium
from PIL import Image, ImageOps, ImageDraw
import json, hashlib, shutil, subprocess

ROOT=Path(__file__).resolve().parents[1]
BOOK=ROOT/'content/source/books/LIB-040'
QA=ROOT/'tmp/pdfs/djvu-qa'
QA.mkdir(parents=True, exist_ok=True)
original=next((ROOT/'tmp/import').glob('*.djvu'))
native=ROOT/'tmp/pdfs/foragers-native-decode.pdf'
final=BOOK/'the-foragers-harvest-djvu-converted.pdf'
if not native.exists():
    tool=ROOT/'tmp/djvu-tools/extracted/ddjvu.exe'
    subprocess.run([str(tool),'-format=pdf',str(original),str(native)],check=True)
reader=PdfReader(native)
assert len(reader.pages)==368
# Source 361-367 are title/copyright/dedication/blank/acknowledgments/contents.
# Source 1-360 are the numbered body; source 368 is a closing publisher page.
order=list(range(360,367))+list(range(360))+[367]
c=canvas.Canvas(str(final),pageCompression=1)
c.setTitle("The Forager's Harvest - user-supplied DjVu conversion")
c.setAuthor('Samuel Thayer')
for out_idx,src_idx in enumerate(order):
    p=reader.pages[src_idx]
    images=list(p.images)
    assert len(images)==1, (src_idx,len(images))
    im=images[0].image
    w,h=float(p.mediabox.width),float(p.mediabox.height)
    c.setPageSize((w,h))
    # ReportLab Flate-encodes the decoded image without JPEG recompression.
    c.drawImage(ImageReader(im),0,0,width=w,height=h)
    c.showPage()
    if (out_idx+1)%50==0: print('Prepared',out_idx+1,flush=True)
c.save()
doc=pdfium.PdfDocument(final)
assert len(doc)==368
samples=[0,6,7,36,61,106,156,206,256,306,366,367]
thumbs=[]
for i in range(len(doc)):
    page=doc[i]
    bmp=page.render(scale=.4)
    im=bmp.to_pil().copy()
    if i in samples:
        im.save(QA/f'page-{i+1:03}.png')
        thumbs.append((i,im))
    bmp.close(); page.close()
contact=Image.new('RGB',(1200,430*((len(thumbs)+3)//4)),'#ddd')
d=ImageDraw.Draw(contact)
for k,(i,im) in enumerate(thumbs):
    contact.paste(ImageOps.contain(im,(290,400)),((k%4)*300,(k//4)*430+25))
    d.text(((k%4)*300+10,(k//4)*430+5),f'PDF page {i+1}',fill='black')
contact.save(QA/'contact.png')
source_copy=BOOK/'the-foragers-harvest-user-source.djvu'
shutil.copyfile(original,source_copy)
report={
    'source':str(original.relative_to(ROOT)),
    'source_sha256':hashlib.sha256(original.read_bytes()).hexdigest(),
    'source_bytes':original.stat().st_size,
    'source_pages':368,'decoded_pages':368,'pdf_rendered_pages':368,
    'output':str(final.relative_to(ROOT)),
    'output_bytes':final.stat().st_size,
    'output_sha256':hashlib.sha256(final.read_bytes()).hexdigest(),
    'page_order_source_1_based':[x+1 for x in order],
    'image_processing':'Full source pixel dimensions; lossless Flate image encoding; no downsampling or JPEG recompression. Image-only PDF; DjVu OCR text retained separately.',
    'review':'Sampled text, grayscale and color photographs, title and copyright visually checked. All 368 PDF pages rendered. Cannot certify every original illustration or publisher completeness without an authoritative reference copy. No cover image was identified among the DjVu front matter.',
    'qa_contact_sheet':str((QA/'contact.png').relative_to(ROOT)),
    'original_retained':True,
}
(ROOT/'content/metadata/foragers-djvu-conversion.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
shutil.copyfile(ROOT/'tmp/djvu-tools/book-text.txt',BOOK/'the-foragers-harvest-djvu-ocr.txt')
print(json.dumps({k:v for k,v in report.items() if k not in ['page_order_source_1_based']},indent=2))
