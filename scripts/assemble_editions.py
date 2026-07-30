"""Assemble each edition's ordered Markdown modules into one document."""

import argparse
import json
from pathlib import Path


def load_manifest(root: Path) -> dict:
    return json.loads((root / "shared" / "edition-manifest.json").read_text("utf-8"))


def assemble_language(root: Path, language: str) -> Path:
    manifest = load_manifest(root)
    if language not in manifest["languages"]:
        raise ValueError(f"Unsupported language: {language}")
    chapter_dir = root / "editions" / language / "chapters"
    source_paths = [chapter_dir / name for name in manifest["modules"]]
    for source_path in source_paths:
        if not source_path.is_file():
            raise FileNotFoundError(source_path)
    rendered = "\n\n---\n\n".join(
        path.read_text(encoding="utf-8").rstrip() for path in source_paths
    ) + "\n"
    output = root / "editions" / language / manifest["aggregate"]
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(rendered, encoding="utf-8")
    return output


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Assemble ordered Markdown modules into complete editions."
    )
    parser.add_argument(
        "--root", type=Path, default=Path.cwd(), help="repository root (default: cwd)"
    )
    parser.add_argument(
        "--language",
        action="append",
        help="language to assemble; may be supplied more than once",
    )
    return parser.parse_args()


def main() -> int:
    arguments = parse_arguments()
    root = arguments.root.resolve()
    manifest = load_manifest(root)
    languages = arguments.language or manifest["languages"]
    for language in languages:
        print(assemble_language(root, language))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
