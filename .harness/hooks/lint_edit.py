"""Lint and format the Python file an agent just edited.

Reads the tool call as JSON on stdin. Exit code 2 hands the remaining problems back to the agent.
Unused imports are left alone: they are often added one edit before the code that uses them, and
`task check:linter` still catches them.
"""

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUFF = ["uv", "run", "--no-sync", "ruff"]


def main() -> int:
    edited = Path(json.load(sys.stdin).get("tool_input", {}).get("file_path") or "").resolve()
    if edited.suffix != ".py" or not edited.is_file() or not edited.is_relative_to(ROOT):
        return 0
    lint = [*RUFF, "check", "--fix", "--quiet", "--extend-ignore", "F401", str(edited)]
    result = subprocess.run(lint, cwd=ROOT, capture_output=True, text=True)
    subprocess.run([*RUFF, "format", "--quiet", str(edited)], cwd=ROOT, capture_output=True)
    if result.returncode == 1:  # problems ruff could not fix; other codes are ruff's own errors
        print(result.stdout, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
