import importlib.util
import os
import tempfile
import time
import unittest
from pathlib import Path


PDF_DEPS_AVAILABLE = all(
    importlib.util.find_spec(name) is not None for name in ("reportlab", "pypdf")
)


@unittest.skipUnless(PDF_DEPS_AVAILABLE, "PDF runtime dependencies are unavailable")
class BuildPdfTests(unittest.TestCase):
    def test_quote_box_does_not_double_explicit_line_breaks(self) -> None:
        from scripts.build_pdf import (
            get_book_config,
            make_styles,
            quote_box,
            register_fonts,
        )

        config = get_book_config("de")
        fonts = register_fonts(config)
        styles = make_styles(config, fonts)

        box = quote_box(
            ["erste Zeile<br>", "zweite Zeile"],
            styles["quote"],
            fonts,
            400,
        )
        paragraph = box._cellvalues[0][0]

        self.assertEqual(paragraph.text, "erste Zeile<br/>zweite Zeile")

    def test_language_configuration_selects_metadata_and_typography(self) -> None:
        from scripts.build_pdf import get_book_config, make_styles, register_fonts

        chinese = get_book_config("zh-CN")
        english = get_book_config("en")
        german = get_book_config("de")

        self.assertEqual(chinese.title, "查拉图斯特拉解析")
        self.assertEqual(chinese.running_head, "查拉图斯特拉解析")
        self.assertTrue(chinese.cjk)
        self.assertIn("批判性深度解析", chinese.subject)
        self.assertEqual(chinese.body_subfont_index, 6)
        self.assertEqual(chinese.bold_subfont_index, 1)

        self.assertEqual(
            english.title, "Thus Spoke Zarathustra: A Critical Deep Reading"
        )
        self.assertEqual(english.running_head, "Thus Spoke Zarathustra")
        self.assertFalse(english.cjk)
        self.assertIn("complete critical guide", english.subject)

        self.assertEqual(
            german.title, "Also sprach Zarathustra: Eine kritische Tiefenlektüre"
        )
        self.assertEqual(german.running_head, "Also sprach Zarathustra")
        self.assertFalse(german.cjk)
        self.assertIn("vollständige kritische Lektüre", german.subject)

        chinese_styles = make_styles(chinese, register_fonts(chinese))
        english_styles = make_styles(english, register_fonts(english))
        german_styles = make_styles(german, register_fonts(german))
        self.assertEqual(chinese_styles["body"].wordWrap, "CJK")
        self.assertEqual(chinese_styles["h1"].wordWrap, "CJK")
        self.assertIsNone(english_styles["body"].wordWrap)
        self.assertIsNone(english_styles["h1"].wordWrap)
        self.assertIsNone(german_styles["body"].wordWrap)
        self.assertIsNone(german_styles["h1"].wordWrap)

    def test_font_registration_identity_changes_with_font_configuration(self) -> None:
        from dataclasses import replace

        from scripts.build_pdf import get_book_config, register_fonts

        original = get_book_config("en")
        swapped = replace(
            original,
            body_font_path=original.bold_font_path,
            bold_font_path=original.body_font_path,
        )

        original_fonts = register_fonts(original)
        swapped_fonts = register_fonts(swapped)

        self.assertNotEqual(original_fonts.body, swapped_fonts.body)
        self.assertNotEqual(original_fonts.bold, swapped_fonts.bold)

    def test_unknown_language_is_rejected(self) -> None:
        from scripts.build_pdf import get_book_config

        with self.assertRaises(ValueError):
            get_book_config("fr")

    def test_default_pdf_names_come_from_the_manifest(self) -> None:
        import json

        from scripts.build_pdf import load_default_outputs

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shared = root / "shared"
            shared.mkdir()
            (shared / "edition-manifest.json").write_text(
                json.dumps(
                    {
                        "pdf_outputs": {
                            "zh-CN": "custom-zh.pdf",
                            "en": "custom-en.pdf",
                            "de": "custom-de.pdf",
                        }
                    }
                ),
                encoding="utf-8",
            )

            outputs = load_default_outputs(root)

            self.assertEqual(outputs["zh-CN"], root / "pdf" / "custom-zh.pdf")
            self.assertEqual(outputs["en"], root / "pdf" / "custom-en.pdf")
            self.assertEqual(outputs["de"], root / "pdf" / "custom-de.pdf")

    def test_two_heading_fixture_is_searchable_and_bookmarked(self) -> None:
        from pypdf import PdfReader

        from scripts.build_pdf import build_pdf, get_book_config

        markdown = """# Sample Critical Reading

## A Test Subtitle

Completed: 30 July 2026

---

## Contents

1. First Section
2. Second Section

---

# First Section

Searchable prose with a [source](https://example.com/source).

---

# Second Section

The second searchable paragraph.
"""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "fixture.md"
            output = root / "fixture.pdf"
            source.write_text(markdown, encoding="utf-8")

            build_pdf(source, output, get_book_config("en"))

            reader = PdfReader(output)
            text = "\n".join(page.extract_text() or "" for page in reader.pages)
            self.assertFalse(reader.is_encrypted)
            self.assertGreaterEqual(len(reader.pages), 2)
            self.assertIn("First Section", text)
            self.assertIn("Second Section", text)
            self.assertGreaterEqual(len(reader.outline), 2)

    def test_input_output_collision_is_rejected_without_changing_source(self) -> None:
        from scripts.build_pdf import build_pdf, get_book_config

        markdown = """# Source Must Survive

## Subtitle

Completed: 30 July 2026

---

# Section

Text.
"""
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "fixture.md"
            source.write_text(markdown, encoding="utf-8")
            original_bytes = source.read_bytes()

            with self.assertRaisesRegex(ValueError, "different paths"):
                build_pdf(source, source, get_book_config("en"))

            self.assertEqual(source.read_bytes(), original_bytes)

    def test_hard_link_alias_is_rejected_without_changing_source(self) -> None:
        from scripts.build_pdf import build_pdf, get_book_config

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "fixture.md"
            alias = root / "fixture.pdf"
            source.write_text("# Source\n\n---\n\n# Section\n\nText.\n", encoding="utf-8")
            os.link(source, alias)
            original_bytes = source.read_bytes()

            with self.assertRaisesRegex(ValueError, "different paths"):
                build_pdf(source, alias, get_book_config("en"))

            self.assertEqual(source.read_bytes(), original_bytes)
            self.assertEqual(alias.read_bytes(), original_bytes)

    def test_repeated_builds_are_byte_for_byte_reproducible(self) -> None:
        from scripts.build_pdf import build_pdf, get_book_config

        markdown = """# Reproducible Book

## Subtitle

Completed: 30 July 2026

---

# Section

Text with a [source](https://example.com/source).
"""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "fixture.md"
            first = root / "first.pdf"
            second = root / "second.pdf"
            source.write_text(markdown, encoding="utf-8")
            config = get_book_config("en")

            build_pdf(source, first, config)
            time.sleep(1.1)
            build_pdf(source, second, config)

            self.assertEqual(first.read_bytes(), second.read_bytes())

    def test_failed_build_preserves_existing_output_and_cleans_temporary_file(
        self,
    ) -> None:
        from unittest.mock import patch

        from scripts.build_pdf import build_pdf, get_book_config

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "fixture.md"
            output = root / "fixture.pdf"
            source.write_text("# Source\n\n---\n\n# Section\n\nText.\n", encoding="utf-8")
            output.write_bytes(b"previous release")

            with patch(
                "scripts.build_pdf.BookDocTemplate.multiBuild",
                return_value=None,
            ):
                with self.assertRaisesRegex(RuntimeError, "valid PDF header"):
                    build_pdf(source, output, get_book_config("en"))

            self.assertEqual(output.read_bytes(), b"previous release")
            self.assertEqual(list(root.glob(".fixture.pdf.*.tmp")), [])

    def test_header_only_build_cannot_replace_existing_output(self) -> None:
        from unittest.mock import patch

        from scripts.build_pdf import build_pdf, get_book_config

        def write_header_only(document, *args, **kwargs) -> None:
            Path(document.filename).write_bytes(b"%PDF-")

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "fixture.md"
            output = root / "fixture.pdf"
            source.write_text("# Source\n\n---\n\n# Section\n\nText.\n", encoding="utf-8")
            output.write_bytes(b"known good release")

            with patch(
                "scripts.build_pdf.BookDocTemplate.multiBuild",
                new=write_header_only,
            ):
                with self.assertRaisesRegex(RuntimeError, "valid PDF"):
                    build_pdf(source, output, get_book_config("en"))

            self.assertEqual(output.read_bytes(), b"known good release")
            self.assertEqual(list(root.glob(".fixture.pdf.*.tmp")), [])
