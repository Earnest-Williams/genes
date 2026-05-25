from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

type JsonObject = dict[str, Any]


def run_command(command: list[str], cwd: Path, timeout_seconds: int) -> tuple[int, str]:
    try:
        result: subprocess.CompletedProcess[str] = subprocess.run(
            command,
            cwd=cwd,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=timeout_seconds,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        output: str = exc.stdout or ""
        return (
            124,
            f"Command timed out after {timeout_seconds}s: {' '.join(command)}\n{output}",
        )

    return result.returncode, result.stdout


def main() -> None:
    raw_input: str = sys.stdin.read().strip()
    payload: JsonObject = json.loads(raw_input) if raw_input else {}

    workspace_paths_raw: list[str] = payload.get("workspacePaths", [])
    if not workspace_paths_raw:
        print(json.dumps({"decision": "allow", "reason": "No workspace path found."}))
        return

    workspace_path: Path = Path(workspace_paths_raw[0])

    checks: list[tuple[list[str], int]] = [
        (["python", "-m", "compileall", "-q", "."], 20),
        (["ruff", "check", ".", "--select", "E9,F63,F7,F82"], 30),
    ]

    failures: list[str] = []

    for command, timeout_seconds in checks:
        returncode, output = run_command(command, workspace_path, timeout_seconds)
        if returncode != 0:
            rendered_command: str = " ".join(command)
            failures.append(
                f"$ {rendered_command}\n"
                f"exit code: {returncode}\n"
                f"{output[-6000:]}"
            )

    if not failures:
        print(json.dumps({"decision": "allow", "reason": "No simple diagnostics found."}))
        return

    reason: str = (
        "Before stopping, fix the following concrete Python diagnostics with the "
        "smallest safe patch. Do not refactor unrelated code. Focus on missing imports, "
        "undefined names, incorrect call signatures, simple type errors, syntax errors, "
        "and other local issues directly supported by the diagnostics.\n\n"
        + "\n\n---\n\n".join(failures)
    )

    print(json.dumps({"decision": "continue", "reason": reason}))


if __name__ == "__main__":
    main()
