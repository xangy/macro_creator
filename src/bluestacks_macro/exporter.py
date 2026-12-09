"""Export saved macros as executable Python scripts using the installed app."""

import argparse
import json
import sys
from pathlib import Path
from textwrap import dedent


def export_macro(source: Path, output: Path, templates_dir: Path) -> Path:
    """Embed JSON safely and retain the location of template images."""
    data = json.loads(source.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("name"), str):
        raise ValueError("Macro must be an object with a string name.")
    actions = data.get("actions")
    if not isinstance(actions, list):
        raise ValueError("Macro must have an actions list.")
    for index, action in enumerate(actions, 1):
        if (not isinstance(action, dict)
                or not isinstance(action.get("type"), str)
                or not isinstance(action.get("params"), dict)):
            raise ValueError(f"Action {index} must have a type and params object.")
    if source.resolve() == output.resolve():
        raise ValueError("Output must differ from the input JSON file.")
    payload = repr(json.dumps(data, ensure_ascii=True))
    script = f"#!{sys.executable}\n" + dedent(f'''\
        """Exported macro. Requires bluestacks_macro and ADB."""
        import argparse
        import json
        from pathlib import Path

        from bluestacks_macro.adb.connector import ADBConnector
        from bluestacks_macro.core.executor import MacroExecutor
        from bluestacks_macro.core.macro import Macro

        MACRO_DATA = json.loads({payload})


        def main(argv=None):
            parser = argparse.ArgumentParser(description="Execute an exported macro.")
            parser.add_argument("device", help="ADB device address, e.g. 127.0.0.1:5555")
            parser.add_argument("--templates-dir", default={str(templates_dir.resolve())!r},
                                help="Template image directory")
            args = parser.parse_args(argv)
            adb = ADBConnector(args.device)
            if not adb.connect():
                print(f"Failed to connect to {{args.device}}")
                return 1
            executor = MacroExecutor(adb)
            executor.templates_dir = Path(args.templates_dir).resolve()
            try:
                success = executor.execute_macro(Macro.from_dict(MACRO_DATA))
            except KeyboardInterrupt:
                executor.stop_execution()
                return 130
            return 0 if success else 1


        if __name__ == "__main__":
            raise SystemExit(main())
    ''')
    # Check syntax before writing the output.
    compile(script, str(output), "exec")
    output.write_text(script, encoding="utf-8")
    output.chmod(output.stat().st_mode | 0o111)
    return output


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("macro", help="JSON file path or saved macro name in macros/")
    parser.add_argument("output", type=Path, help="Output Python script path")
    parser.add_argument("--templates-dir", type=Path, default=Path("templates"))
    args = parser.parse_args(argv)
    source = Path(args.macro)
    if not source.is_file():
        source = Path("macros") / args.macro
        if source.suffix != ".json":
            source = source.with_name(source.name + ".json")
    try:
        export_macro(source, args.output, args.templates_dir)
    except (OSError, ValueError, TypeError) as exc:
        parser.exit(1, f"Export failed: {exc}\n")
    print(f"Exported {source} to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
