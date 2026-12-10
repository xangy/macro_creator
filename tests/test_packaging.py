"""Packaging checks use synthetic archives; they never download native tools."""
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tarfile
from unittest.mock import Mock

import pytest


def load_script(name):
    path = Path(__file__).resolve().parents[1] / 'scripts' / (name + '.py')
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_download_checksum_is_required(tmp_path, monkeypatch):
    module = load_script('bundle_tools')
    lock = tmp_path / 'lock.json'
    lock.write_text(json.dumps({'artifacts': [dict(name='test', kind='data', url='unused', sha256='bad')]}))
    monkeypatch.setattr(module, 'LOCK', lock)
    monkeypatch.setattr(module, 'STAGE', tmp_path / 'stage')
    monkeypatch.setattr(module, 'CACHE', tmp_path / 'cache')
    monkeypatch.setattr(module, 'download', lambda url: b'corrupted')
    with pytest.raises(RuntimeError, match='Checksum mismatch'):
        module.stage_tools()


def test_native_bottle_aliases_are_collected_before_rebasing(tmp_path, monkeypatch):
    module = load_script('bundle_tools')
    archive = tmp_path / 'bottle.tar.gz'
    with tarfile.open(archive, 'w:gz') as tar:
        info = tarfile.TarInfo('formula/1/lib/libexample.2.5.dylib')
        info.size = 6
        tar.addfile(info, io.BytesIO(b'binary'))
        link = tarfile.TarInfo('formula/1/lib/libexample.7.dylib')
        link.type = tarfile.SYMTYPE
        link.linkname = 'libexample.2.5.dylib'
        tar.addfile(link)
    payload = archive.read_bytes()
    digest = hashlib.sha256(payload).hexdigest()
    lock = tmp_path / 'lock.json'
    lock.write_text(json.dumps({'artifacts': [dict(name='test', kind='bottle', url='unused', sha256=digest)]}))
    monkeypatch.setattr(module, 'LOCK', lock)
    monkeypatch.setattr(module, 'STAGE', tmp_path / 'stage')
    monkeypatch.setattr(module, 'CACHE', tmp_path / 'cache')
    monkeypatch.setattr(module, 'download', lambda url: payload)
    monkeypatch.setattr(module.subprocess, 'check_output', lambda *a, **k: 'binary:\n\t/usr/lib/libSystem.B.dylib (compatibility version 1)')
    monkeypatch.setattr(module, 'native_command', Mock())
    module.stage_tools()
    assert (tmp_path / 'stage/lib/libexample.7.dylib').read_bytes() == b'binary'
    module.native_command.assert_any_call('codesign', '--force', '--sign', '-', str(tmp_path / 'stage/lib/libexample.7.dylib'))


def test_build_rejects_other_architectures(monkeypatch):
    module = load_script('build_macos')
    monkeypatch.setattr(module.platform, 'system', lambda: 'Darwin')
    monkeypatch.setattr(module.platform, 'machine', lambda: 'x86_64')
    with pytest.raises(SystemExit, match='Apple Silicon'):
        module.main()
