import csv
import json
import tempfile
import unittest
from pathlib import Path

from scripts.validate_editions import validate_language


class ValidateLanguageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)
        (self.root / "shared").mkdir()
        (self.root / "shared" / "edition-manifest.json").write_text(
            json.dumps(
                {
                    "languages": ["en", "de", "zh-CN"],
                    "modules": ["01-first.md", "02-second.md"],
                    "aggregate": "complete-analysis.md",
                }
            ),
            encoding="utf-8",
        )
        self.chapters = self.root / "editions" / "en" / "chapters"
        self.chapters.mkdir(parents=True)
        self._write_valid_fixture()

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def _write_crosswalk(self, rows: list[dict[str, str]]) -> None:
        crosswalk = self.root / "shared" / "heading-crosswalk.csv"
        with crosswalk.open("w", encoding="utf-8", newline="") as file_handle:
            writer = csv.DictWriter(
                file_handle, fieldnames=["id", "module", "level", "zh-CN", "en", "de"]
            )
            writer.writeheader()
            writer.writerows(rows)

    def _write_valid_fixture(self) -> None:
        self._write_crosswalk(
            [
                {
                    "id": "01-first-H1-001",
                    "module": "01-first.md",
                    "level": "1",
                    "zh-CN": "第一",
                    "en": "First",
                    "de": "Erste",
                },
                {
                    "id": "01-first-H2-002",
                    "module": "01-first.md",
                    "level": "2",
                    "zh-CN": "范围",
                    "en": "Scope",
                    "de": "Bereich",
                },
                {
                    "id": "02-second-H1-001",
                    "module": "02-second.md",
                    "level": "1",
                    "zh-CN": "第二",
                    "en": "Second",
                    "de": "Zweite",
                },
            ]
        )
        first = "# First {#01-first-H1-001}\n\n## Scope {#01-first-H2-002}\n"
        second = "# Second {#02-second-H1-001}\n"
        (self.chapters / "01-first.md").write_text(first, encoding="utf-8")
        (self.chapters / "02-second.md").write_text(second, encoding="utf-8")
        (self.root / "editions" / "en" / "complete-analysis.md").write_text(
            first + "\n---\n\n" + second, encoding="utf-8"
        )

    def test_reports_missing_aggregate_in_full_mode(self) -> None:
        (self.root / "editions" / "en" / "complete-analysis.md").unlink()

        errors = validate_language(self.root, "en")

        self.assertIn("Missing aggregate: editions/en/complete-analysis.md", errors)

    def test_reports_heading_count_mismatch_against_crosswalk(self) -> None:
        (self.chapters / "01-first.md").write_text(
            "# First {#01-first-H1-001}\n", encoding="utf-8"
        )

        errors = validate_language(self.root, "en")

        self.assertIn(
            "Heading count mismatch for editions/en/chapters/01-first.md: expected 2, found 1",
            errors,
        )

    def test_reports_large_untranslated_han_block_in_english(self) -> None:
        with (self.chapters / "01-first.md").open("a", encoding="utf-8") as file_handle:
            file_handle.write("\n" + "汉" * 300 + "\n")

        errors = validate_language(self.root, "en")

        self.assertIn(
            "Untranslated Han text in editions/en/chapters/01-first.md: 300 characters (limit 200)",
            errors,
        )

    def test_reports_duplicate_heading_ids(self) -> None:
        (self.chapters / "02-second.md").write_text(
            "# Second {#01-first-H1-001}\n", encoding="utf-8"
        )

        errors = validate_language(self.root, "en")

        self.assertIn(
            "Duplicate heading ID '01-first-H1-001' in editions/en/chapters/02-second.md:1",
            errors,
        )

    def test_reports_malformed_http_markdown_link_with_file_and_line(self) -> None:
        with (self.chapters / "01-first.md").open("a", encoding="utf-8") as file_handle:
            file_handle.write("[broken](https://)\n")

        errors = validate_language(self.root, "en")

        self.assertIn(
            "Malformed HTTP(S) Markdown link in editions/en/chapters/01-first.md:4: https://",
            errors,
        )

    def test_reports_malformed_http_link_schemes_and_unclosed_destinations(self) -> None:
        with (self.chapters / "01-first.md").open("a", encoding="utf-8") as file_handle:
            file_handle.write("[bad](https:/example.org)\n")
            file_handle.write("[bad](http:example.org)\n")
            file_handle.write("[bad](https://example.org\n")

        errors = validate_language(self.root, "en")

        self.assertTrue(
            {
                "Malformed HTTP(S) Markdown link in editions/en/chapters/01-first.md:4: https:/example.org",
                "Malformed HTTP(S) Markdown link in editions/en/chapters/01-first.md:5: http:example.org",
                "Malformed HTTP(S) Markdown link in editions/en/chapters/01-first.md:6: https://example.org",
            }.issubset(errors)
        )

    def test_partial_mode_skips_absent_future_modules_and_aggregate(self) -> None:
        self._write_crosswalk(
            [
                {
                    "id": "01-first-H1-001",
                    "module": "01-first.md",
                    "level": "1",
                    "zh-CN": "第一",
                    "en": "First",
                    "de": "Erste",
                },
                {
                    "id": "01-first-H2-002",
                    "module": "01-first.md",
                    "level": "2",
                    "zh-CN": "范围",
                    "en": "Scope",
                    "de": "Bereich",
                },
                {
                    "id": "02-second-H1-001",
                    "module": "02-second.md",
                    "level": "1",
                    "zh-CN": "第二",
                    "en": "",
                    "de": "Zweite",
                },
            ]
        )
        (self.chapters / "02-second.md").unlink()
        (self.root / "editions" / "en" / "complete-analysis.md").unlink()

        errors = validate_language(self.root, "en", allow_partial=True)

        self.assertEqual(errors, [])

    def test_accepts_valid_three_heading_fixture(self) -> None:
        self.assertEqual(validate_language(self.root, "en"), [])
