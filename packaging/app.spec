# Build with: uv run --group build pyinstaller packaging/app.spec --noconfirm
from pathlib import Path
import importlib.metadata

root = Path(SPECPATH).parent
stage = root / 'build/native-tools'
binaries = [(str(path), 'tools/bin') for path in (stage / 'bin').iterdir()]
binaries += [(str(path), 'tools/lib') for path in (stage / 'lib').glob('*.dylib')]
datas = [(str(stage / 'tessdata'), 'tools/tessdata'),
         (str(stage / 'licenses'), 'tools/licenses')]
# Preserve the installed distributions' license files, not personal app data.
for distribution in importlib.metadata.distributions():
    for file in distribution.files or []:
        if 'licenses' in file.parts or file.name.upper().startswith(('LICENSE', 'COPYING', 'NOTICE')):
            path = distribution.locate_file(file)
            if path.is_file():
                datas.append((str(path), 'licenses/' + distribution.metadata['Name']))
a = Analysis([str(root / 'packaging/launcher.py')], pathex=[str(root / 'src')],
             binaries=binaries, datas=datas, hiddenimports=['PIL._tkinter_finder'])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='BlueStacks Macro Creator',
          debug=False, strip=False, upx=False, console=False, target_arch='arm64',
          codesign_identity=None)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name='BlueStacks Macro Creator')
app = BUNDLE(coll, name='BlueStacks Macro Creator.app',
             bundle_identifier='io.github.bluestacks-macro.creator',
             info_plist={'CFBundleShortVersionString': importlib.metadata.version('bluestacks-macro-executor'),
                         'CFBundleVersion': importlib.metadata.version('bluestacks-macro-executor'),
                         'LSMinimumSystemVersion': '15.8.2', 'NSHighResolutionCapable': True})
