import io
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import handoff  # noqa: E402

HAS_GIT = shutil.which("git") is not None


def run_cli(*args: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = handoff.main(list(args))
    return code, out.getvalue().strip(), err.getvalue()


def git(cwd: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com",
         "-c", "commit.gpgsign=false", *args],
        cwd=cwd, check=True, capture_output=True,
    )


class TempDirTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "shop-api"
        self.root.mkdir()


class SlugTests(unittest.TestCase):
    def test_slugify(self):
        self.assertEqual(handoff.slugify("CSV export: Phase 2!"), "csv-export-phase-2")
        self.assertEqual(handoff.slugify("  --  "), "")
        self.assertLessEqual(len(handoff.slugify("word " * 40)), 60)


class RenderTests(unittest.TestCase):
    TEMPLATE = "# {{title}}\n<!-- git:start -->\nBranch: {{branch}}\n<!-- git:end -->\nDate: {{date}}\n"

    def test_without_git_the_block_is_removed(self):
        text = handoff.render(self.TEMPLATE, {"title": "T", "date": "2026-01-02"}, None)
        self.assertEqual(text, "# T\nDate: 2026-01-02\n")

    def test_with_git_the_markers_are_removed_and_values_filled(self):
        info = handoff.GitInfo(branch="main", commits="abc first", status="(clean)")
        text = handoff.render(self.TEMPLATE, {"title": "T", "date": "2026-01-02"}, info)
        self.assertEqual(text, "# T\nBranch: main\nDate: 2026-01-02\n")

    def test_values_are_not_expanded_twice(self):
        text = handoff.render("{{title}} {{date}}", {"title": "{{date}}", "date": "d"}, None)
        self.assertEqual(text, "{{date}} d")


class NewWithoutGitTests(TempDirTest):
    def test_creates_file_with_date_and_slug(self):
        with mock.patch.object(handoff, "git_info", return_value=None):
            code, out, _ = run_cli("new", "CSV export", "--root", str(self.root), "--date", "2026-03-04")
        self.assertEqual(code, 0)
        path = Path(out)
        self.assertEqual(path.name, "HANDOFF-2026-03-04-csv-export.md")
        self.assertEqual(path.parent, (self.root / ".handoff").resolve())
        text = path.read_text(encoding="utf-8")
        self.assertIn("# Handoff: CSV export", text)
        self.assertIn("Written: 2026-03-04", text)
        self.assertIn("Project: shop-api", text)
        self.assertNotIn("Branch:", text)
        self.assertNotIn("{{", text)
        self.assertNotIn("git:start", text)

    def test_writes_lf_line_endings(self):
        with mock.patch.object(handoff, "git_info", return_value=None):
            _, out, _ = run_cli("new", "x", "--root", str(self.root))
        self.assertNotIn(b"\r\n", Path(out).read_bytes())

    def test_does_not_overwrite_same_day_handoff(self):
        args = ("new", "fix", "--root", str(self.root), "--date", "2026-03-04")
        with mock.patch.object(handoff, "git_info", return_value=None):
            _, first, _ = run_cli(*args)
            _, second, _ = run_cli(*args)
        self.assertNotEqual(first, second)
        self.assertTrue(second.endswith("HANDOFF-2026-03-04-fix-2.md"))

    def test_custom_dir(self):
        with mock.patch.object(handoff, "git_info", return_value=None):
            _, out, _ = run_cli("new", "x", "--root", str(self.root), "--dir", "notes/handoffs")
        self.assertEqual(Path(out).parent, (self.root / "notes" / "handoffs").resolve())

    def test_empty_slug_fails(self):
        code, _, err = run_cli("new", "!!!", "--root", str(self.root))
        self.assertEqual(code, 1)
        self.assertIn("slug", err)

    def test_bad_date_is_rejected(self):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught:
            handoff.main(["new", "x", "--root", str(self.root), "--date", "04/03/2026"])
        self.assertEqual(caught.exception.code, 2)

    def test_missing_template_fails(self):
        code, _, err = run_cli("new", "x", "--root", str(self.root), "--template", str(self.root / "none.md"))
        self.assertEqual(code, 1)
        self.assertIn("cannot read template", err)

    def test_git_missing_from_path_is_handled(self):
        with mock.patch.object(handoff.shutil, "which", return_value=None):
            self.assertIsNone(handoff.git_info(self.root))
            self.assertIsNone(handoff.is_ignored(self.root, self.root / ".handoff"))


