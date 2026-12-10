"""Build the Apple Silicon app and a GitHub-ready ZIP, locally or in CI."""
import hashlib
import platform
import plistlib
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / 'dist/BlueStacks Macro Creator.app'
ARCHIVE = ROOT / 'dist/BlueStacks-Macro-Creator-macOS-arm64.zip'


def run(*args):
    subprocess.run(args, cwd=ROOT, check=True)


def finalize_native_tools():
    """Keep standalone OCR libraries isolated from OpenCV's bundled versions."""
    tools = APP / 'Contents/Frameworks/tools'
    for binary in list((tools / 'lib').glob('*.dylib')) + list((tools / 'bin').iterdir()):
        if binary.is_symlink():
            continue
        dependencies = subprocess.check_output(['otool', '-arch', 'arm64', '-L', str(binary)], text=True)
        for line in dependencies.splitlines()[1:]:
            name = line.strip().split(' (')[0]
            if name.startswith(('/usr/lib/', '/System/Library/')):
                continue
            target = tools / 'lib' / Path(name).name
            if not target.is_file():
                raise RuntimeError(f'Missing tool library: {name}')
            prefix = '@loader_path/' if binary.parent.name == 'lib' else '@loader_path/../lib/'
            run('install_name_tool', '-change', name, prefix + target.name, str(binary))
        run('codesign', '--force', '--sign', '-', str(binary))
    info_path = APP / 'Contents/Info.plist'
    with info_path.open('rb') as file:
        info = plistlib.load(file)
    info['LSMinimumSystemVersion'] = '15.8.2'
    with info_path.open('wb') as file:
        plistlib.dump(info, file)
    run('codesign', '--force', '--deep', '--sign', '-', str(APP))


def main():
    if platform.system() != 'Darwin' or platform.machine() != 'arm64':
        raise SystemExit('Build on an Apple Silicon Mac running macOS 15 or newer.')
    if tuple(map(int, platform.mac_ver()[0].split('.'))) < (15, 8, 2):
        raise SystemExit('macOS 15.8.2 or newer is required to build this release.')
    run(sys.executable, 'scripts/bundle_tools.py')
    run(sys.executable, '-m', 'PyInstaller', '--noconfirm', 'packaging/app.spec')
    finalize_native_tools()
    run('codesign', '--verify', '--deep', '--strict', str(APP))
    run(sys.executable, 'scripts/validate_bundle.py', str(APP))
    run('ditto', '-c', '-k', '--sequesterRsrc', '--keepParent', str(APP), str(ARCHIVE))
    digest = hashlib.sha256(ARCHIVE.read_bytes()).hexdigest()
    ARCHIVE.with_suffix('.zip.sha256').write_text(f'{digest}  {ARCHIVE.name}\n')
    print(f'Built {ARCHIVE}')


if __name__ == '__main__':
    main()
