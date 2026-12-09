import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from bluestacks_macro.exporter import export_macro, main


class ExporterTests(unittest.TestCase):
    def test_export_preserves_json_values_and_runs_with_correct_paths(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / 'input.json'
            data = {'name': 'Quotes " and Unicode ☃', 'description': 'test', 'actions': [
                {'type': 'random_wait', 'params': {'min_seconds': 0, 'max_seconds': 0}},
                {'type': 'find_and_tap', 'params': {'image': 'buttons/play.png',
                                                  'threshold': None, 'enabled': True}},
            ]}
            source.write_text(json.dumps(data))
            output = export_macro(source, root / 'run.py', root / 'templates')
            cli = Path(sys.executable).parent / 'export-macro'
            result = subprocess.run(
                [str(cli), str(source), str(output), '--templates-dir', str(root / 'templates')],
                capture_output=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(os.access(output, os.X_OK))
            # Execute directly from an unrelated working directory without ADB.
            help_result = subprocess.run([str(output), '--help'], cwd='/', capture_output=True)
            self.assertEqual(help_result.returncode, 0, help_result.stderr)
            namespace = runpy.run_path(str(output))
            self.assertEqual(namespace['MACRO_DATA'], data)
            executor = Mock()
            with patch('bluestacks_macro.adb.connector.ADBConnector') as adb_cls, patch(
                'bluestacks_macro.core.executor.MacroExecutor', return_value=executor
            ):
                namespace = runpy.run_path(str(output))
                adb_cls.return_value.connect.return_value = True
                executor.execute_macro.return_value = True
                self.assertEqual(namespace['main'](['127.0.0.1:5555']), 0)
                self.assertEqual(executor.templates_dir, (root / 'templates').resolve())
                exported_macro = executor.execute_macro.call_args.args[0]
                self.assertEqual(exported_macro.to_dict(), data)
                executor.execute_macro.return_value = False
                self.assertEqual(namespace['main'](['device']), 1)
                adb_cls.return_value.connect.return_value = False
                self.assertEqual(namespace['main'](['device']), 1)

    def test_invalid_input_does_not_overwrite_output(self):
        with TemporaryDirectory() as tmp:
            source, output = Path(tmp) / 'bad.json', Path(tmp) / 'out.py'
            source.write_text('{"name": "bad", "actions": [null]}')
            output.write_text('keep me')
            with self.assertRaises(ValueError):
                export_macro(source, output, Path('templates'))
            self.assertEqual(output.read_text(), 'keep me')

    def test_existing_saved_macros_export_and_compile(self):
        with TemporaryDirectory() as tmp:
            # Always exercise conversion even on a clean checkout without local macros.
            samples = Path(tmp) / 'samples'
            samples.mkdir()
            (samples / 'sample.json').write_text(json.dumps({
                'name': 'sample', 'actions': [
                    {'type': 'wait', 'params': {'seconds': 0}},
                    {'type': 'random_wait', 'params': {'min_seconds': 0, 'max_seconds': 1}},
                ],
            }))
            local_macros = Path(__file__).resolve().parents[1] / 'macros'
            for source in [*samples.glob('*.json'), *local_macros.glob('*.json')]:
                with self.subTest(source=source):
                    output = Path(tmp) / 'out.py'
                    self.assertEqual(main([str(source), str(output)]), 0)
                    namespace = runpy.run_path(str(output))
                    self.assertEqual(namespace['MACRO_DATA'], json.loads(source.read_text()))


class ExportValidationTests(unittest.TestCase):
    def test_invalid_shapes_and_same_input_output(self):
        with TemporaryDirectory() as tmp:
            source = Path(tmp) / 'macro.json'
            for data in ([], {}, {'name': 'x'}, {'name': 'x', 'actions': [False]}):
                with self.subTest(data=data):
                    source.write_text(json.dumps(data))
                    with self.assertRaises(ValueError):
                        export_macro(source, Path(tmp) / 'out.py', Path(tmp))
            source.write_text('{"name": "x", "actions": []}')
            with self.assertRaises(ValueError):
                export_macro(source, source, Path(tmp))
            self.assertEqual(json.loads(source.read_text())['name'], 'x')

    def test_saved_name_and_cli_errors(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'macros').mkdir()
            (root / 'macros/a.json').write_text('{"name": "a", "actions": []}')
            old = Path.cwd()
            try:
                os.chdir(root)
                self.assertEqual(main(['a', 'out.py']), 0)
                self.assertTrue((root / 'out.py').is_file())
                with self.assertRaises(SystemExit) as error:
                    main(['missing', 'out.py'])
                self.assertEqual(error.exception.code, 1)
            finally:
                os.chdir(old)


if __name__ == '__main__':
    unittest.main()
