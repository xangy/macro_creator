"""Lock and stage native macOS tools inside the repository before packaging.

Run --lock to deliberately refresh upstream artifacts; normal builds only use
packaging/tools.lock.json and verify every downloaded artifact's SHA-256.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tarfile
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / 'packaging/tools.lock.json'
STAGE = ROOT / 'build/native-tools'
CACHE = ROOT / 'build/downloads'


def download(url):
    headers = {'User-Agent': 'BlueStacks-Macro-Creator-build'}
    if url.startswith('https://ghcr.io/'):
        repository = url.split('/v2/')[1].split('/blobs/')[0]
        token_url = f'https://ghcr.io/token?service=ghcr.io&scope=repository:{repository}:pull'
        with urllib.request.urlopen(token_url, timeout=60) as response:
            headers['Authorization'] = 'Bearer ' + json.load(response)['token']
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=120) as response:
        return response.read()


def update_lock():
    artifacts = []
    pending, visited = ['tesseract'], set()
    while pending:
        formula = pending.pop()
        if formula in visited:
            continue
        visited.add(formula)
        info = json.loads(download(f'https://formulae.brew.sh/api/formula/{formula}.json'))
        files = info['bottle']['stable']['files']
        tag = next(tag for tag in ('arm64_sequoia', 'arm64_sonoma') if tag in files)
        bottle = files[tag]
        artifacts.append(dict(name=formula, kind='bottle', url=bottle['url'], sha256=bottle['sha256']))
        pending.extend(info['dependencies'])
    assets = [
        ('adb', 'zip', 'https://dl.google.com/android/repository/platform-tools_r35.0.2-darwin.zip'),
        ('eng', 'data', 'https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/4.1.0/eng.traineddata'),
        ('osd', 'data', 'https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/4.1.0/osd.traineddata'),
        ('CPython', 'license', 'https://raw.githubusercontent.com/python/cpython/v3.12.13/LICENSE'),
        ('tessdata-fast', 'license', 'https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/4.1.0/LICENSE'),
        ('Tcl', 'license', 'https://raw.githubusercontent.com/tcltk/tcl/core-8-6-16/license.terms'),
        ('Tk', 'license', 'https://raw.githubusercontent.com/tcltk/tk/core-8-6-16/license.terms'),
    ]
    for name, kind, url in assets:
        payload = download(url)
        artifacts.append(dict(name=name, kind=kind, url=url, sha256=hashlib.sha256(payload).hexdigest()))
    LOCK.write_text(json.dumps({'artifacts': artifacts}, indent=2) + '\n')


def native_command(*args):
    result = subprocess.run(args, capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(f"{args[0]} failed: {result.stderr}")


def stage_tools():
    CACHE.mkdir(parents=True, exist_ok=True)
    STAGE.mkdir(parents=True, exist_ok=True)
    for folder in ('bin', 'lib', 'tessdata', 'licenses'):
        (STAGE / folder).mkdir(exist_ok=True)
    aliases = {}
    for artifact in json.loads(LOCK.read_text())['artifacts']:
        print(f"Staging {artifact['name']}", flush=True)
        cached = CACHE / artifact['sha256']
        if not cached.exists():
            cached.write_bytes(download(artifact['url']))
        if hashlib.sha256(cached.read_bytes()).hexdigest() != artifact['sha256']:
            raise RuntimeError(f"Checksum mismatch: {artifact['name']}")
        if artifact['kind'] == 'license':
            shutil.copyfile(cached, STAGE / 'licenses' / (artifact['name'] + '-LICENSE.txt'))
        elif artifact['kind'] == 'data':
            shutil.copyfile(cached, STAGE / 'tessdata' / (artifact['name'] + '.traineddata'))
        elif artifact['kind'] == 'zip':
            with zipfile.ZipFile(cached) as archive:
                for name, destination in [('platform-tools/adb', 'bin/adb'),
                                          ('platform-tools/NOTICE.txt', 'licenses/adb-NOTICE.txt')]:
                    (STAGE / destination).write_bytes(archive.read(name))
        else:
            # Copy only runtime libraries, tesseract, and license notices. Never
            # extract archive paths, symlinks, or unrelated Homebrew files.
            with tarfile.open(cached) as archive:
                for member in archive.getmembers():
                    path = Path(member.name)
                    if member.issym() and path.suffix == '.dylib':
                        aliases[path.name] = Path(member.linkname).name
                    if not member.isfile():
                        continue
                    destination = None
                    if path.suffix == '.dylib':
                        destination = STAGE / 'lib' / path.name
                    elif path.parts[-2:] == ('bin', 'tesseract'):
                        destination = STAGE / 'bin/tesseract'
                    elif path.name.upper().startswith(('LICENSE', 'COPYING', 'NOTICE')):
                        destination = STAGE / 'licenses' / (artifact['name'] + '-' + path.name)
                    if destination:
                        destination.write_bytes(archive.extractfile(member).read())
    while aliases:
        remaining = {}
        for alias, name in aliases.items():
            target = STAGE / 'lib' / name
            if target.is_file():
                shutil.copyfile(target, STAGE / 'lib' / alias)
            else:
                remaining[alias] = name
        if len(remaining) == len(aliases):
            raise RuntimeError(f'Unresolved library aliases: {remaining}')
        aliases = remaining
    # Rebase all non-system dependencies to colocated libraries; no Homebrew
    # installation or absolute build-machine prefix may survive in the app.
    for binary in list((STAGE / 'lib').glob('*.dylib')) + list((STAGE / 'bin').iterdir()):
        binary.chmod(0o755)
        dependencies = subprocess.check_output(['otool', '-arch', 'arm64', '-L', str(binary)], text=True).splitlines()[1:]
        for dependency in dependencies:
            name = dependency.strip().split(' (')[0]
            if name.startswith(('/usr/lib/', '/System/Library/')):
                continue
            target = STAGE / 'lib' / Path(name).name
            if not target.exists():
                # Homebrew's major-version symlinks point at a full-version dylib.
                candidates = sorted((STAGE / 'lib').glob(Path(name).stem + '.*.dylib'))
                if not candidates:
                    raise RuntimeError(f'Missing native dependency: {name}')
                shutil.copyfile(candidates[0], target)
            prefix = '@loader_path/' if binary.parent.name == 'lib' else '@loader_path/../lib/'
            native_command('install_name_tool', '-change', name, prefix + target.name, str(binary))
        if binary.suffix == '.dylib':
            native_command('install_name_tool', '-id', '@rpath/' + binary.name, str(binary))
        native_command('codesign', '--force', '--sign', '-', str(binary))
    print(f'Staged native tools in {STAGE}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lock', action='store_true')
    args = parser.parse_args()
    if args.lock:
        update_lock()
    else:
        stage_tools()
