#!/usr/bin/env python3
from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

NOTEBOOK_URL_RE = re.compile(r"https?://notebooklm\.google\.com/notebook/([A-Za-z0-9\-]+)")


class BridgeError(RuntimeError):
    pass


@dataclass
class NotebookRef:
    id: str
    title: str


@dataclass
class AskOutput:
    notebook_id: str
    notebook_title: str
    question: str
    answer: str
    conversation_id: str | None = None
    references: list[dict[str, Any]] | None = None


async def _open_client():
    try:
        from notebooklm import NotebookLMClient  # type: ignore
    except Exception as exc:  # pragma: no cover - depends on local install
        raise BridgeError(
            "notebooklm-py is not installed. Install with: pip install \"notebooklm-py[browser]\""
        ) from exc

    try:
        return await NotebookLMClient.from_storage()
    except Exception as exc:  # pragma: no cover
        raise BridgeError(
            "NotebookLM authentication not found. Run: notebooklm login"
        ) from exc


def _extract_notebook_id(value: str | None) -> str | None:
    if not value:
        return None
    value = value.strip()
    match = NOTEBOOK_URL_RE.search(value)
    if match:
        return match.group(1)
    # Notebook IDs in shared links are UUID-like; accept explicit raw ids too.
    if re.fullmatch(r"[A-Za-z0-9\-]{8,}", value):
        return value
    return None


async def _list_notebooks() -> list[NotebookRef]:
    client = await _open_client()
    async with client:
        notebooks = await client.notebooks.list()
        results: list[NotebookRef] = []
        for nb in notebooks:
            nb_id = getattr(nb, "id", None)
            title = getattr(nb, "title", None) or getattr(nb, "name", None) or "Untitled"
            if nb_id:
                results.append(NotebookRef(id=str(nb_id), title=str(title)))
        return results


async def _resolve_notebook(selector: str | None, create: bool = False) -> NotebookRef:
    selector = (selector or "").strip()
    if not selector:
        env_default = (os.environ.get("NOTEBOOKLM_DEFAULT_NOTEBOOK") or "").strip()
        selector = env_default
    if not selector:
        raise BridgeError(
            "Notebook selector missing. Pass --notebook, or set NOTEBOOKLM_DEFAULT_NOTEBOOK."
        )

    notebook_id = _extract_notebook_id(selector)
    notebooks = await _list_notebooks()

    if notebook_id:
        for nb in notebooks:
            if nb.id == notebook_id:
                return nb
        raise BridgeError(f"Notebook not found by id/url: {selector}")

    exact = [nb for nb in notebooks if nb.title == selector]
    if len(exact) == 1:
        return exact[0]
    if len(exact) > 1:
        raise BridgeError(f"Multiple notebooks have the exact title: {selector}")

    lower = selector.lower()
    partial = [nb for nb in notebooks if lower in nb.title.lower()]
    if len(partial) == 1:
        return partial[0]
    if len(partial) > 1:
        titles = ", ".join(f"{nb.title} ({nb.id})" for nb in partial[:8])
        raise BridgeError(f"Notebook selector is ambiguous: {selector}. Matches: {titles}")

    if not create:
        raise BridgeError(f"Notebook not found: {selector}")

    client = await _open_client()
    async with client:
        created = await client.notebooks.create(selector)
        nb_id = getattr(created, "id", None)
        title = getattr(created, "title", None) or getattr(created, "name", None) or selector
        if not nb_id:
            raise BridgeError("Notebook creation succeeded but returned no notebook id")
        return NotebookRef(id=str(nb_id), title=str(title))


async def ask_question(notebook: str | None, question: str, conversation_id: str | None = None) -> AskOutput:
    nb = await _resolve_notebook(notebook)
    client = await _open_client()
    async with client:
        result = await client.chat.ask(nb.id, question, conversation_id=conversation_id)
        answer = getattr(result, "answer", None)
        if not answer:
            answer = str(result)
        refs: list[dict[str, Any]] = []
        for ref in getattr(result, "references", []) or []:
            refs.append(
                {
                    "citation_number": getattr(ref, "citation_number", None),
                    "source_id": getattr(ref, "source_id", None),
                    "quote": getattr(ref, "quote", None),
                    "start_index": getattr(ref, "start_index", None),
                    "end_index": getattr(ref, "end_index", None),
                }
            )
        return AskOutput(
            notebook_id=nb.id,
            notebook_title=nb.title,
            question=question,
            answer=str(answer).strip(),
            conversation_id=getattr(result, "conversation_id", None),
            references=refs or None,
        )


def _call_notebooklm_cli(args: list[str]) -> subprocess.CompletedProcess[str]:
    cli = os.environ.get("NOTEBOOKLM_PY_CLI", "notebooklm")
    return subprocess.run([cli, *args], capture_output=True, text=True)


