"""Module entrypoint for `python3 -m i3_rice_switcher`."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
