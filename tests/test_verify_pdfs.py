import importlib.util
import tempfile
import unittest
from pathlib import Path


PDF_DEPS_AVAILABLE = all(
    importlib.util.find_spec(name) is not None for name in ("reportlab", "pypdf")
)


@unittest.skipUnless(PDF_DEPS_AVAILABLE, "PDF runtime dependencies are unavailable")
class VerifyPdfTests(unittest.TestCase):
    def test_valid_fixture_passes_and_wrong_metadata_fails(self) -> None:
        from dataclasses import replace

        from scripts.build_pdf import build_pdf, get_book_config
        from scripts.verify_pdfs import verify_pdf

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
            config = get_book_config("en")
            build_pdf(source, output, config)

            self.assertEqual(verify_pdf(output, source, config), [])

            errors = verify_pdf(
                output, source, replace(config, title="Incorrect PDF Title")
            )
            self.assertTrue(any("title" in error.lower() for error in errors))

    def test_internal_toc_links_do_not_satisfy_external_link_verification(self) -> None:
        from scripts.build_pdf import build_pdf, get_book_config
        from scripts.verify_pdfs import verify_pdf

        markdown_without_external_link = """# Link Check

## Subtitle

Completed: 30 July 2026

---

## Contents

1. First Section

---

# First Section

Searchable prose.
"""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "fixture.md"
            output = root / "fixture.pdf"
            source.write_text(markdown_without_external_link, encoding="utf-8")
            config = get_book_config("en")
            build_pdf(source, output, config)
            source.write_text(
                markdown_without_external_link.replace(
                    "Searchable prose.",
                    "Searchable prose with a [source](https://example.com/source).",
                ),
                encoding="utf-8",
            )

            errors = verify_pdf(output, source, config)

            self.assertTrue(
                any("external URI" in error for error in errors),
                errors,
            )

    def test_zero_page_pdf_returns_errors_instead_of_raising(self) -> None:
        from pypdf import PdfWriter

        from scripts.build_pdf import get_book_config
        from scripts.verify_pdfs import verify_pdf

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "fixture.md"
            output = root / "zero-pages.pdf"
            source.write_text("# Expected Heading\n", encoding="utf-8")
            writer = PdfWriter()
            with output.open("wb") as handle:
                writer.write(handle)

            errors = verify_pdf(output, source, get_book_config("en"))

            self.assertTrue(any("fewer than two pages" in error for error in errors))
            self.assertTrue(any("title mismatch" in error for error in errors))

    def test_pdf_without_metadata_returns_errors_instead_of_raising(self) -> None:
        from pypdf import PdfWriter

        from scripts.build_pdf import get_book_config
        from scripts.verify_pdfs import verify_pdf

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "fixture.md"
            output = root / "no-metadata.pdf"
            source.write_text("# Expected Heading\n", encoding="utf-8")
            writer = PdfWriter()
            writer.add_blank_page(width=595.276, height=841.89)
            writer._info = None
            with output.open("wb") as handle:
                writer.write(handle)

            errors = verify_pdf(output, source, get_book_config("en"))

            self.assertTrue(any("title mismatch" in error for error in errors))
            self.assertTrue(any("subject mismatch" in error for error in errors))
            self.assertTrue(any("no searchable text" in error for error in errors))
            self.assertTrue(
                any("missing from PDF text" in error for error in errors)
            )
            self.assertTrue(any("missing from PDF outline" in error for error in errors))

    def test_encrypted_pdf_is_reported_without_attempting_to_extract_it(self) -> None:
        from pypdf import PdfWriter

        from scripts.build_pdf import get_book_config
        from scripts.verify_pdfs import verify_pdf

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "fixture.md"
            output = root / "encrypted.pdf"
            source.write_text("# Expected Heading\n", encoding="utf-8")
            writer = PdfWriter()
            writer.add_blank_page(width=595.276, height=841.89)
            writer.encrypt("test-password")
            with output.open("wb") as handle:
                writer.write(handle)

            self.assertEqual(
                verify_pdf(output, source, get_book_config("en")),
                ["PDF is encrypted"],
            )

    def test_random_and_truncated_files_return_reader_facing_errors(self) -> None:
        from scripts.build_pdf import get_book_config
        from scripts.verify_pdfs import verify_pdf

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "fixture.md"
            source.write_text("# Expected Heading\n", encoding="utf-8")
            for name, payload in (
                ("random.pdf", b"not a PDF"),
                ("truncated.pdf", b"%PDF-1.4\n1 0 obj\n"),
            ):
                with self.subTest(name=name):
                    output = root / name
                    output.write_bytes(payload)
                    errors = verify_pdf(output, source, get_book_config("en"))
                    self.assertTrue(errors)
                    self.assertTrue(
                        any("Cannot open PDF" in error for error in errors),
                        errors,
                    )

    def test_malformed_link_annotation_returns_error_instead_of_raising(
        self,
    ) -> None:
        from pypdf import PdfWriter
        from pypdf.generic import ArrayObject, NameObject, NumberObject

        from scripts.build_pdf import get_book_config
        from scripts.verify_pdfs import verify_pdf

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "fixture.md"
            output = root / "bad-annotation.pdf"
            source.write_text("# Expected Heading\n", encoding="utf-8")
            config = get_book_config("en")
            writer = PdfWriter()
            first_page = writer.add_blank_page(width=595.276, height=841.89)
            first_page[NameObject("/Annots")] = ArrayObject([NumberObject(1)])
            writer.add_blank_page(width=595.276, height=841.89)
            writer.add_metadata(
                {"/Title": config.title, "/Subject": config.subject}
            )
            with output.open("wb") as handle:
                writer.write(handle)

            errors = verify_pdf(output, source, config)

            self.assertTrue(
                any("Cannot read PDF link annotations" in error for error in errors),
                errors,
            )
