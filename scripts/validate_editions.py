"""Check edition files against the manifest and heading crosswalk without mutating them."""

import argparse
import csv
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Optional
from urllib.parse import urlsplit


HEADING_PATTERN = re.compile(r"^(#{1,3})\s+(.+)$")
HEADING_ID_PATTERN = re.compile(
    r"^(#{1,3})\s+(.+?)(?:\s+\{#([A-Za-z0-9][A-Za-z0-9_.:-]*)\})?\s*$"
)
MARKDOWN_LINK_PATTERN = re.compile(r"\[[^\]]*\]\(([^)\n]*)(\))?")
REQUIRED_CROSSWALK_COLUMNS = {"id", "module", "level", "zh-CN", "en", "de"}
DEFAULT_HAN_LIMITS = {"en": 200, "de": 200}


def load_manifest(root: Path) -> dict:
    return json.loads((root / "shared" / "edition-manifest.json").read_text("utf-8"))


def extract_headings(markdown: str) -> list[tuple[int, str]]:
    return [
        (len(match.group(1)), match.group(2).strip())
        for line in markdown.splitlines()
        if (match := re.match(r"^(#{1,3})\s+(.+)$", line))
    ]


def count_han(markdown: str) -> int:
    return len(re.findall(r"[\u3400-\u4dbf\u4e00-\u9fff]", markdown))


def relative_path(root: Path, path: Path) -> str:
    return path.relative_to(root).as_posix()


def load_crosswalk(root: Path, language: str) -> tuple[dict[str, list[dict[str, str]]], list[str]]:
    crosswalk_path = root / "shared" / "heading-crosswalk.csv"
    if not crosswalk_path.is_file():
        return {}, [f"Missing heading crosswalk: {relative_path(root, crosswalk_path)}"]

    with crosswalk_path.open(encoding="utf-8", newline="") as file_handle:
        reader = csv.DictReader(file_handle)
        fieldnames = set(reader.fieldnames or [])
        missing_columns = REQUIRED_CROSSWALK_COLUMNS - fieldnames
        if missing_columns:
            return {}, [
                "Heading crosswalk is missing columns: "
                + ", ".join(sorted(missing_columns))
            ]
        rows = list(reader)

    expected_by_module: dict[str, list[dict[str, str]]] = defaultdict(list)
    errors: list[str] = []
    seen_ids: set[str] = set()
    for line_number, row in enumerate(rows, start=2):
        identifier = (row.get("id") or "").strip()
        if not identifier:
            errors.append(f"Heading crosswalk has an empty ID at line {line_number}")
            continue
        if identifier in seen_ids:
            errors.append(f"Duplicate heading ID '{identifier}' in heading crosswalk at line {line_number}")
        seen_ids.add(identifier)
        title = (row.get(language) or "").strip()
        if title:
            expected_by_module[(row.get("module") or "").strip()].append(
                {
                    "id": identifier,
                    "level": (row.get("level") or "").strip(),
                    "title": title,
                }
            )
    return expected_by_module, errors


def malformed_links(markdown: str, display_path: str) -> list[str]:
    errors: list[str] = []
    for line_number, line in enumerate(markdown.splitlines(), start=1):
        for match in MARKDOWN_LINK_PATTERN.finditer(line):
            url = match.group(1).strip()
            if not url.startswith(("http:", "https:")):
                continue
            try:
                parsed = urlsplit(url)
            except ValueError:
                parsed = None
            if (
                not match.group(2)
                or parsed is None
                or parsed.scheme not in {"http", "https"}
                or not parsed.netloc
                or any(character.isspace() for character in url)
            ):
                errors.append(
                    f"Malformed HTTP(S) Markdown link in {display_path}:{line_number}: {url}"
                )
    return errors


def validate_module(
    path: Path,
    display_path: str,
    expected_headings: list[dict[str, str]],
    han_limit: Optional[int],
    seen_ids: set[str],
) -> list[str]:
    markdown = path.read_text(encoding="utf-8")
    headings = extract_headings(markdown)
    errors: list[str] = []

    if not headings:
        errors.append(f"Missing heading in {display_path}")
    if len(headings) != len(expected_headings):
        errors.append(
            f"Heading count mismatch for {display_path}: expected {len(expected_headings)}, found {len(headings)}"
        )

    for index, (level, raw_title) in enumerate(headings):
        match = HEADING_ID_PATTERN.match("#" * level + " " + raw_title)
        title = raw_title
        identifier = None
        if match:
            title = match.group(2).strip()
            identifier = match.group(3)
        if identifier:
            if identifier in seen_ids:
                line_number = next(
                    number
                    for number, line in enumerate(markdown.splitlines(), start=1)
                    if line == "#" * level + " " + raw_title
                )
                errors.append(
                    f"Duplicate heading ID '{identifier}' in {display_path}:{line_number}"
                )
            seen_ids.add(identifier)
        if index < len(expected_headings):
            expected = expected_headings[index]
            if str(level) != expected["level"] or title != expected["title"]:
                errors.append(
                    f"Heading mismatch for {display_path} at position {index + 1}: "
                    f"expected H{expected['level']} '{expected['title']}', "
                    f"found H{level} '{title}'"
                )

    if han_limit is not None:
        han_count = count_han(markdown)
        if han_count > han_limit:
            errors.append(
                f"Untranslated Han text in {display_path}: {han_count} characters (limit {han_limit})"
            )
    errors.extend(malformed_links(markdown, display_path))
    return errors


def validate_language(
    root: Path,
    language: str,
    allow_partial: bool = False,
) -> list[str]:
    """Return stable reader-facing structural errors for one edition."""
    manifest = load_manifest(root)
    if language not in manifest["languages"]:
        return [f"Unsupported language: {language}"]

    expected_by_module, errors = load_crosswalk(root, language)
    configured_limits = manifest.get("validation", {}).get("max_han_characters", {})
    han_limit = configured_limits.get(language, DEFAULT_HAN_LIMITS.get(language))
    chapters = root / "editions" / language / "chapters"
    seen_ids: set[str] = set()

    for module in manifest["modules"]:
        module_path = chapters / module
        display_path = relative_path(root, module_path)
        if not module_path.is_file():
            if not allow_partial:
                errors.append(f"Missing module: {display_path}")
            continue
        errors.extend(
            validate_module(
                module_path,
                display_path,
                expected_by_module.get(module, []),
                han_limit,
                seen_ids,
            )
        )

    aggregate_path = root / "editions" / language / manifest["aggregate"]
    if not allow_partial and not aggregate_path.is_file():
        errors.append(f"Missing aggregate: {relative_path(root, aggregate_path)}")
    return errors


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate edition structure without changing repository files."
    )
    parser.add_argument(
        "--root", type=Path, default=Path.cwd(), help="repository root (default: cwd)"
    )
    parser.add_argument(
        "--language",
        action="append",
        help="language to validate; may be supplied more than once",
    )
    parser.add_argument(
        "--allow-partial",
        action="store_true",
        help="allow absent future modules and skip aggregate validation",
    )
    return parser.parse_args()


def main() -> int:
    arguments = parse_arguments()
    root = arguments.root.resolve()
    manifest = load_manifest(root)
    languages = arguments.language or manifest["languages"]
    errors: list[str] = []
    for language in languages:
        language_errors = validate_language(root, language, arguments.allow_partial)
        errors.extend(f"{language}: {error}" for error in language_errors)
    if errors:
        print("\n".join(errors))
        return 1
    print("Edition validation passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