class LatestTests(TempDirTest):
    def setUp(self):
        super().setUp()
        self.dir = self.root / ".handoff"
        self.dir.mkdir()

    def touch(self, name: str) -> Path:
        path = self.dir / name
        path.write_bytes(b"x\n")
        return path

    def test_newest_date_wins(self):
        newer = self.touch("HANDOFF-2026-05-02-a.md")
        older = self.touch("HANDOFF-2026-05-01-b.md")
        # Make the older-dated file the most recently modified to prove the name decides.
        later = time.time() + 60
        os.utime(older, (later, later))
        code, out, _ = run_cli("latest", "--root", str(self.root))
        self.assertEqual(code, 0)
        self.assertEqual(Path(out), newer.resolve())

    def test_same_day_falls_back_to_modification_time(self):
        first = self.touch("HANDOFF-2026-05-02-a.md")
        second = self.touch("HANDOFF-2026-05-02-b.md")
        earlier = time.time() - 60
        os.utime(second, (earlier, earlier))
        _, out, _ = run_cli("latest", "--root", str(self.root))
        self.assertEqual(Path(out), first.resolve())

    def test_other_files_are_ignored(self):
        self.touch("notes.md")
        self.touch("HANDOFF-draft.md")
        code, _, err = run_cli("latest", "--root", str(self.root))
        self.assertEqual(code, 1)
        self.assertIn("no handoff documents", err)

    def test_missing_folder_fails(self):
        shutil.rmtree(self.dir)
        code, _, _ = run_cli("latest", "--root", str(self.root))
        self.assertEqual(code, 1)


@unittest.skipUnless(HAS_GIT, "git is not installed")
class GitRepoTests(TempDirTest):
    def setUp(self):
        super().setUp()
        git(self.root, "init", "-q")
        git(self.root, "checkout", "-q", "-b", "feature/export")

    def test_repo_without_commits(self):
        info = handoff.git_info(self.root)
        self.assertIsNotNone(info)
        self.assertEqual(info.branch, "feature/export")
        self.assertEqual(info.commits, "(no commits yet)")
        self.assertEqual(info.status, "(clean)")

    def test_new_prefills_branch_commits_and_status(self):
        (self.root / "app.py").write_bytes(b"print('hi')\n")
        git(self.root, "add", "app.py")
        git(self.root, "commit", "-q", "-m", "Add entry point")
        (self.root / "app.py").write_bytes(b"print('bye')\n")
        (self.root / "draft.txt").write_bytes(b"wip\n")
        (self.root / ".gitignore").write_bytes(b".handoff/\n")

        code, out, err = run_cli("new", "export", "--root", str(self.root))
        self.assertEqual(code, 0)
        text = Path(out).read_text(encoding="utf-8")
        self.assertIn("Branch: feature/export", text)
        self.assertIn("Add entry point", text)
        self.assertIn(" M app.py", text)
        self.assertIn("?? draft.txt", text)
        self.assertNotIn("git:start", text)
        self.assertNotIn(".handoff", text.split("## Goal")[0])
        self.assertEqual(err, "")

    def test_warns_when_handoff_dir_is_not_ignored(self):
        code, _, err = run_cli("new", "export", "--root", str(self.root))
        self.assertEqual(code, 0)
        self.assertIn(".gitignore", err)

    def test_not_a_repo_returns_none(self):
        plain = Path(self.tmp.name) / "plain"
        plain.mkdir()
        # A parent folder could itself be a repository on some machines; only assert when it is not.
        if handoff.run_git(plain, "rev-parse", "--is-inside-work-tree") is None:
            self.assertIsNone(handoff.git_info(plain))


class TemplateTests(unittest.TestCase):
    def test_template_has_every_section(self):
        text = handoff.TEMPLATE.read_text(encoding="utf-8")
        for heading in ("Goal", "Current state", "Done, with evidence", "Decisions and why",
                        "Tried and failed", "Files touched", "Commands", "Next steps",
                        "Open questions for the user", "Traps"):
            self.assertIn(f"## {heading}\n", text)


if __name__ == "__main__":
    unittest.main()
