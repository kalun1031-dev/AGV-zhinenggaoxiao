#!/usr/bin/env python3
"""Repository checks that do not require robot hardware or third-party packages."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote


ROOT = Path(__file__).resolve().parents[1]
REQUIRED = [
    "README.md",
    "LICENSE",
    "CITATION.cff",
    "CONTRIBUTING.md",
    "SECURITY.md",
    "docs/SYSTEM_ARCHITECTURE.md",
    "docs/REPRODUCIBILITY.md",
    "docs/API_PROTOCOL.md",
    "docs/MODEL_AND_DATA_CARD.md",
    "docs/EXPERIMENT_PROTOCOL.md",
    "nano_workspace/nano_agent.py",
    "nano_workspace/voice_agent.py",
    "nano_workspace/trt_yolo_server.py",
    "nano_workspace/models/robocom_v2_best.onnx",
    "nano_workspace/models/coco.names",
]

TEXT_SUFFIXES = {
    ".c", ".cc", ".cfg", ".cff", ".cmake", ".conf", ".cpp", ".css",
    ".h", ".hpp", ".html", ".ini", ".js", ".json", ".md", ".ps1",
    ".py", ".sh", ".toml", ".txt", ".xml", ".yaml", ".yml",
}
IGNORED_PARTS = {".git", "__pycache__", "build"}
MAX_TEXT_SIZE = 5 * 1024 * 1024

SECRET_PATTERNS = {
    "private key": re.compile(r"-----BEGIN (?:OPENSSH|RSA|EC|DSA) PRIVATE KEY-----"),
    "OpenAI-style key": re.compile(r"\bsk-[A-Za-z0-9_-]{32,}\b"),
    "GitHub token": re.compile(r"\bgh[oprsu]_[A-Za-z0-9]{30,}\b"),
    "AWS access key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
}

MARKDOWN_LINK = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")


def tracked_text_files() -> list[Path]:
    files = []
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(part in IGNORED_PARTS for part in path.parts):
            continue
        if path.suffix.lower() not in TEXT_SUFFIXES or path.stat().st_size > MAX_TEXT_SIZE:
            continue
        files.append(path)
    return files


def check_required(errors: list[str]) -> None:
    for relative in REQUIRED:
        if not (ROOT / relative).is_file():
            errors.append(f"missing required file: {relative}")


def check_secrets(files: list[Path], errors: list[str]) -> None:
    for path in files:
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError as exc:
            errors.append(f"cannot read {path.relative_to(ROOT)}: {exc}")
            continue
        for name, pattern in SECRET_PATTERNS.items():
            if pattern.search(text):
                errors.append(f"possible {name}: {path.relative_to(ROOT)}")


def check_markdown_links(files: list[Path], errors: list[str]) -> None:
    for path in files:
        if path.suffix.lower() != ".md":
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for raw_target in MARKDOWN_LINK.findall(text):
            target = raw_target.strip().split()[0].strip("<>")
            if not target or target.startswith(("#", "http://", "https://", "mailto:")):
                continue
            target = unquote(target.split("#", 1)[0].split("?", 1)[0])
            if not target:
                continue
            resolved = (path.parent / target).resolve()
            try:
                resolved.relative_to(ROOT)
            except ValueError:
                errors.append(f"link escapes repository: {path.relative_to(ROOT)} -> {target}")
                continue
            if not resolved.exists():
                errors.append(f"broken relative link: {path.relative_to(ROOT)} -> {target}")


def check_pose_json(errors: list[str]) -> None:
    pose_dir = ROOT / "pose_presets"
    if not pose_dir.is_dir():
        errors.append("missing pose_presets directory")
        return
    for path in sorted(pose_dir.glob("*.json")):
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"invalid pose JSON {path.name}: {exc}")
            continue
        if not isinstance(value, (dict, list)):
            errors.append(f"pose JSON must be object or list: {path.name}")


def main() -> int:
    errors: list[str] = []
    files = tracked_text_files()
    check_required(errors)
    check_secrets(files, errors)
    check_markdown_links(files, errors)
    check_pose_json(errors)

    if errors:
        print("Repository quality check failed:")
        for error in errors:
            print(f"- {error}")
        return 1

    print(f"Repository quality check passed ({len(files)} text files scanned).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
