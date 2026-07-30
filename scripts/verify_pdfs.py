#!/usr/bin/env python3
"""Verify the trilingual PDFs against their Markdown sources and book metadata."""

from __future__ import annotations

import argparse
import re
import unicodedata
from pathlib import Path

from pypdf import PdfReader

try:
    from scripts.build_pdf import (
        BOOKS,
        DEFAULT_OUTPUTS,
        BookConfig,
        get_book_config,
        plain_heading,
    )
except ModuleNotFoundError:
    from build_pdf import (  # type: ignore
        BOOKS,
        DEFAULT_OUTPUTS,
        BookConfig,
        get_book_config,
        plain_heading,
    )


PROJECT_ROOT = Path(__file__).resolve().parent.parent
H1_PATTERN = re.compile(r"^#\s+(.+)$", re.MULTILINE)
MARKDOWN_HTTP_LINK_PATTERN = re.compile(
    r"\[[^\]\n]+\]\((https?://[^)\s]+)\)"
)


def normalized_text(value: str) -> str:
    value = unicodedata.normalize("NFKC", value)
    value = value.replace("\u00ad", "")
    return re.sub(r"\s+", "", value)


def markdown_h1_titles(markdown: str) -> list[str]:
    return [plain_heading(title) for title in H1_PATTERN.findall(markdown)]


def flatten_outline(items) -> list:
    flattened = []
    for item in items or []:
        if isinstance(item, list):
            flattened.extend(flatten_outline(item))
        else:
            flattened.append(item)
    return flattened


def link_annotation_count(reader: PdfReader) -> int:
    count = 0
    for page in reader.pages:
        for reference in page.get("/Annots", []) or []:
            annotation = reference.get_object()
            if str(annotation.get("/Subtype", "")) == "/Link":
                count += 1
    return count


def external_uri_targets(reader: PdfReader) -> set[str]:
    targets: set[str] = set()
    for page in reader.pages:
        for reference in page.get("/Annots", []) or []:
            annotation = reference.get_object()
            if str(annotation.get("/Subtype", "")) != "/Link":
                continue
            action_reference = annotation.get("/A")
            if action_reference is None:
                continue
            action = action_reference.get_object()
            if str(action.get("/S", "")) != "/URI":
                continue
            uri = action.get("/URI")
            if uri:
                targets.add(str(uri))
    return targets


def verify_pdf(
    pdf_path: Path, markdown_path: Path, config: BookConfig
) -> list[str]:
    errors: list[str] = []
    if not pdf_path.is_file():
        return [f"Missing PDF: {pdf_path}"]
    if not markdown_path.is_file():
        return [f"Missing Markdown source: {markdown_path}"]

    try:
        reader = PdfReader(pdf_path)
    except Exception as exception:
        return [f"Cannot open PDF {pdf_path}: {exception}"]

    if reader.is_encrypted:
        errors.append("PDF is encrypted")
        return errors
    try:
        page_count = len(reader.pages)
    except Exception as exception:
        return [f"Cannot read PDF page tree: {exception}"]
    if page_count < 2:
        errors.append(f"PDF has fewer than two pages: {page_count}")

    try:
        metadata = reader.metadata
    except Exception as exception:
        metadata = None
        errors.append(f"Cannot read PDF metadata: {exception}")
    title = getattr(metadata, "title", "") or ""
    subject = getattr(metadata, "subject", "") or ""
    if title != config.title:
        errors.append(
            f"PDF title mismatch: expected {config.title!r}, found {title!r}"
        )
    if subject != config.subject:
        errors.append(
            "PDF subject mismatch: "
            f"expected {config.subject!r}, found {subject!r}"
        )

    if page_count:
        try:
            first_box = reader.pages[0].mediabox
            width = float(first_box.width)
            height = float(first_box.height)
        except Exception as exception:
            errors.append(f"Cannot read PDF page size: {exception}")
        else:
            if abs(width - 595.276) > 1 or abs(height - 841.89) > 1:
                errors.append(
                    f"PDF page size is not A4: {width:.2f} x {height:.2f} points"
                )

    extracted_pages: list[str] = []
    for index in range(page_count):
        try:
            extracted_pages.append(reader.pages[index].extract_text() or "")
        except Exception as exception:
            extracted_pages.append("")
            errors.append(
                f"Cannot extract text from page {index + 1}: {exception}"
            )
    sample_indexes = (
        sorted({0, page_count // 2, page_count - 1}) if page_count else []
    )
    for index in sample_indexes:
        if not extracted_pages[index].strip():
            errors.append(f"Sampled page {index + 1} has no searchable text")

    extracted = normalized_text("\n".join(extracted_pages))
    markdown = markdown_path.read_text(encoding="utf-8")
    headings = markdown_h1_titles(markdown)
    for heading in headings:
        if normalized_text(heading) not in extracted:
            errors.append(f"H1 title missing from PDF text: {heading}")

    try:
        outline_items = flatten_outline(reader.outline)
    except Exception as exception:
        outline_items = []
        errors.append(f"Cannot read PDF outline: {exception}")
    outline_titles = [
        normalized_text(str(getattr(item, "title", item))) for item in outline_items
    ]
    if len(outline_items) < len(headings):
        errors.append(
            f"Outline covers {len(outline_items)} entries for {len(headings)} H1 titles"
        )
    for heading in headings:
        if normalized_text(heading) not in outline_titles:
            errors.append(f"H1 title missing from PDF outline: {heading}")

    markdown_targets = set(MARKDOWN_HTTP_LINK_PATTERN.findall(markdown))
    try:
        pdf_targets = external_uri_targets(reader)
    except Exception as exception:
        pdf_targets = set()
        errors.append(f"Cannot read PDF link annotations: {exception}")
    missing_targets = sorted(markdown_targets - pdf_targets)
    unexpected_targets = sorted(pdf_targets - markdown_targets)
    if missing_targets:
        errors.append(
            "PDF is missing external URI targets from Markdown: "
            + ", ".join(missing_targets)
        )
    if unexpected_targets:
        errors.append(
            "PDF has unexpected external URI targets: "
            + ", ".join(unexpected_targets)
        )

    return errors


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=PROJECT_ROOT)
    parser.add_argument(
        "--language", action="append", choices=sorted(BOOKS), help="language to verify"
    )
    return parser.parse_args()


def main() -> int:
    arguments = parse_args()
    root = arguments.root.resolve()
    languages = arguments.language or list(BOOKS)
    failures = 0
    for language in languages:
        config = get_book_config(language)
        markdown = root / "editions" / language / "complete-analysis.md"
        pdf = (
            root / DEFAULT_OUTPUTS[language].relative_to(PROJECT_ROOT)
            if root != PROJECT_ROOT
            else DEFAULT_OUTPUTS[language]
        )
        errors = verify_pdf(pdf, markdown, config)
        if errors:
            failures += len(errors)
            for error in errors:
                print(f"{language}: {error}")
        else:
            reader = PdfReader(pdf)
            print(
                f"{language}: PDF verification passed "
                f"({len(reader.pages)} pages, {link_annotation_count(reader)} links)"
            )
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
