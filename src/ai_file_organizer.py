"""Safely organize files by type and modification date."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

try:
    from rich.console import Console
    from rich.table import Table
except ImportError:  # Keep a useful error if the package is run before installation.
    Console = None  # type: ignore[assignment,misc]
    Table = None  # type: ignore[assignment,misc]


@dataclass(frozen=True)
class PlannedFile:
    """A source and its proposed destination, before any filesystem changes."""

    source: Path
    destination: Path


def category_for(path: Path) -> str:
    """Return a human-readable category based on a file's extension."""
    extension = path.suffix.lower()
    groups = {
        "Images": {".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".heic", ".bmp", ".tiff"},
        "Documents": {".pdf", ".doc", ".docx", ".odt", ".rtf", ".txt", ".md", ".csv", ".xls", ".xlsx", ".ppt", ".pptx"},
        "Audio": {".mp3", ".wav", ".flac", ".m4a", ".aac", ".ogg"},
        "Video": {".mp4", ".mov", ".mkv", ".avi", ".webm", ".wmv"},
        "Archives": {".zip", ".tar", ".gz", ".bz2", ".7z", ".rar", ".xz"},
        "Code": {".py", ".js", ".ts", ".java", ".c", ".cpp", ".go", ".rs", ".html", ".css", ".json", ".yaml", ".yml"},
        "Applications": {".exe", ".msi", ".dmg", ".app", ".deb", ".rpm", ".apk"},
    }
    return next((name for name, extensions in groups.items() if extension in extensions), "Other")


def unique_path(path: Path) -> Path:
    """Choose a free path, adding a numeric suffix when needed."""
    if not path.exists():
        return path
    for number in range(1, 100_000):
        candidate = path.with_name(f"{path.stem} ({number}){path.suffix}")
        if not candidate.exists():
            return candidate
    raise RuntimeError(f"Could not find a free filename for {path}")


def plan_files(root: Path, mode: str = "type-date") -> list[PlannedFile]:
    """Build a stable plan without changing files or following directory links."""
    root = root.resolve()
    if not root.is_dir():
        raise ValueError(f"Not a directory: {root}")
    plan: list[PlannedFile] = []
    # Snapshot only the top level: nested folders are treated as already organized.
    for source in sorted(root.iterdir(), key=lambda p: p.name.casefold()):
        if not source.is_file() or source.is_symlink():
            continue
        modified = datetime.fromtimestamp(source.stat().st_mtime).strftime("%Y-%m")
        category = category_for(source)
        parts = {"type": [category], "date": [modified], "type-date": [category, modified]}[mode]
        destination = root.joinpath(*parts, source.name)
        plan.append(PlannedFile(source, unique_path(destination)))
    return plan


def clean_name(name: str, extension: str) -> str:
    """Sanitize a model response into a safe filename, preserving extension."""
    # Models sometimes return quotes, paths, or the extension despite instructions.
    name = Path(name.strip().strip("\"'` ")).name
    if extension and name.casefold().endswith(extension.casefold()):
        name = name[: -len(extension)]
    name = re.sub(r"[<>:\"/\\|?*\x00-\x1f]", " ", name)
    name = re.sub(r"\s+", " ", name).strip(" .")
    if not name or name in {".", ".."}:
        raise ValueError("The naming service returned an empty or invalid filename")
    return name[:160] + extension


def suggest_name(path: Path, provider: str, model: str, endpoint: str, api_key: str | None = None) -> str:
    """Ask an Ollama or OpenAI-compatible chat endpoint for a readable filename."""
    extension = path.suffix
    prompt = (
        "Suggest a concise, readable filename based only on this existing filename. "
        "Return only the new filename without its extension. Preserve meaning; do not invent details.\n"
        f"Filename: {path.stem}"
    )
    if provider == "ollama":
        url = endpoint.rstrip("/") + "/api/chat"
        payload = {"model": model, "stream": False, "messages": [{"role": "user", "content": prompt}]}
    else:
        url = endpoint.rstrip("/") + "/chat/completions"
        payload = {"model": model, "messages": [{"role": "user", "content": prompt}], "temperature": 0.2}
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    request = urllib.request.Request(url, data=json.dumps(payload).encode(), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            result = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Naming service request failed: {exc}") from exc
    try:
        text = result["message"]["content"] if provider == "ollama" else result["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise RuntimeError("Naming service returned an unexpected response") from exc
    return clean_name(str(text), extension)


def render_plan(plan: list[PlannedFile]) -> None:
    """Print the plan with Rich when installed, otherwise use plain text."""
    if Console is None or Table is None:
        for item in plan:
            print(f"{item.source.name}  ->  {item.destination}")
        return
    table = Table(title="Organization plan", show_lines=False)
    table.add_column("Current name", style="cyan")
    table.add_column("Destination", style="green")
    for item in plan:
        table.add_row(item.source.name, str(item.destination))
    Console().print(table)


def apply_plan(plan: list[PlannedFile]) -> tuple[int, list[str]]:
    """Move planned files, safely resolving collisions at execution time."""
    moved = 0
    errors: list[str] = []
    for item in plan:
        try:
            item.destination.parent.mkdir(parents=True, exist_ok=True)
            destination = unique_path(item.destination)
            shutil.move(str(item.source), str(destination))
            moved += 1
        except OSError as exc:
            errors.append(f"{item.source}: {exc}")
    return moved, errors


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Safely organize a directory by file type and date.")
    parser.add_argument("directory", type=Path, help="Directory to scan (only top-level files are organized)")
    parser.add_argument("--by", choices=("type-date", "type", "date"), default="type-date", help="Folder layout (default: type-date)")
    parser.add_argument("--apply", action="store_true", help="Perform the planned moves; without this, the command is a dry run")
    parser.add_argument("--dry-run", action="store_true", help="Show the plan without changing files (default)")
    parser.add_argument("--rename", action="store_true", help="Use an LLM to suggest cleaner filenames")
    parser.add_argument("--provider", choices=("ollama", "openai-compatible"), default="ollama")
    parser.add_argument("--model", default="llama3.2", help="Model name for the selected provider")
    parser.add_argument("--endpoint", default=None, help="API base URL (Ollama defaults to localhost:11434; compatible API defaults to api.openai.com/v1)")
    parser.add_argument("--api-key-env", default="OPENAI_API_KEY", help="Environment variable containing API key for OpenAI-compatible services")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    endpoint = args.endpoint or ("http://localhost:11434" if args.provider == "ollama" else "https://api.openai.com/v1")
    api_key = os.environ.get(args.api_key_env) if args.provider == "openai-compatible" else None
    if args.rename and args.provider == "openai-compatible" and not api_key:
        print(f"Missing API key: set {args.api_key_env} or use --provider ollama", file=sys.stderr)
        return 2
    try:
        plan = plan_files(args.directory, args.by)
        if args.rename:
            renamed: list[PlannedFile] = []
            for item in plan:
                name = suggest_name(item.source, args.provider, args.model, endpoint, api_key)
                renamed.append(PlannedFile(item.source, unique_path(item.destination.with_name(name))))
            plan = renamed
    except (ValueError, RuntimeError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    if not plan:
        print("No top-level files found to organize.")
        return 0
    render_plan(plan)
    if not args.apply or args.dry_run:
        print(f"Dry run: {len(plan)} file(s) shown. Add --apply to move them.")
        return 0
    moved, errors = apply_plan(plan)
    print(f"Moved {moved} file(s).")
    for error in errors:
        print(f"Error: {error}", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
