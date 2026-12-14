#!/usr/bin/env python3
import sys
from pathlib import Path
from xml.sax.saxutils import escape


def main():
    if len(sys.argv) != 4:
        raise SystemExit("usage: render_launchagent.py TEMPLATE OUTPUT RUNTIME")
    template, output, runtime = map(Path, sys.argv[1:])
    content = template.read_text(encoding="utf-8")
    content = content.replace("__PYTHON__", escape(sys.executable))
    content = content.replace("__RUNTIME__", escape(str(runtime.expanduser().resolve())))
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(content, encoding="utf-8")


if __name__ == "__main__":
    main()
