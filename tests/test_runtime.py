import io
import sys
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from bluestacks_macro import runtime


@pytest.fixture
def frozen(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, 'frozen', True, raising=False)
    monkeypatch.setattr(sys, '_MEIPASS', str(tmp_path / 'bundle'), raising=False)
    monkeypatch.setattr(Path, 'home', lambda: tmp_path)
    monkeypatch.setenv('TESSDATA_PREFIX', '')
    import pytesseract
    monkeypatch.setattr(pytesseract.pytesseract, 'tesseract_cmd', 'tesseract')
    tools = tmp_path / 'bundle/tools'
    (tools / 'bin').mkdir(parents=True)
    (tools / 'tessdata').mkdir()
    for name in ('adb', 'tesseract'):
        (tools / 'bin' / name).touch()
    for name in ('eng', 'osd'):
        (tools / 'tessdata' / (name + '.traineddata')).touch()
    return tools


def test_source_paths_keep_working_directory(tmp_path):
    assert not runtime.packaged()
    assert runtime.data_directory() == Path.cwd()
    assert runtime.tool_path('adb') == 'adb'
    runtime.initialize()


def test_packaged_paths_ignore_working_directory(frozen, tmp_path, monkeypatch):
    expected = tmp_path / 'Library/Application Support/BlueStacks Macro Creator'
    assert runtime.data_directory() == expected
    assert runtime.tool_path('adb') == str(frozen / 'bin/adb')
    with patch.object(sys, 'stdout', io.StringIO()), patch.object(sys, 'stderr', io.StringIO()):
        runtime.initialize()
        print('startup log')
        log = sys.stdout
        assert log is sys.stderr
    log.close()
    assert 'startup log' in (expected / 'logs/application.log').read_text()
    assert (expected / 'screenshots').is_dir()
    assert runtime.os.environ['TESSDATA_PREFIX'] == str(frozen / 'tessdata')
    import pytesseract
    assert pytesseract.pytesseract.tesseract_cmd == str(frozen / 'bin/tesseract')
    monkeypatch.setattr(pytesseract.pytesseract, 'tesseract_cmd', 'tesseract')


def test_missing_bundled_tool_is_actionable(frozen):
    (frozen / 'bin/adb').unlink()
    with pytest.raises(FileNotFoundError, match='missing adb'):
        runtime.tool_path('adb')


def test_missing_ocr_data_is_actionable(frozen):
    (frozen / 'tessdata/eng.traineddata').unlink()
    with patch.object(sys, 'stdout', io.StringIO()), patch.object(sys, 'stderr', io.StringIO()):
        with pytest.raises(FileNotFoundError, match='missing OCR data'):
            runtime.initialize()
        log = sys.stdout
    log.close()
    import pytesseract
    pytesseract.pytesseract.tesseract_cmd = 'tesseract'


def test_import_preserves_nested_data_and_skips_conflicts(tmp_path):
    source = tmp_path / 'source'
    (source / 'macros').mkdir(parents=True)
    (source / 'templates/buttons').mkdir(parents=True)
    (source / 'macros/play.json').write_text('{}')
    (source / 'templates/buttons/play.png').write_bytes(b'image')
    (source / 'templates/ignore.txt').write_text('ignore')
    (source / 'templates/link.png').symlink_to(source / 'templates/buttons/play.png')
    (source / 'templates/external').symlink_to(tmp_path, target_is_directory=True)
    assert runtime.import_existing_data(source) == (2, 0)
    assert (Path('templates/buttons/play.png')).read_bytes() == b'image'
    Path('macros/play.json').write_text('keep')
    assert runtime.import_existing_data(source) == (0, 2)
    assert Path('macros/play.json').read_text() == 'keep'
    assert runtime.import_existing_data(tmp_path / 'missing') == (0, 0)


def test_packaged_executor_and_template_manager_share_persistent_storage(frozen):
    from bluestacks_macro.core.executor import MacroExecutor
    from bluestacks_macro.tools.template_manager import TemplateManager
    runtime.data_directory().mkdir(parents=True)
    executor = MacroExecutor(Mock())
    templates = TemplateManager()
    assert executor.templates_dir == templates.templates_dir == runtime.data_path('templates')
    assert executor.macros_dir == runtime.data_path('macros')


def test_startup_failure_is_visible_in_packaged_app():
    from bluestacks_macro import __main__ as entry
    with patch.object(entry, 'initialize', side_effect=RuntimeError('missing tools')), patch.object(
        entry, 'packaged', return_value=True
    ), patch.object(entry.messagebox, 'showerror') as error:
        entry.main()
    assert 'missing tools' in error.call_args.args[1]
    with patch.object(entry, 'initialize', side_effect=RuntimeError('source')), patch.object(
        entry, 'packaged', return_value=False
    ):
        with pytest.raises(RuntimeError):
            entry.main()


def test_self_test_entrypoint_and_failure_exit():
    from bluestacks_macro import __main__ as entry
    with patch.object(sys, 'argv', ['app', '--self-test']), patch.object(entry, 'initialize'), patch.object(
        entry, 'self_test'
    ) as check:
        entry.main()
        check.assert_called_once()
        check.side_effect = RuntimeError('bad OCR')
        with patch.object(entry, 'packaged', return_value=True), pytest.raises(SystemExit) as error:
            entry.main()
        assert error.value.code == 1


def test_runtime_self_test_exercises_tools_and_ocr():
    with patch('subprocess.run') as run, patch('pytesseract.image_to_string', return_value='MACRO TEST 123'), patch(
        'tkinter.Tk'
    ) as root, patch('bluestacks_macro.gui.MacroCreatorGUI'):
        runtime.self_test()
        assert run.call_count == 2
        root.return_value.destroy.assert_called_once()
    with patch('subprocess.run'), patch('pytesseract.image_to_string', return_value='garbled'):
        with pytest.raises(RuntimeError, match='OCR self-test failed'):
            runtime.self_test()


def test_packaged_macros_persist_across_executors_and_screenshots_are_separate(frozen):
    import numpy as np
    from bluestacks_macro.core.executor import MacroExecutor
    from bluestacks_macro.core.macro import Macro, MacroAction
    runtime.data_directory().mkdir(parents=True)
    runtime.data_path('screenshots').mkdir()
    adb = Mock()
    adb.capture_screenshot.return_value = np.zeros((10, 10, 3), dtype=np.uint8)
    first = MacroExecutor(adb)
    macro = Macro('persistent')
    macro.add_action(MacroAction('wait', seconds=0))
    first.save_macro(macro)
    second = MacroExecutor(adb)
    assert second.load_macro('persistent').to_dict() == macro.to_dict()
    assert second.execute_action(MacroAction('screenshot', filename='capture.png'))
    assert runtime.data_path('screenshots/capture.png').is_file()
    assert not runtime.data_path('macros/capture.png').exists()


def test_self_test_data_override_is_limited_to_self_tests(frozen, tmp_path, monkeypatch):
    monkeypatch.setenv('BLUESTACKS_MACRO_SELF_TEST_DATA', str(tmp_path / 'test-data'))
    assert runtime.data_directory() != tmp_path / 'test-data'
    monkeypatch.setattr(sys, 'argv', ['app', '--self-test'])
    assert runtime.data_directory() == tmp_path / 'test-data'
