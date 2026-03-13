#!/usr/bin/env python3
from __future__ import annotations

import argparse
import os
import shlex
import subprocess
import sys
from dataclasses import dataclass


@dataclass
class BridgeConfig:
    ask_cmd: str | None
    import_cmd: str | None
    default_notebook: str | None

    @classmethod
    def from_env(cls) -> "BridgeConfig":
        return cls(
            ask_cmd=os.environ.get("NOTEBOOKLM_ASK_CMD"),
            import_cmd=os.environ.get("NOTEBOOKLM_IMPORT_CMD"),
            default_notebook=os.environ.get("NOTEBOOKLM_DEFAULT_NOTEBOOK"),
        )


def _render(template: str, **kwargs: str) -> str:
    try:
        return template.format(**kwargs)
    except KeyError as exc:
        raise SystemExit(f"Bridge template missing placeholder: {exc}") from exc


def _run_shell(command: str) -> str:
    proc = subprocess.run(command, shell=True, capture_output=True, text=True)
    if proc.returncode != 0:
        stderr = proc.stderr.strip()
        stdout = proc.stdout.strip()
        details = stderr or stdout or f"exit code {proc.returncode}"
        raise SystemExit(f"NotebookLM bridge command failed: {details}")
    return proc.stdout.strip()


def ask_question(config: BridgeConfig, notebook: str | None, question: str) -> str:
    if not config.ask_cmd:
        raise SystemExit("NOTEBOOKLM_ASK_CMD is not set")
    notebook_name = notebook or config.default_notebook or ""
    command = _render(config.ask_cmd, notebook=notebook_name, question=question)
    return _run_shell(command)


def import_file(config: BridgeConfig, notebook: str | None, file_path: str) -> str:
    if not config.import_cmd:
        raise SystemExit("NOTEBOOKLM_IMPORT_CMD is not set")
    notebook_name = notebook or config.default_notebook or ""
    command = _render(config.import_cmd, notebook=notebook_name, file=file_path)
    return _run_shell(command)


def main() -> None:
    parser = argparse.ArgumentParser(description="NotebookLM bridge wrapper")
    sub = parser.add_subparsers(dest="cmd", required=True)

    ask = sub.add_parser("ask")
    ask.add_argument("--notebook")
    ask.add_argument("--question", required=True)

    imp = sub.add_parser("import")
    imp.add_argument("--notebook")
    imp.add_argument("--file", required=True)

    args = parser.parse_args()
    config = BridgeConfig.from_env()

    if args.cmd == "ask":
        print(ask_question(config, args.notebook, args.question))
    elif args.cmd == "import":
        print(import_file(config, args.notebook, args.file))


if __name__ == "__main__":
    main()
