#!/usr/bin/env python3
"""Read-only verification of the staged library update on the development Pi."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('receipt',type=Path)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    base=Path('/opt/apocalypi')
    records=json.loads(args.receipt.read_text())
    failures=[]
    for index,record in enumerate(records,1):
        path=(base/record['path']).resolve()
        if not path.is_relative_to(base/'content') or not path.is_file():
            failures.append(record['path']+': missing or unsafe');continue
        with path.open('rb') as stream:
            digest=hashlib.sha256()
            for chunk in iter(lambda:stream.read(1024*1024),b''):
                digest.update(chunk)
        if digest.hexdigest()!=record['sha256'] or path.stat().st_size!=record['bytes']:
            failures.append(record['path']+': checksum/size mismatch')
        if index%100==0:
            print(f'Verified {index}/{len(records)} installed files',flush=True)
    entries=json.loads((base/'catalog.json').read_text())['entries']
    companions=0
    for entry in entries:
        for file in entry['files']:
            if file.get('reader_cache'):
                source=base/file['path'];record=file['reader_cache'];companions+=1
                if (not (base/record['path']).is_file() or source.stat().st_size!=record['source_bytes']
                        or int(source.stat().st_mtime)!=record['source_mtime']):
                    failures.append(file['path']+': companion fingerprint mismatch')
    options=subprocess.check_output(['findmnt','-no','OPTIONS',str(base/'content')],text=True).strip()
    if 'ro' not in options.split(','):
        failures.append('Library did not return to read-only')
    result=dict(installed_files=len(records),prepared_pdf_companions=companions,library_mount=options,
        failures=failures)
    args.output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result),flush=True)
    if failures:raise SystemExit(1)


if __name__=='__main__':main()
