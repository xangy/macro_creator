"""Reject missing tools, wrong architecture, or leaked native build paths."""
import os
from pathlib import Path
import subprocess
import sys


def main(app):
    app = Path(app).resolve()
    executable = app / 'Contents/MacOS/BlueStacks Macro Creator'
    resources = app / 'Contents/Resources'
    for name in ('eng', 'osd'):
        if not (resources / 'tools/tessdata' / (name + '.traineddata')).is_file():
            raise RuntimeError(f'Missing OCR data: {name}')
    for path in app.rglob('*'):
        if not path.is_file() or path.is_symlink():
            continue
        kind = subprocess.check_output(['file', '-b', str(path)], text=True)
        if 'Mach-O' not in kind:
            continue
        architectures = subprocess.check_output(['lipo', '-archs', str(path)], text=True)
        if 'arm64' not in architectures:
            raise RuntimeError(f'Non-arm64 binary: {path}')
        libraries = subprocess.check_output(['otool', '-arch', 'arm64', '-L', str(path)], text=True)
        for line in libraries.splitlines()[1:]:
            dependency = line.strip().split(' (')[0]
            if dependency.startswith('/') and not dependency.startswith(('/usr/lib/', '/System/Library/')):
                raise RuntimeError(f'External dependency in {path}: {dependency}')
    env = dict(os.environ, PATH='/usr/bin:/bin:/usr/sbin:/sbin')
    for key in ('PYTHONPATH', 'PYTHONHOME', 'TESSDATA_PREFIX', 'DYLD_LIBRARY_PATH'):
        env.pop(key, None)
    test_data = Path(__file__).resolve().parents[1] / 'build/self-test-data'
    env['BLUESTACKS_MACRO_SELF_TEST_DATA'] = str(test_data)
    log = test_data / 'logs/application.log'
    if log.exists():
        log.write_text('')
    result = subprocess.run([str(executable), '--self-test'], env=env, cwd='/',
                            capture_output=True, text=True, timeout=90)
    if result.returncode:
        details = log.read_text() if log.is_file() else 'The executable failed before logging initialized.'
        raise RuntimeError(f'Packaged self-test failed (exit {result.returncode}):\n{result.stderr}\n{details}')
    print('Bundle passed architecture, dependency, and runtime checks')


if __name__ == '__main__':
    main(sys.argv[1])
