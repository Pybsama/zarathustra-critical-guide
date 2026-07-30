import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts.verify_public_tree import verify_public_tree


class VerifyPublicTreeTests(unittest.TestCase):
    def test_accepts_a_synthetic_allowed_tree(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            readme = root / "README.md"
            readme.write_text("# Public project\n", encoding="utf-8")

            self.assertEqual(verify_public_tree(root, [Path("README.md")]), [])

    def test_rejects_an_unexpected_top_level_path(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            notes = root / "notes.md"
            notes.write_text("private notes\n", encoding="utf-8")

            errors = verify_public_tree(root, [Path("notes.md")])

            self.assertTrue(
                any("Unexpected top-level path: notes.md" in error for error in errors)
            )

    def test_rejects_release_artifacts_that_may_contain_private_state(self) -> None:
        cases = [
            Path("shared/.DS_Store"),
            Path("shared/.env"),
            Path("shared/credentials.json"),
            Path("shared/task-9-review.md"),
            Path("shared/agent-session.log"),
            Path("shared/editorial/internal.md"),
            Path("shared/private/notes.md"),
            Path("scripts/__pycache__/tool.cpython-312.pyc"),
        ]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for relative_path in cases:
                path = root / relative_path
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("not public\n", encoding="utf-8")

            errors = verify_public_tree(root, cases)

            for relative_path in cases:
                with self.subTest(path=relative_path):
                    self.assertTrue(
                        any(
                            f"Forbidden tracked path: {relative_path.as_posix()}"
                            in error
                            for error in errors
                        )
                    )

    def test_rejects_sensitive_text_patterns(self) -> None:
        samples = {
            "local.md": "/" + "Users" + "/alice/private.txt",
            "token.md": "ghp_" + "a" * 36,
            "api-token.md": "sk-" + "b" * 30,
            "email.md": "owner" + "@" + "example.com",
            "notes.md": "Good" + "notes/Study",
            "record-one.md": "项目" + "开源" + "记录.md",
            "record-two.md": "大公司" + "开源贡献" + "简历素材.md",
            "private-project.md": "nietzsche-" + "zarathustra-analysis",
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            tracked = []
            for name, content in samples.items():
                relative_path = Path("shared") / name
                path = root / relative_path
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content + "\n", encoding="utf-8")
                tracked.append(relative_path)

            errors = verify_public_tree(root, tracked)

            for relative_path in tracked:
                with self.subTest(path=relative_path):
                    self.assertTrue(
                        any(relative_path.as_posix() in error for error in errors)
                    )

    def test_does_not_treat_a_bibliographic_slug_as_an_api_token(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            relative_path = Path("shared/bibliography.md")
            path = root / relative_path
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(
                "mask-of-enlightenment-nietzsches-zarathustra\n",
                encoding="utf-8",
            )

            self.assertEqual(verify_public_tree(root, [relative_path]), [])

    def test_discovers_tracked_paths_from_git_by_default(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "README.md").write_text("# Public\n", encoding="utf-8")
            (root / "notes.md").write_text("not public\n", encoding="utf-8")
            subprocess.run(
                ["git", "init", "-q"], cwd=root, check=True, capture_output=True
            )
            subprocess.run(
                ["git", "add", "README.md", "notes.md"],
                cwd=root,
                check=True,
                capture_output=True,
            )

            errors = verify_public_tree(root)

            self.assertTrue(
                any("Unexpected top-level path: notes.md" in error for error in errors)
            )

    def test_rejects_missing_and_symlinked_tracked_files(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "outside.txt"
            target.write_text("outside\n", encoding="utf-8")
            link = root / "shared" / "linked.md"
            link.parent.mkdir(parents=True, exist_ok=True)
            link.symlink_to(target)

            errors = verify_public_tree(
                root,
                [Path("shared/missing.md"), Path("shared/linked.md")],
            )

            self.assertTrue(
                any(
                    "Missing tracked path: shared/missing.md" in error
                    for error in errors
                )
            )
            self.assertTrue(
                any(
                    "Tracked symlink is not allowed: shared/linked.md" in error
                    for error in errors
                )
            )

    def test_cli_reports_a_clean_git_tree(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "README.md").write_text("# Public\n", encoding="utf-8")
            subprocess.run(
                ["git", "init", "-q"], cwd=root, check=True, capture_output=True
            )
            subprocess.run(
                ["git", "add", "README.md"],
                cwd=root,
                check=True,
                capture_output=True,
            )
            script = Path(__file__).parents[1] / "scripts" / "verify_public_tree.py"

            result = subprocess.run(
                [sys.executable, str(script), "--root", str(root)],
                check=False,
                capture_output=True,
                text=True,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Public tree verification passed.", result.stdout)

    def test_cli_fails_with_a_reader_facing_error(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "notes.md").write_text("not public\n", encoding="utf-8")
            subprocess.run(
                ["git", "init", "-q"], cwd=root, check=True, capture_output=True
            )
            subprocess.run(
                ["git", "add", "notes.md"],
                cwd=root,
                check=True,
                capture_output=True,
            )
            script = Path(__file__).parents[1] / "scripts" / "verify_public_tree.py"

            result = subprocess.run(
                [sys.executable, str(script), "--root", str(root)],
                check=False,
                capture_output=True,
                text=True,
            )

            self.assertEqual(result.returncode, 1)
            self.assertIn("Unexpected top-level path: notes.md", result.stdout)


if __name__ == "__main__":
    unittest.main()