def _run_cli_import(notebook_id: str, source: str) -> str:
    proc = _call_notebooklm_cli(["use", notebook_id])
    if proc.returncode != 0:
        details = proc.stderr.strip() or proc.stdout.strip() or f"exit={proc.returncode}"
        raise BridgeError(f"Failed to select notebook via CLI: {details}")

    proc = _call_notebooklm_cli(["source", "add", source])
    if proc.returncode != 0:
        details = proc.stderr.strip() or proc.stdout.strip() or f"exit={proc.returncode}"
        raise BridgeError(f"Failed to import source via CLI: {details}")
    return proc.stdout.strip() or f"Imported source into notebook {notebook_id}"


async def import_source(notebook: str | None, source: str, source_type: str | None = None) -> str:
    nb = await _resolve_notebook(notebook, create=False)
    path = Path(source).expanduser()
    if source_type == "url" or (source_type is None and re.match(r"https?://", source)):
        client = await _open_client()
        async with client:
            add_url = getattr(client.sources, "add_url", None)
            if callable(add_url):
                await add_url(nb.id, source, wait=True)
                return f"Imported URL into NotebookLM: {nb.title} ({nb.id})"
        return _run_cli_import(nb.id, source)

    if source_type == "text":
        text_value = source if source != "-" else sys.stdin.read()
        client = await _open_client()
        async with client:
            for method_name in ("add_text", "add_markdown", "add_plain_text"):
                method = getattr(client.sources, method_name, None)
                if callable(method):
                    await method(nb.id, text_value)
                    return f"Imported text into NotebookLM: {nb.title} ({nb.id})"
        temp = Path(os.environ.get("TMPDIR", os.environ.get("TEMP", "/tmp"))) / "notebooklm_bridge_import.md"
        temp.write_text(text_value, encoding="utf-8")
        return _run_cli_import(nb.id, str(temp))

    if path.exists():
        client = await _open_client()
        async with client:
            for method_name in ("add_file", "add_local_file", "add_path"):
                method = getattr(client.sources, method_name, None)
                if callable(method):
                    await method(nb.id, str(path), wait=True)
                    return f"Imported file into NotebookLM: {nb.title} ({nb.id})"
        return _run_cli_import(nb.id, str(path))

    raise BridgeError(f"Source not found or unsupported: {source}")


async def create_notebook(title: str) -> NotebookRef:
    return await _resolve_notebook(title, create=True)


async def ensure_notebook(title: str) -> NotebookRef:
    return await _resolve_notebook(title, create=True)


def _print_json(data: Any) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Bridge notebooklm-py to Claude/Obsidian workflows")
    sub = parser.add_subparsers(dest="cmd", required=True)

    ask = sub.add_parser("ask", help="Ask a NotebookLM question")
    ask.add_argument("--notebook")
    ask.add_argument("--question", required=True)
    ask.add_argument("--conversation-id")
    ask.add_argument("--format", choices=["text", "json"], default="text")

    imp = sub.add_parser("import", help="Import a file/url/text into a NotebookLM notebook")
    imp.add_argument("--notebook")
    imp.add_argument("--file", dest="source", required=True)
    imp.add_argument("--type", choices=["auto", "file", "url", "text"], default="auto")
    imp.add_argument("--format", choices=["text", "json"], default="text")

    ls = sub.add_parser("list-notebooks", help="List available notebooks")
    ls.add_argument("--format", choices=["text", "json"], default="text")

    create = sub.add_parser("create-notebook", help="Create a notebook")
    create.add_argument("--title", required=True)
    create.add_argument("--format", choices=["text", "json"], default="text")

    ensure = sub.add_parser("ensure-notebook", help="Resolve notebook or create by title if missing")
    ensure.add_argument("--title", required=True)
    ensure.add_argument("--format", choices=["text", "json"], default="text")

    return parser


async def _main_async(args: argparse.Namespace) -> int:
    try:
        if args.cmd == "ask":
            result = await ask_question(args.notebook, args.question, args.conversation_id)
            if args.format == "json":
                _print_json(result.__dict__)
            else:
                print(result.answer)
            return 0

        if args.cmd == "import":
            source_type = None if args.type == "auto" else args.type
            message = await import_source(args.notebook, args.source, source_type)
            if args.format == "json":
                _print_json({"ok": True, "message": message})
            else:
                print(message)
            return 0

        if args.cmd == "list-notebooks":
            notebooks = await _list_notebooks()
            if args.format == "json":
                _print_json([nb.__dict__ for nb in notebooks])
            else:
                for nb in notebooks:
                    print(f"{nb.title}\t{nb.id}")
            return 0

        if args.cmd == "create-notebook":
            nb = await create_notebook(args.title)
            if args.format == "json":
                _print_json(nb.__dict__)
            else:
                print(f"{nb.title}\t{nb.id}")
            return 0

        if args.cmd == "ensure-notebook":
            nb = await ensure_notebook(args.title)
            if args.format == "json":
                _print_json(nb.__dict__)
            else:
                print(f"{nb.title}\t{nb.id}")
            return 0

        raise BridgeError(f"Unknown command: {args.cmd}")
    except BridgeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    raise SystemExit(asyncio.run(_main_async(args)))


if __name__ == "__main__":
    main()
