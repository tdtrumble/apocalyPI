#!/usr/bin/env python3
"""Interactive apocalyPI source-to-image builder. Run on Ubuntu 24.04/WSL2.

python3 build-image.py --plan --pi pi1 --sd-card-gb 64 --size-gb 52
sudo python3 build-image.py
"""
import argparse
from datetime import datetime
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import urllib.request

ROOT = Path(__file__).resolve().parent
GB = 1_000_000_000
HARDWARE = json.loads((ROOT/'image/hardware.json').read_text())


def positive_gb(value):
    value = float(value)
    if not math.isfinite(value) or value <= 0:
        raise argparse.ArgumentTypeError('Capacity must be a finite positive decimal GB value')
    return value


def image_size(card_gb, image_gb=None):
    card = int(card_gb*GB)
    # Leave 64 MB for card-size variation; image partitions consume this whole file.
    size = int(image_gb*GB) if image_gb is not None else (card-64_000_000)//1_048_576*1_048_576
    if size <= 0 or size > card:
        raise ValueError('Image must be positive and no larger than the available SD-card capacity')
    return size


def check_host_space(work, output, size, usage=shutil.disk_usage):
    scratch_need, output_need = 2*size+20*GB, size+GB
    if os.stat(work).st_dev == os.stat(output).st_dev:
        if usage(work).free < scratch_need+output_need:
            raise ValueError(f'Shared build/output filesystem needs {(scratch_need+output_need)/GB:.1f} GB free')
    elif usage(work).free < scratch_need or usage(output).free < output_need:
        raise ValueError(f'Need {scratch_need/GB:.1f} GB free on build storage and {output_need/GB:.1f} GB on output storage')


def module(name, relative):
    spec = importlib.util.spec_from_file_location(name, ROOT/relative)
    result = importlib.util.module_from_spec(spec); spec.loader.exec_module(result)
    return result


def capacity(payload, roms, size):
    # ext4 metadata allowance plus the runtime's required 1 GB free headroom.
    library = max(4*GB, int((payload+roms+GB)/.95)+1)
    parts = module('layout', 'scripts/build/storage-layout.py').layout(size, library=library)
    return library, parts


def ask(prompt, default):
    return input(f'{prompt} [{default}]: ').strip() or str(default)


def digest(path):
    with path.open('rb') as stream: return hashlib.file_digest(stream, 'sha256').hexdigest()


