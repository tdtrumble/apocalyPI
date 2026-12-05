#!/usr/bin/env python3
"""Stage the 2026-11-29 library update on the authorized development Pi.

Content is installed before the catalog; uses the existing development-card
installer, checksums and backups. Does not remove previous map payloads.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shlex
import subprocess
import sys
import tarfile

ROOT=Path(__file__).resolve().parents[2]


def run(*command):
    subprocess.run(list(map(str,command)),check=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host',required=True, help='SSH destination in user@host form')
    args=parser.parse_args()
    destination='/home/pi/apocalypi-emulator-build/library-improvements-20261129'
    work=ROOT/'build/library-improvements-deploy';work.mkdir(parents=True,exist_ok=True)
    pages=json.loads((ROOT/'content/metadata/pdf-reader-pages.json').read_text())
    paths={p.relative_to(ROOT).as_posix() for p in (ROOT/'content/library/maps/topographic/LIB-004-atlas').rglob('*') if p.is_file()}
    paths.update(i[key] for i in pages for key in ('source','cache'))
    paths.update('content/metadata/'+name for name in ('manifest.json','image-content-plan.json','acquisition-status.json','pdf-reader-pages.json','topographic-atlas.json'))
    paths.update(('content/library/index.html','content/library/desktop.html'))
    archive=work/'content.tar';receipt=[]
    with tarfile.open(archive,'w') as tar:
        for relative in sorted(paths):
            path=ROOT/relative
            tar.add(path,arcname=relative,recursive=False)
            with path.open('rb') as stream:
                digest=hashlib.file_digest(stream,'sha256').hexdigest()
            receipt.append(dict(path=relative,bytes=path.stat().st_size,sha256=digest))
    (work/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
    with archive.open('rb') as stream:
        digest=hashlib.file_digest(stream,'sha256').hexdigest()
    print(f'Staging {len(paths)} content files, {archive.stat().st_size:,} archive bytes; SHA256 {digest}',flush=True)
    run('ssh',args.host,'test -f /etc/apocalypi-development-card && mkdir -p '+shlex.quote(destination))
    uploads=[archive,work/'receipt.json',ROOT/'scripts/dev/install-library-feedback.py',ROOT/'scripts/verify/library-navigation-topo-pdf.py',ROOT/'catalog/navigation.json',ROOT/'output/pdf/apocalypi-booklet-reading.pdf',ROOT/'output/pdf/apocalypi-booklet-print-letter.pdf']
    run('scp',*uploads,args.host+':'+destination+'/')
    run('ssh',args.host,shlex.join(['sudo','-n','python3',destination+'/install-library-feedback.py',destination+'/content.tar','--sha256',digest]))
    run(sys.executable,ROOT/'scripts/dev/push_to_pi.py','--host',args.host,'--scope','launcher','--restart','library')
    print('Content and launcher deployed. Staging directory: '+destination,flush=True)


if __name__=='__main__':
    main()
