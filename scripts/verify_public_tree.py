#!/usr/bin/env python3
"""Verify that the tracked release tree contains only publishable material."""

import argparse
import re
import subprocess
from pathlib import Path


ALLOWED_TOP_LEVEL = {
    ".gitattributes",
    ".gitignore",
    "README.md",
    "README.zh-CN.md",
    "README.de.md",
    "LICENSE",
    "CITATION.cff",
    "CHANGELOG.md",
    "CONTRIBUTING.md",
    "editions",
    "shared",
    "pdf",
    "scripts",
    "tests",
    "checksums.txt",
}

TEXT_SUFFIXES = {".cff", ".csv", ".json", ".md", ".py", ".txt"}
TEXT_FILENAMES = {".gitattributes", ".gitignore", "LICENSE"}
SENSITIVE_LITERALS = [
    ("notebook-app path", "Good" + "notes"),
    ("excluded record name", "项目" + "开源" + "记录.md"),
    ("excluded record name", "大公司" + "开源贡献" + "简历素材.md"),
    ("private project directory", "nietzsche-" + "zarathustra-analysis"),
]
SENSITIVE_REGEXES = [
    (
        "absolute local path",
        re.compile(r"/" + r"Users/" + r"[^\s<>'\"]+"),
    ),
    (
        "Windows user path",
        re.compile(r"[A-Za-z]:\\" + r"Users\\" + r"[^\s<>'\"]+"),
    ),
    (
        "email address",
        re.compile(r"(?<![\w.+-])[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}"),
    ),
    (
        "GitHub token",
        re.compile(r"(?:ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})"),
    ),
    (
        "API token",
        re.compile(r"(?<![A-Za-z0-9])sk-[A-Za-z0-9_-]{20,}"),
    ),
]


def is_forbidden_path(relative_path: Path) -> bool:
    lowered_parts = [part.lower() for part in relative_path.parts]
    name = relative_path.name.lower()
    if any(
        part in {"__pycache__", ".pytest_cache", "editorial", "private"}
        for part in lowered_parts
    ):
        return True
    if name == ".ds_store" or name.startswith(".env"):
        return True
    if name.endswith((".pyc", ".pyo", ".pem", ".key", ".log")):
        return True
    if name in {"id_rsa", "id_ed25519"}:
        return True
    if re.match(r"^(credentials?|secrets?)([._-]|$)", name):
        return True
    return bool(re.match(r"^task-\d+-(review|report).*\.md$", name))


def is_text_path(relative_path: Path) -> bool:
    return (
        relative_path.suffix.lower() in TEXT_SUFFIXES
        or relative_path.name in TEXT_FILENAMES
    )


def scan_text(relative_path: Path, text: str) -> list[str]:
    errors: list[str] = []
    folded = text.casefold()
    for label, literal in SENSITIVE_LITERALS:
        if literal.casefold() in folded:
            errors.append(f"Sensitive {label} in {relative_path.as_posix()}")
    for label, pattern in SENSITIVE_REGEXES:
        if pattern.search(text):
            errors.append(f"Sensitive {label} in {relative_path.as_posix()}")
    return errors


def tracked_paths_from_git(root: Path) -> tuple[list[Path], list[str]]:
    result = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z"],
        check=False,
        capture_output=True,
    )
    if result.returncode != 0:
        detail = result.stderr.decode("utf-8", errors="replace").strip()
        return [], [f"Cannot enumerate tracked files: {detail or 'git failed'}"]
    try:
        names = result.stdout.decode("utf-8").split("\0")
    except UnicodeDecodeError as exception:
        return [], [f"Tracked path list is not UTF-8: {exception}"]
    return [Path(name) for name in names if name], []


def verify_public_tree(
    root: Path, tracked_paths: list[Path] | None = None
) -> list[str]:
    """Return reader-facing release-tree errors."""

    errors: list[str] = []
    if tracked_paths is None:
        tracked_paths, git_errors = tracked_paths_from_git(root)
        errors.extend(git_errors)
    for relative_path in tracked_paths:
        if is_forbidden_path(relative_path):
            errors.append(f"Forbidden tracked path: {relative_path.as_posix()}")
        top_level = relative_path.parts[0] if relative_path.parts else ""
        if top_level not in ALLOWED_TOP_LEVEL:
            errors.append(
                f"Unexpected top-level path: {relative_path.as_posix()}"
            )
        path = root / relative_path
        if path.is_symlink():
            errors.append(
                f"Tracked symlink is not allowed: {relative_path.as_posix()}"
            )
            continue
        if not path.is_file():
            errors.append(
                f"Missing tracked path: {relative_path.as_posix()}"
            )
            continue
        if is_text_path(relative_path):
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                errors.append(
                    f"Tracked text file is not UTF-8: {relative_path.as_posix()}"
                )
            else:
                errors.extend(scan_text(relative_path, text))
    return errors


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        type=Path,
        default=Path.cwd(),
        help="repository root (default: current directory)",
    )
    return parser.parse_args()


def main() -> int:
    arguments = parse_arguments()
    errors = verify_public_tree(arguments.root.resolve())
    if errors:
        for error in errors:
            print(error)
        return 1
    print("Public tree verification passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
