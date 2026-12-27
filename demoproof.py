"""Run DemoProof tools from any project with Python 3.10 or newer."""
import argparse
from importlib.util import find_spec
from pathlib import Path
import shutil
import subprocess
import sys

base = Path(__file__).resolve().parent / "plugins/demoproof"
scripts = base / "skills/demo-proof/scripts"


def main():
    if sys.version_info < (3,10):
        print("Python 3.10 or newer required.", file=sys.stderr)
        return 2
    modes = ["doctor","demo","check","scan","inspect","run","student","remember","memory"]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=modes)
    parser.add_argument("arguments", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if args.mode=="doctor":
        print("Python", sys.version.split()[0])
        for cmd in ("python","claude","codex"):
            print(cmd, "on PATH" if shutil.which(cmd) else "not on PATH")
        print("Playwright", "importable" if find_spec("playwright") else "unavailable (optional)")
        print("This checks local files and command availability, not host activation.")
        required = ["hooks/hooks.json","hooks/guard.py",".claude-plugin/plugin.json",
                    ".codex-plugin/plugin.json","skills/demo-proof/SKILL.md",
                    "skills/demo-proof/scripts/proof.py","skills/demo-proof/scripts/inspect_ui.py"]
        missing = [name for name in required if not (base/name).is_file()]
        print("Missing files",missing)
        return 2 if missing else 0
    command = [sys.executable,"-B"]
    if args.mode in ("demo","check"):
        command += [str(scripts/"proof.py"),args.mode]
    elif args.mode == "inspect":
        command += [str(scripts/"inspect_ui.py")]
    else:
        command += ["-I",str(base/"hooks/guard.py"),args.mode]
    return subprocess.run(command+args.arguments).returncode


if __name__ == "__main__":
    sys.exit(main())