def run(*args, env=None):
    print('+', ' '.join(map(str,args)), flush=True)
    log_dir=ROOT/'build/logs';log_dir.mkdir(parents=True,exist_ok=True)
    run_id=Path((env or {}).get('APOCALYPI_WORK','build')).name
    with (log_dir/f'full-build-{run_id}.log').open('a',encoding='utf-8') as log:
        log.write('+ '+' '.join(map(str,args))+'\n');log.flush()
        process=subprocess.Popen(list(map(str,args)),cwd=ROOT,env=env,stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace')
        try:
            for line in process.stdout:
                print(line,end='',flush=True);log.write(line);log.flush()
            code=process.wait()
            if code: raise subprocess.CalledProcessError(code,args)
        finally:
            if process.poll() is None:
                process.terminate();process.wait()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan',action='store_true',help='Inspect contents and size without downloading or building')
    parser.add_argument('--size-gb',type=positive_gb,help='Optional image size in decimal GB')
    parser.add_argument('--sd-card-gb',type=positive_gb,help='Actual total capacity available for flashing, in decimal GB (card will be erased)')
    parser.add_argument('--pi',choices=[*HARDWARE, 'pi5'],help='Target generation: pi1 (also original Zero), pi2, pi3 (also Zero 2 W), pi4 (also 400), pi5')
    parser.add_argument('--jobs',type=int,default=2)
    parser.add_argument('--yes',action='store_true',help='Accept network downloads and build without interactive questions')
    parser.add_argument('--raw',action='store_true',help='Export .img instead of .img.xz')
    parser.add_argument('--timezone',default='UTC')
    args=parser.parse_args()
    if sys.version_info < (3,12): parser.error('Use Python 3.12+ (Ubuntu 24.04 recommended).')
    if args.jobs < 1: parser.error('--jobs must be positive')
    interactive = sys.stdin.isatty() and not args.yes
    if args.pi is None:
        if not interactive: parser.error('--pi is required for non-interactive runs')
        args.pi = ask('Pi generation (pi1/ pi2/ pi3/ pi4/ pi5; original Zero=pi1, Zero 2 W=pi3)', 'pi1')
    if args.pi not in HARDWARE:
        parser.error('This pinned Bullseye 32-bit image supports Pi 1-4 only. Pi 5/500 and newer require a newer OS and a separate validated build pipeline.')
    hardware = HARDWARE[args.pi]
    if args.sd_card_gb is None:
        if not interactive: parser.error('--sd-card-gb is required; use actual measured capacity, not the card label')
        try: args.sd_card_gb = positive_gb(ask('Actual SD-card capacity available for flashing in decimal GB (ALL existing card data will be erased)', ''))
        except (ValueError, argparse.ArgumentTypeError): parser.error('Enter a positive SD-card capacity or pass --sd-card-gb')
    try: size = image_size(args.sd_card_gb, args.size_gb)
    except ValueError as error: parser.error(str(error))
    print(f"Target: {hardware['label']}; default display {hardware['default_mode']}; display cap {hardware['max_mode']} (monitor-advertised modes only)")
    catalog_module=module('catalog_builder','scripts/prepare/launcher-catalog.py')
    print('Scanning library inputs and checking duplicate-file checksums...',flush=True)
    catalog,plan=catalog_module.make_catalog()
    if plan['blocked_links']: raise SystemExit('Blocked library dependencies: '+json.dumps(plan['blocked_links'],indent=2))
    roms=module('roms','scripts/prepare/roms.py').inventory()
    rom_bytes=sum(f['bytes'] for f in roms)
    # Reject known oversize selections before downloading missing originals.
    manifest=json.loads((ROOT/'content/metadata/manifest.json').read_text(encoding='utf-8'))['items']
    records={i.get('original_path'):i for i in manifest}
    estimated_bytes=plan['total_bytes']+sum(records.get(p,{}).get('bytes',0) for p in plan['missing'])
    try: capacity(estimated_bytes,rom_bytes,size)
    except ValueError as error:
        raise SystemExit(f'Library and ROMs do not fit the selected SD card/image: {error}. Reduce content or choose a larger card.')
    if plan['missing']:
        print('Missing selected inputs (place downloaded/prepared files at these exact paths):')
        for path in plan['missing']:
            print(path, records.get(path,{}).get('source_url','[local preparation required]'))
        if args.plan: raise SystemExit('Cannot build until missing selected inputs are supplied.')
        if not args.yes and ask('Download missing originals with recorded URLs and SHA256? yes/no','no') != 'yes':
            raise SystemExit('Add the listed inputs, then rerun. Existing files were retained.')
        for relative in plan['missing']:
            item=records.get(relative,{})
            if not item.get('sha256') or not item.get('source_url','').startswith('https://'):
                raise SystemExit(f'Prepare {relative} manually; no verified direct download is recorded.')
            dest=ROOT/relative
            if not dest.resolve().is_relative_to((ROOT/'content').resolve()): raise ValueError(relative)
            dest.parent.mkdir(parents=True,exist_ok=True)
            part=dest.with_name(dest.name+'.download-part')
            urllib.request.urlretrieve(item['source_url'],part)
            if digest(part)!=item['sha256']: raise SystemExit(f'Checksum mismatch: {part}; original retained')
            part.replace(dest)
        catalog,plan=catalog_module.make_catalog()
        if plan['missing'] or plan['blocked_links']: raise SystemExit('Content preparation still incomplete')
    print(f"Selected library: {plan['total_bytes']/GB:.3f} GB; ROMs: {rom_bytes/GB:.3f} GB")
    print('Check the ACTUAL capacity of the intended SD card in bytes. A nominal 64 GB label is not a capacity guarantee.')
    try: library,parts=capacity(plan['total_bytes'],rom_bytes,size)
    except ValueError as error:
        raise SystemExit(f'Contents do not fit this image size: {error}. Choose a larger --size-gb.')
    print(f'Image: {size:,} bytes; library reservation: {library/GB:.3f} GB; root: 8 GB; swap: 2 GB; writable data: {parts[-1]["size"]*512/GB:.3f} GB')
    print('The fit estimate includes 5% library filesystem overhead and 1 GB free headroom; measured free space is checked after staging.')
    if args.plan: return
    if sys.platform!='linux' or os.geteuid()!=0:
        raise SystemExit('Build on Ubuntu/WSL2: sudo python3 build-image.py (use --plan on Windows).')
    import fcntl
    (ROOT/'build/storage').mkdir(parents=True,exist_ok=True)
    lock=(ROOT/'build/storage/full-build.lock').open('w')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    required=('bash','node','rsync','sfdisk','losetup','mount','mkfs.vfat','mkfs.ext4',
              'mkswap','qemu-arm-static','xz','curl','readelf','unshare','ip','git','e2fsck','fsck.fat')
    missing=[c for c in required if not shutil.which(c)]
    if missing: raise SystemExit('Missing host tools: '+', '.join(missing)+'. See BUILDING.md for installation.')
    version=subprocess.check_output(['node','-p','process.versions.node'],text=True).strip()
    if tuple(map(int,version.split('.')[:2]))<(20,11): raise SystemExit('Install Node.js 20.11+ before building.')
    jobs=args.jobs
    compress=not args.raw
    if not args.yes:
        jobs=int(ask('Parallel compiler jobs',jobs))
        compress=ask('Compress finished image as .img.xz? yes/no','yes' if compress else 'no')=='yes'
        args.timezone=ask('Image time zone (IANA name)',args.timezone)
        if ask('Allow OS/software downloads and start compilation? yes/no','no')!='yes': return
    if jobs<1: raise SystemExit('Compiler jobs must be positive')
    zone=(Path('/usr/share/zoneinfo')/args.timezone).resolve()
    if not zone.is_relative_to(Path('/usr/share/zoneinfo')) or not zone.is_file():
        raise SystemExit('Unknown time zone')
    work=Path('/var/tmp/apocalypi-build')/datetime.now().strftime('%Y%m%d-%H%M%S')
    work.parent.mkdir(parents=True,exist_ok=True)
    output=ROOT/'output/images';output.mkdir(parents=True,exist_ok=True)
    try: check_host_space(work.parent, output, size)
    except ValueError as error: raise SystemExit(str(error))
    env=dict(os.environ,APOCALYPI_WORK=str(work),APOCALYPI_IMAGE_BYTES=str(size),
        APOCALYPI_LIBRARY_BYTES=str(library),APOCALYPI_COMPRESS='1' if compress else '0',
        APOCALYPI_BUILD_JOBS=str(jobs),APOCALYPI_IMAGE_NAME=f'apocalypi-{args.pi}-{work.name}-testing.img',
        APOCALYPI_PI=args.pi,APOCALYPI_SD_CARD_BYTES=str(int(args.sd_card_gb*GB)))
    env['APOCALYPI_TIMEZONE']=args.timezone
    (ROOT/'build/logs').mkdir(parents=True,exist_ok=True)
    # Complete all source preparation before formatting any image partitions.
    (ROOT/'downloads/os').mkdir(parents=True,exist_ok=True)
    run('bash','scripts/build/image-host-prepare.sh',env=env)
    profile=json.loads((ROOT/'image/profiles/pi1b.json').read_text())
    archive=ROOT/'downloads/os'/Path(profile['base_os']['download_url']).name
    if digest(archive)!=profile['base_os']['sha256']:
        raise SystemExit('Base OS differs from the pinned profile SHA256')
    run('node','scripts/collect/emulation-software.mjs',env=env)
    run(sys.executable,'scripts/prepare/launcher-catalog.py',env=env)
    run(sys.executable,'scripts/prepare/roms.py',env=env)
    try:
        run('bash','scripts/build/image-host-init.sh',env=env)
        run('chroot',work/'root','/usr/bin/env','QEMU_CPU=arm1176',
            f'APOCALYPI_BUILD_JOBS={jobs}','/bin/bash','/project/scripts/build/image-target-provision.sh',env=env)
        run('bash','scripts/build/image-host-finalize.sh',env=env)
        run('bash','scripts/build/image-host-export.sh',env=env)
    finally:
        # Never delete scratch or reformat on failure. Detach only this run's
        # file-backed virtual devices; preserve logs and files for diagnosis.
        for mount in (work/'root',work/'repo/content',work/'base'):
            subprocess.run(['umount','-R',str(mount)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        for image in (work/env['APOCALYPI_IMAGE_NAME'],work/'base.img'):
            result=subprocess.check_output(['losetup','-j',str(image)],text=True)
            for line in result.splitlines(): subprocess.run(['losetup','-d',line.split(':',1)[0]],check=True)
    record=json.loads((ROOT/'build/storage/prepared-export.json').read_text())
    dest=output/record['name']; partial=dest.with_name(dest.name+'.part')
    if dest.exists() or partial.exists(): raise SystemExit('Export destination already exists; retained Linux artifact')
    shutil.copyfile(record['linux_path'],partial)
    if digest(partial)!=record['sha256']: raise SystemExit('Export checksum mismatch; retained .part for diagnosis')
    partial.replace(dest)
    (output/(dest.name+'.sha256')).write_text(record['sha256']+'  '+dest.name+'\n')
    (output/(dest.name+'.build.json')).write_text(json.dumps(dict(artifact=record,
        build=json.loads((output/'build-info.json').read_text())),indent=2)+'\n')
    print(f'Verified image: {dest}\nNo physical SD card was written. Hardware acceptance remains required.')


if __name__=='__main__':
    main()
