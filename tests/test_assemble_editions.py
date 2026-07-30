import json
import tempfile
import unittest
from pathlib import Path

from scripts.assemble_editions import assemble_language


class AssembleLanguageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)
        (self.root / "shared").mkdir()
        (self.root / "shared" / "edition-manifest.json").write_text(
            json.dumps(
                {
                    "languages": ["en"],
                    "modules": ["01-first.md", "02-second.md"],
                    "aggregate": "complete-analysis.md",
                }
            ),
            encoding="utf-8",
        )
        self.chapters = self.root / "editions" / "en" / "chapters"
        self.chapters.mkdir(parents=True)

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def test_assembles_manifest_modules_in_order_with_stable_separator(self) -> None:
        (self.chapters / "01-first.md").write_text("# First\n", encoding="utf-8")
        (self.chapters / "02-second.md").write_text("# Second\n\n", encoding="utf-8")

        output = assemble_language(self.root, "en")

        self.assertEqual(output, self.root / "editions" / "en" / "complete-analysis.md")
        self.assertEqual(output.read_text(encoding="utf-8"), "# First\n\n---\n\n# Second\n")

    def test_missing_source_module_names_the_exact_path(self) -> None:
        (self.chapters / "01-first.md").write_text("# First\n", encoding="utf-8")
        missing_path = self.chapters / "02-second.md"

        with self.assertRaises(FileNotFoundError) as raised:
            assemble_language(self.root, "en")

        self.assertEqual(str(raised.exception), str(missing_path))
