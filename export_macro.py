#!/usr/bin/env python3
"""Compatibility wrapper: use export-macro <macro.json or name> <output.py>."""

from bluestacks_macro.exporter import main


if __name__ == "__main__":
    raise SystemExit(main())
