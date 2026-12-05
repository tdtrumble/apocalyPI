#!/usr/bin/env python3
"""ARM image smoke checks for real ZIM serving/search and PDF rendering."""
import json
from pathlib import Path
import socket
import subprocess
import tempfile
import time
from urllib.error import URLError
from urllib.parse import quote
from urllib.request import urlopen


def fetch(url):
    with urlopen(url, timeout=15) as response:
        assert response.status == 200, url
        return response.read()


def main():
    root = Path('/opt/apocalypi')
    plan = json.loads(Path('/project/content/metadata/image-content-plan.json').read_text())
    archives = [root / f['destination'] for f in plan['files'] if f['destination'].endswith('.zim')]
    results = []
    for path in archives:
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
        with tempfile.TemporaryFile() as log:
            process = subprocess.Popen(['kiwix-serve', '--address=127.0.0.1', '--threads=1', '--port='+str(port), str(path)], stdout=log, stderr=log)
            try:
                base = 'http://127.0.0.1:' + str(port)
                main_url = base + '/content/' + quote(path.stem) + '/'
                for attempt in range(60):
                    if process.poll() is not None:
                        log.seek(0)
                        raise RuntimeError(str(path) + ': ' + log.read().decode(errors='replace'))
                    try:
                        page = fetch(main_url)
                        break
                    except URLError:
                        if attempt == 59:
                            raise
                        time.sleep(1)
                assert len(page) > 100, path
                search = fetch(base + '/search?content=' + quote(path.stem) + '&pattern=water')
                assert len(search) > 100, path
                results.append(dict(path=str(path), main_page_bytes=len(page), search_response_bytes=len(search)))
                print(json.dumps(results[-1]), flush=True)
            finally:
                process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
    pdf = next(root / f['destination'] for f in plan['files'] if f['destination'].endswith('.pdf'))
    subprocess.run(['pdfinfo', str(pdf)], check=True, stdout=subprocess.DEVNULL)
    with tempfile.TemporaryDirectory() as folder:
        output = Path(folder) / 'page'
        subprocess.run(['pdftoppm', '-f', '1', '-singlefile', '-scale-to', '1024', '-png', str(pdf), str(output)], check=True)
        assert output.with_suffix('.png').stat().st_size > 100
    report = dict(passed=True, zim_archives=results, pdf_render=str(pdf),
                  limitation='Headless ARM emulation only; display/controller/board memory tests pending.')
    (root / 'build-info/reader-preflight.json').write_text(json.dumps(report, indent=2)+'\n')


if __name__ == '__main__':
    main()
