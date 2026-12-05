#!/usr/bin/env python3
"""Render every booklet page with Poppler and create numbered contact sheets."""
from pathlib import Path
import shutil
import subprocess
from PIL import Image, ImageDraw, ImageOps

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'tmp/pdfs/booklet-qa'


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    if not shutil.which('pdftoppm'): raise SystemExit('Install Poppler and add pdftoppm to PATH')
    for kind,filename in [('reading','apocalypi-booklet-reading.pdf'),('printing','apocalypi-booklet-print-letter.pdf')]:
        folder=OUT/kind;folder.mkdir(exist_ok=True)
        # Remove only this script's obsolete intermediate images after pagination changes.
        for path in list(folder.glob('page-*.png'))+list(folder.glob('contact-*.png')): path.unlink()
        subprocess.run(['pdftoppm','-r','110','-png',str(ROOT/'output/pdf'/filename),str(folder/'page')],check=True)
        pages=sorted(folder.glob('page-*.png'),key=lambda p:int(p.stem.split('-')[-1]))
        width,height=(320,530) if kind=='reading' else (320,435)
        for start in range(0,len(pages),12):
            sheet=Image.new('RGB',(width*4,height*3),'#ddd')
            draw=ImageDraw.Draw(sheet)
            for offset,path in enumerate(pages[start:start+12]):
                with Image.open(path) as im:
                    im=ImageOps.contain(im,(width-12,height-26))
                    x=(offset%4)*width+(width-im.width)//2;y=(offset//4)*height+22
                    sheet.paste(im,(x,y));draw.text(((offset%4)*width+8,y-17),f'Page {start+offset+1}',fill='black')
            sheet.save(folder/f'contact-{start//12+1:02}.png')
        print(kind,len(pages),'rendered pages',folder)


if __name__=='__main__': main()
