import copy
import csv
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from scripts.validate_editions import (
    ARGUMENT_FIELDS,
    BIBLIOGRAPHY_FIELDS,
    CANONICAL_ARGUMENT_RECORDS,
    CANONICAL_CROSSWALK_ROWS,
    CANONICAL_MODULE_COUNTS,
    GLOSSARY_COLUMNS,
    REQUIRED_GLOSSARY_FORMS,
    main,
    validate_shared_layer,
)


class ValidateSharedLayerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)
        (self.root / "shared").mkdir()
        self.modules = list(CANONICAL_MODULE_COUNTS)
        (self.root / "shared" / "edition-manifest.json").write_text(
            json.dumps(
                {
                    "languages": ["zh-CN", "en", "de"],
                    "modules": self.modules,
                    "aggregate": "complete-analysis.md",
                }
            )
            + "\n",
            encoding="utf-8",
        )
        self.heading_rows = self._write_chinese_modules()
        self._write_crosswalk(self.heading_rows)
        self.glossary_rows = self._make_glossary_rows()
        self._write_glossary(self.glossary_rows)
        self.bibliography_records = [self._bibliography_record("BIB-001")]
        self._write_bibliography(self.bibliography_records)
        self.argument_records = self._make_argument_records()
        self._write_argument_map(self.argument_records)
        self._write_source_policy(self._valid_source_policy())

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def _write_chinese_modules(self) -> list[dict[str, str]]:
        chapter_dir = self.root / "editions" / "zh-CN" / "chapters"
        chapter_dir.mkdir(parents=True)
        rows: list[dict[str, str]] = []
        rendered_modules: list[str] = []
        for module, counts in CANONICAL_MODULE_COUNTS.items():
            headings: list[str] = []
            position = 0
            for level, count in enumerate(counts, start=1):
                for local_index in range(1, count + 1):
                    position += 1
                    title = f"{Path(module).stem} 标题 H{level}-{local_index:02d}"
                    headings.append("#" * level + " " + title)
                    rows.append(
                        {
                            "id": f"{Path(module).stem}-H{level}-{position:03d}",
                            "module": module,
                            "level": str(level),
                            "zh-CN": title,
                            "en": "",
                            "de": "",
                        }
                    )
            rendered = "\n\n".join(headings) + "\n"
            (chapter_dir / module).write_text(rendered, encoding="utf-8")
            rendered_modules.append(rendered.rstrip())
        aggregate = "\n\n---\n\n".join(rendered_modules) + "\n"
        (self.root / "editions" / "zh-CN" / "complete-analysis.md").write_text(
            aggregate, encoding="utf-8"
        )
        return rows

    def _write_crosswalk(self, rows: list[dict[str, str]]) -> None:
        path = self.root / "shared" / "heading-crosswalk.csv"
        with path.open("w", encoding="utf-8", newline="") as file_handle:
            writer = csv.DictWriter(
                file_handle,
                fieldnames=["id", "module", "level", "zh-CN", "en", "de"],
                lineterminator="\n",
            )
            writer.writeheader()
            writer.writerows(rows)

    def _make_glossary_rows(self) -> list[dict[str, str]]:
        source_forms = REQUIRED_GLOSSARY_FORMS + [
            f"Zusatzbegriff {index:02d}" for index in range(1, 22)
        ]
        return [
            {
                "German source form": source_form,
                "Status": "source form",
                "Chinese rendering": f"中文 {index}",
                "English rendering": f"English {index}",
                "German analytical paraphrase": f"Deutsche Paraphrase {index}",
                "Major contexts": "Zarathustra, Teil I",
                "Common error": "Nicht kontextlos verallgemeinern.",
                "Chosen trade-off": "Der Kontext hat Vorrang.",
            }
            for index, source_form in enumerate(source_forms, start=1)
        ]

    def _write_glossary(self, rows: list[dict[str, str]]) -> None:
        lines = [
            "# Trilingual glossary",
            "",
            "| " + " | ".join(GLOSSARY_COLUMNS) + " |",
            "| " + " | ".join("---" for _ in GLOSSARY_COLUMNS) + " |",
        ]
        for row in rows:
            lines.append(
                "| "
                + " | ".join(row[column].replace("|", r"\|") for column in GLOSSARY_COLUMNS)
                + " |"
            )
        (self.root / "shared" / "trilingual-glossary.md").write_text(
            "\n".join(lines) + "\n", encoding="utf-8"
        )

    def _bibliography_record(
        self,
        identifier: str,
        *,
        entry_type: str = "primary",
        author: str = "Friedrich Nietzsche",
        title: str = "Also sprach Zarathustra",
        edition_or_date: str = "1883–1885",
        links: str = "[Nietzsche Source](http://www.nietzschesource.org/texts/eKGWB/Za-I)",
    ) -> dict[str, str]:
        return {
            "id": identifier,
            "header_title": title,
            "Type": entry_type,
            "Author": author,
            "Title": title,
            "Edition or date": edition_or_date,
            "Citation": f"{author}, {title}, {edition_or_date}.",
            "Use note": "Primary-text locator and wording check.",
            "Links": links,
        }

    def _write_bibliography(self, records: list[dict[str, str]]) -> None:
        lines = ["# Shared bibliography", ""]
        for record in records:
            lines.append(f"### {record['id']} — {record['header_title']}")
            for field in BIBLIOGRAPHY_FIELDS:
                lines.append(f"- {field}: {record[field]}")
            lines.append("")
        (self.root / "shared" / "bibliography.md").write_text(
            "\n".join(lines).rstrip() + "\n", encoding="utf-8"
        )

    def _make_argument_records(self) -> list[dict[str, object]]:
        core_modules = set(self.modules[:11])
        records: list[dict[str, object]] = []
        for row in self.heading_rows:
            if row["module"] not in core_modules or row["level"] != "2":
                continue
            records.append(
                {
                    "id": row["id"],
                    "title": row["zh-CN"],
                    "fields": {
                        "Question": "这一解释在本节要回答什么具体问题？",
                        "Central claim": "本节提出一个受文本范围约束的中心判断。",
                        "Textual evidence and speaker": "查拉图斯特拉在本节场景中的发言与叙述者的行动描写构成证据。",
                        "Strong counter-reading": "竞争解释认为这里首先是戏仿，而不是正面教义。",
                        "Limitation": "这项证据不能单独证明全书只有一种解释。",
                        "German terms": "Übermensch",
                        "Shared sources": "BIB-001",
                    },
                }
            )
        return records

    def _write_argument_map(self, records: list[dict[str, object]]) -> None:
        lines = ["# Argument map", ""]
        for record in records:
            lines.append(f"### {record['id']} — {record['title']}")
            fields = record["fields"]
            assert isinstance(fields, dict)
            for field in ARGUMENT_FIELDS:
                lines.append(f"- {field}: {fields.get(field, '')}")
            lines.append("")
        (self.root / "shared" / "argument-map.md").write_text(
            "\n".join(lines).rstrip() + "\n", encoding="utf-8"
        )

    def _valid_source_policy(self) -> str:
        return """# Source policy

## 1. Public-domain primary text
The German primary is a public-domain text. Every quotation names the work and locator.

## 2. Project working translations
Each project working translation is original editorial work, not a substitute for a critical edition.

## 3. Short quotation practice
A short quotation identifies its speaker and locator; longer copyrighted extracts are paraphrased or linked.

## 4. Modern copyrighted material
Every copyrighted modern source remains under its respective rights and is only cited or linked.

## 5. CC BY-SA 4.0 scope
CC BY-SA 4.0 covers each project original contribution, never external material.

## 6. Attribution and changes
Credit Pybsama, link the license, identify modifications, use share-alike terms, and retain the factual AI disclosure.

## 7. Links are not relicensing
External material is linked, not relicensed. Availability may change and the source terms govern access.
"""

    def _write_source_policy(self, markdown: str) -> None:
        (self.root / "shared" / "source-policy.md").write_text(
            markdown.rstrip() + "\n", encoding="utf-8"
        )

    def test_accepts_canonical_306_heading_167_argument_fixture(self) -> None:
        self.assertEqual(len(self.heading_rows), CANONICAL_CROSSWALK_ROWS)
        self.assertEqual(len(self.argument_records), CANONICAL_ARGUMENT_RECORDS)
        self.assertEqual(validate_shared_layer(self.root), [])

    def test_crosswalk_rejects_each_canonical_failure_mode(self) -> None:
        cases = []

        missing = copy.deepcopy(self.heading_rows[:-1])
        cases.append((missing, "Heading crosswalk row count mismatch"))

        duplicate = copy.deepcopy(self.heading_rows)
        duplicate[1]["id"] = duplicate[0]["id"]
        cases.append((duplicate, "Duplicate heading ID"))

        out_of_order = copy.deepcopy(self.heading_rows)
        out_of_order[0], out_of_order[1] = out_of_order[1], out_of_order[0]
        cases.append((out_of_order, "Heading crosswalk mismatch at row 1"))

        unknown_module = copy.deepcopy(self.heading_rows)
        unknown_module[0]["module"] = "99-unknown.md"
        cases.append((unknown_module, "unknown module"))

        wrong_level = copy.deepcopy(self.heading_rows)
        wrong_level[0]["level"] = "2"
        cases.append((wrong_level, "column level"))

        blank_title = copy.deepcopy(self.heading_rows)
        blank_title[0]["zh-CN"] = ""
        cases.append((blank_title, "blank zh-CN title"))

        noncanonical_id = copy.deepcopy(self.heading_rows)
        noncanonical_id[0]["id"] = "00-front-matter-H1-999"
        cases.append((noncanonical_id, "column id"))

        for rows, expected_error in cases:
            with self.subTest(expected_error=expected_error):
                self._write_crosswalk(rows)
                errors = validate_shared_layer(self.root)
                self.assertTrue(
                    any(expected_error in error for error in errors),
                    f"{expected_error!r} not found in {errors}",
                )
                self._write_crosswalk(self.heading_rows)

    def test_argument_map_rejects_set_field_speaker_term_and_source_failures(self) -> None:
        cases: list[tuple[list[dict[str, object]], str]] = []

        missing = copy.deepcopy(self.argument_records[:-1])
        cases.append((missing, "Argument record count mismatch"))

        duplicate = copy.deepcopy(self.argument_records)
        duplicate[1]["id"] = duplicate[0]["id"]
        cases.append((duplicate, "Duplicate argument record ID"))

        empty_field = copy.deepcopy(self.argument_records)
        empty_field[0]["fields"]["Central claim"] = ""
        cases.append((empty_field, "empty field 'Central claim'"))

        generic_text = copy.deepcopy(self.argument_records)
        generic_text[0]["fields"][
            "Textual evidence and speaker"
        ] = "本节文本支持该判断。"
        cases.append((generic_text, "does not identify a speaker"))

        unresolved_term = copy.deepcopy(self.argument_records)
        unresolved_term[0]["fields"]["German terms"] = "Nicht-im-Glossar"
        cases.append((unresolved_term, "unresolved German term"))

        unresolved_source = copy.deepcopy(self.argument_records)
        unresolved_source[0]["fields"]["Shared sources"] = "BIB-999"
        cases.append((unresolved_source, "unresolved source ID"))

        for records, expected_error in cases:
            with self.subTest(expected_error=expected_error):
                self._write_argument_map(records)
                errors = validate_shared_layer(self.root)
                self.assertTrue(
                    any(expected_error in error for error in errors),
                    f"{expected_error!r} not found in {errors}",
                )
                self._write_argument_map(self.argument_records)

    def test_argument_evidence_accepts_explicit_speaker_scene_or_named_source(self) -> None:
        evidence_values = [
            "叙述者在市场场景中描写查拉图斯特拉与群众的错位。",
            "eKGWB 的校勘文本给出该词在本段的具体形式。",
            "Pippin 的导论明确辨认了这里的叙事反讽。",
        ]
        for evidence in evidence_values:
            with self.subTest(evidence=evidence):
                records = copy.deepcopy(self.argument_records)
                records[0]["fields"]["Textual evidence and speaker"] = evidence
                self._write_argument_map(records)
                errors = validate_shared_layer(self.root)
                self.assertFalse(
                    any("does not identify a speaker" in error for error in errors),
                    errors,
                )
        self._write_argument_map(self.argument_records)

    def test_glossary_rejects_required_form_empty_cell_and_invalid_status(self) -> None:
        cases: list[tuple[list[dict[str, str]], str]] = []

        missing_required = copy.deepcopy(self.glossary_rows)
        missing_required[0]["German source form"] = "Nicht der Übermensch"
        cases.append((missing_required, "missing required form 'Übermensch'"))

        empty_cell = copy.deepcopy(self.glossary_rows)
        empty_cell[0]["Chosen trade-off"] = ""
        cases.append((empty_cell, "empty 'Chosen trade-off' cell"))

        invalid_status = copy.deepcopy(self.glossary_rows)
        invalid_status[0]["Status"] = "quotation"
        cases.append((invalid_status, "invalid Status"))

        for rows, expected_error in cases:
            with self.subTest(expected_error=expected_error):
                self._write_glossary(rows)
                errors = validate_shared_layer(self.root)
                self.assertTrue(
                    any(expected_error in error for error in errors),
                    f"{expected_error!r} not found in {errors}",
                )
                self._write_glossary(self.glossary_rows)

    def test_glossary_resolves_optional_hyphens_articles_and_alias_cells(self) -> None:
        rows = copy.deepcopy(self.glossary_rows)
        for row in rows:
            if row["German source form"] == "Selbstüberwindung":
                row["German source form"] = "Selbst-Überwindung; Selbstüberwindung"
            elif row["German source form"] == "Wiederkunft":
                row["German source form"] = "die ewige Wiederkunft; Wiederkunft"
        self._write_glossary(rows)

        self.assertEqual(validate_shared_layer(self.root), [])

    def test_bibliography_rejects_type_duplicate_id_key_and_bad_url(self) -> None:
        invalid_type = [self._bibliography_record("BIB-001", entry_type="website")]
        duplicate_id = [
            self._bibliography_record("BIB-001"),
            self._bibliography_record(
                "BIB-001",
                author="Walter Kaufmann",
                title="Nietzsche: Philosopher, Psychologist, Antichrist",
                edition_or_date="1950",
            ),
        ]
        duplicate_key = [
            self._bibliography_record("BIB-001"),
            self._bibliography_record("BIB-002"),
        ]
        bad_url = [self._bibliography_record("BIB-001", links="[bad](https://)")]
        cases = [
            (invalid_type, "invalid Type"),
            (duplicate_id, "Duplicate bibliography ID"),
            (duplicate_key, "Duplicate normalized bibliography key"),
            (bad_url, "malformed direct URL"),
        ]

        for records, expected_error in cases:
            with self.subTest(expected_error=expected_error):
                self._write_bibliography(records)
                errors = validate_shared_layer(self.root)
                self.assertTrue(
                    any(expected_error in error for error in errors),
                    f"{expected_error!r} not found in {errors}",
                )
                self._write_bibliography(self.bibliography_records)

    def test_bibliography_rejects_url_outside_record_links_field(self) -> None:
        path = self.root / "shared" / "bibliography.md"
        path.write_text(
            path.read_text(encoding="utf-8")
            + "\nUntracked: https://example.com/unexplained\n",
            encoding="utf-8",
        )

        errors = validate_shared_layer(self.root)

        self.assertTrue(
            any(
                "HTTP(S) URL outside a recognized bibliography Links field" in error
                for error in errors
            ),
            errors,
        )

    def test_source_policy_rejects_missing_section_and_boundary_phrase(self) -> None:
        missing_section = self._valid_source_policy().replace(
            "## 7. Links are not relicensing",
            "### Links are not relicensing",
        )
        self._write_source_policy(missing_section)
        errors = validate_shared_layer(self.root)
        self.assertTrue(any("exactly seven ordered" in error for error in errors))

        missing_phrase = self._valid_source_policy().replace(
            "linked, not relicensed", "provided through references"
        )
        self._write_source_policy(missing_phrase)
        errors = validate_shared_layer(self.root)
        self.assertTrue(any("linked, not relicensed" in error for error in errors))

    def test_reports_aggregate_mismatch_without_reassembling(self) -> None:
        aggregate = self.root / "editions" / "zh-CN" / "complete-analysis.md"
        aggregate.write_text("# stale aggregate\n", encoding="utf-8")

        errors = validate_shared_layer(self.root)

        self.assertTrue(any("Aggregate mismatch" in error for error in errors))

    def test_cli_reports_shared_crosswalk_error_once_for_all_languages(self) -> None:
        rows = copy.deepcopy(self.heading_rows)
        rows[1]["id"] = rows[0]["id"]
        self._write_crosswalk(rows)
        first_module = (
            self.root
            / "editions"
            / "zh-CN"
            / "chapters"
            / "00-front-matter.md"
        )
        first_module.write_text(
            first_module.read_text(encoding="utf-8").replace(
                self.heading_rows[0]["zh-CN"],
                self.heading_rows[0]["zh-CN"] + "（改）",
                1,
            ),
            encoding="utf-8",
        )
        previous_argv = sys.argv
        output = io.StringIO()
        try:
            sys.argv = [
                "validate_editions.py",
                "--root",
                str(self.root),
                "--allow-partial",
            ]
            with redirect_stdout(output):
                exit_code = main()
        finally:
            sys.argv = previous_argv

        rendered = output.getvalue()
        self.assertEqual(exit_code, 1)
        self.assertEqual(rendered.count("Duplicate heading ID"), 1, rendered)
        self.assertIn("shared: Duplicate heading ID", rendered)
        self.assertIn("zh-CN: Heading mismatch", rendered)


if __name__ == "__main__":
    unittest.main()
