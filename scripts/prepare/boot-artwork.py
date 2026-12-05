#!/usr/bin/env python3
"""Outline the supplied SVG's monospace text for EmulationStation's NanoSVG.

Requires fontTools. Preserve boot-source.svg as the original editable artwork.
"""
import argparse
from pathlib import Path
import xml.etree.ElementTree as ET
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen

ROOT = Path(__file__).resolve().parents[2]
NS = 'http://www.w3.org/2000/svg'
ET.register_namespace('', NS)


def outline(source, destination, regular, bold):
    fonts = [TTFont(regular), TTFont(bold)]
    tree = ET.parse(source)
    root = tree.getroot()
    root.set('width', '640'); root.set('height', '360')
    for parent in list(root.iter()):
        for node in list(parent):
            if node.tag != '{'+NS+'}text':
                continue
            font = fonts[node.get('font-weight') == 'bold']
            glyphs = font.getGlyphSet(); cmap = font.getBestCmap()
            scale = float(node.get('font-size', '11')) / font['head'].unitsPerEm
            spacing = float(node.get('letter-spacing', '0'))
            text = ''.join(node.itertext())
            advances = [font['hmtx'][cmap[ord(c)]][0]*scale for c in text]
            width = sum(advances) + spacing*max(0,len(text)-1)
            x, y = float(node.get('x',0)), float(node.get('y',0))
            x -= width * {'middle': .5, 'end': 1}.get(node.get('text-anchor'), 0)
            group = ET.Element('{'+NS+'}g')
            for name in ('fill','opacity','transform'):
                if name in node.attrib: group.set(name,node.attrib[name])
            for char, advance in zip(text, advances):
                pen = SVGPathPen(glyphs)
                glyphs[cmap[ord(char)]].draw(TransformPen(pen,(scale,0,0,-scale,x,y)))
                if pen.getCommands():
                    ET.SubElement(group,'{'+NS+'}path',d=pen.getCommands())
                x += advance+spacing
            index = list(parent).index(node)
            parent.remove(node); parent.insert(index,group)
    tree.write(destination,encoding='utf-8',xml_declaration=True)


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--font-dir',type=Path,default=Path('/usr/share/fonts/truetype/dejavu'))
    args=parser.parse_args()
    art=ROOT/'image/overlay/usr/share/apocalypi'
    outline(art/'boot-source.svg',art/'boot.svg',args.font_dir/'DejaVuSansMono.ttf',args.font_dir/'DejaVuSansMono-Bold.ttf')
