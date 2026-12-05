#!/usr/bin/env python3
"""Audit paths and text that Git would publish without initializing this workspace."""
import json
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
PRIVATE = ('content/source/personal/', 'content/library/personal/', 'content/roms/',
           'downloads/', 'build/', 'output/', 'tmp/')
LIBRARY = ('content/source/', 'content/library/')
GITHUB_FILE_LIMIT = 100 * 1024**2
SECRET = re.compile(rb'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{30,}')
LOCAL = re.compile(
    rb'(?i)(?<![\w/])(?:[a-z]:[\\/]+(?:users|projects|documents and settings)[\\/]+'
    rb'|/mnt/[a-z]/(?:users|projects)/|/users/[a-z0-9_.-]+/|file:[/]{3})'
)
OCTET = rb'(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)'
PRIVATE_IP = re.compile(
    rb'(?<![\w.])(?:192\.168|10\.' + OCTET + rb'|172\.(?:1[6-9]|2\d|3[01]))\.'
    + OCTET + rb'\.' + OCTET + rb'(?!\w|\.\d)'
)
ARTICLE_IP_EXAMPLE = re.compile(rb'<span class="ipaddr">(?:<span[^>]*>)*[\d.]+')
ARTICLE_IP_RANGE = re.compile(
    rb'(?<=<td>)(?:10\.0\.0\.0(?:/8| \xe2\x80\x93 10\.255\.255\.255)'
    rb'|172\.16\.0\.0(?:/12| \xe2\x80\x93 172\.31\.255\.255)'
    rb'|192\.168\.0\.0(?:/16| \xe2\x80\x93 192\.168\.255\.255))(?=</td>)'
)
PAYLOAD_SUFFIXES = {'.pdf', '.epub', '.djvu', '.mobi', '.zim', '.docx', '.zip', '.7z', '.rar',
                    '.deb', '.img', '.iso', '.stl', '.rom', '.bios', '.gb', '.gbc', '.nes',
                    '.gg', '.pce', '.gba', '.nds', '.sfc', '.smc', '.bin', '.chd', '.sav', '.srm'}


def audit(root=ROOT):
    # An isolated Git index lets this work even before the first git init.
    with tempfile.TemporaryDirectory(prefix='apocalypi-public-audit-') as folder:
        subprocess.run(['git', 'init', '--bare', '--quiet', folder], check=True)
        command = ['git', '--git-dir='+folder, '--work-tree='+str(root)]
        result = subprocess.check_output(
            command+['ls-files', '--others', '--exclude-per-directory=.gitignore', '-z'], cwd=root
        )
    files = {p.decode('utf-8') for p in result.split(b'\0') if p}
    issues = []
    # Existing repositories also need their tracked files checked: ignores do not untrack.
    if (root/'.git').exists():
        git = ['git', '-C', str(root), 'ls-files', '-z']
        tracked = subprocess.check_output(git)
        files.update(p.decode('utf-8') for p in tracked.split(b'\0') if p)
        ignored = subprocess.check_output(git+['--cached', '--ignored', '--exclude-per-directory=.gitignore'])
        issues.extend(dict(path=p.decode('utf-8'), reason='Tracked file matches a repository ignore rule')
                      for p in ignored.split(b'\0') if p)
    for name in sorted(files):
        path = root/name
        in_library = name.startswith(LIBRARY)
        marker = path.name == '.gitkeep' or name in ('content/source/README.md','content/library/README.md','content/roms/README.md')
        if name.startswith(PRIVATE) and not marker:
            issues.append(dict(path=name, reason='Local payload or generated artifact would be published'))
        if not in_library and path.suffix.lower() in PAYLOAD_SUFFIXES:
            issues.append(dict(path=name, reason='Document/archive/ROM payload would be published'))
        if path.is_symlink():
            issues.append(dict(path=name, reason='Review symlink before publishing'))
            continue
        if not path.is_file():
            continue
        size = path.stat().st_size
        if size > GITHUB_FILE_LIMIT:
            issues.append(dict(path=name, reason='Exceeds the 100 MiB GitHub file limit'))
            continue
        if not in_library and size > 10_000_000:
            issues.append(dict(path=name, reason='Unexpected file larger than 10 MB'))
            continue
        with path.open('rb') as stream:
            prefix = stream.read(8192)
            if in_library and (b'\0' in prefix or path.suffix.lower() in PAYLOAD_SUFFIXES):
                continue
            data = prefix + stream.read()
        if SECRET.search(data):
            issues.append(dict(path=name, reason='Possible credential; inspect locally'))
        # MediaWiki marks the displayed addresses in its networking examples.
        network_text = ARTICLE_IP_EXAMPLE.sub(b'', data) if in_library and path.suffix == '.html' else data
        if name == 'content/library/wikipedia/LIB-001-focused/html/articles/IP_address.html':
            network_text = ARTICLE_IP_RANGE.sub(b'', network_text)
        if LOCAL.search(data) or PRIVATE_IP.search(network_text):
            issues.append(dict(path=name, reason='Possible workstation path or private network address'))
    return dict(passed=not issues, candidate_files=len(files), issues=issues,
                note='Checks current files only, not remote history or redistribution rights.')


if __name__ == '__main__':
    result = audit()
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result['passed'] else 1)
