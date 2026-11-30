#!/usr/bin/env python3
"""Run a Phone Harness fork checkout with telemetry and update checks disabled."""
import argparse
import os
from pathlib import Path
import subprocess
import sys


# Isolated Python excludes the caller's working directory, PYTHONPATH and user
# site packages. The selected interpreter's environment still supplies pyobjc
# on macOS. Keep the caller's cwd and stdin for scripts and their relative files.
BOOTSTRAP = """import os, sys
sys.path.insert(0, sys.argv.pop(1))
sys.argv[0] = "phone-harness"
from phone_harness.workspace import resolved_agent_workspace
if "PH_AGENT_WORKSPACE" not in os.environ:
    os.environ["PH_AGENT_WORKSPACE"] = str(resolved_agent_workspace(use_checkout=False))
from phone_harness.run import main
main(allow_update=False)
"""


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Put upstream arguments after --. With none, pass a Python script on stdin.",
    )
    parser.add_argument("--checkout", type=Path,
                        help="Fork checkout; defaults to PHONE_HARNESS_CHECKOUT or this skill's repository")
    parser.add_argument("--python", default=sys.executable, metavar="EXECUTABLE",
                        help="Python with the component dependencies installed (default: this interpreter)")
    parser.add_argument("harness_args", nargs=argparse.REMAINDER, metavar="ARG")
    args = parser.parse_args(argv)
    arguments = args.harness_args
    if arguments[:1] == ["--"]:
        arguments = arguments[1:]
    selected = args.checkout or os.environ.get("PHONE_HARNESS_CHECKOUT")
    if selected is None:
        parents = Path(__file__).resolve().parents
        selected = parents[3] if len(parents) > 3 else parents[-1]
    root = Path(selected).expanduser().resolve()
    source = root / "src"
    required = (root / "pyproject.toml", source / "phone_harness" / "__init__.py",
                source / "phone_harness" / "run.py")
    if not all(path.is_file() for path in required):
        parser.error(f"Phone Harness source is unavailable under {root}. "
                     "Set --checkout or PHONE_HARNESS_CHECKOUT to this fork's checkout.")

    env = dict(os.environ)
    env.update(DO_NOT_TRACK="1", PHONE_HARNESS_TELEMETRY="0", PHONE_HARNESS_NO_UPDATE_CHECK="1")
    command = [args.python, "-I", "-B", "-c", BOOTSTRAP, str(source), *arguments]
    try:
        return subprocess.call(command, env=env)
    except OSError as error:
        parser.error(f"Could not run Python {args.python!r}: {error}")
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
