"""Tests for .github/scripts/check_project_files.py, the proyectos/ allowlist of the Policy workflow. Issue #34.

Every file here is invented and lives in a temporary repository.
"""
import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / ".github" / "scripts" / "check_project_files.py"
spec = importlib.util.spec_from_file_location("check_project_files", SCRIPT)
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


class AllowedTest(unittest.TestCase):
    def test_allowed(self):
        for path in (
            "README.md",
            "docs/proyectos/x.csv",
            "proyectos/README.md",
            "proyectos/_plantilla-proyecto/estado.md",
            "proyectos/_plantilla-proyecto/datos/.gitkeep",
            "proyectos/ejemplo-dmaic/datos/linea-base.csv",
            "proyectos/ejemplo-plantillas-nuevas/entregables/d1-charter.md",
        ):
            self.assertTrue(check.allowed(path), path)

    def test_not_allowed(self):
        for path in (
            "proyectos/2026-inventado/estado.md",
            "proyectos/notas.csv",
            "proyectos/_plantilla-proyecto/datos/medidas.csv",
            "proyectos/_plantilla-proyecto/entregables/estado.md",
            "proyectos/ejemplo-dmaic-copia/estado.md",
            "proyectos/ejemplo-plantillas-nuevas-copia/estado.md",
            "proyectos/ejemplo-otro/estado.md",
            "Proyectos/2026-inventado/estado.md",
            "proyectos",
        ):
            self.assertFalse(check.allowed(path), path)

    @unittest.skipUnless((REPO / ".git").exists(), "the practice export has no git history")
    def test_files_tracked_today_pass(self):
        paths = check.git_paths("-C", str(REPO), "ls-files", "-z")
        self.assertEqual([p for p in paths if not check.allowed(p)], [])


class PullRequestTest(unittest.TestCase):
    """Runs the script as the workflow does, on a temporary repository."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        # Ignore the user's git settings and hooks
        self.env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
                    "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
                    "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com"}
        self.git("init", "-q", "-b", "main")
        self.write("proyectos/README.md")
        self.base = self.commit()
        self.git("switch", "-q", "-c", "pr")

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.dir, env=self.env, check=True,
                              capture_output=True, text=True).stdout.strip()

    def write(self, path, text="inventado\n"):
        file = self.dir / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", "t")
        return self.git("rev-parse", "HEAD")

    def run_check(self, base=None, head="HEAD"):
        return subprocess.run([sys.executable, str(SCRIPT), self.base if base is None else base, head],
                              cwd=self.dir, env=self.env, capture_output=True, text=True)

    def test_clean_pr_passes(self):
        self.write("docs/a.md")
        self.write("proyectos/ejemplo-dmaic/datos/a.csv")
        self.commit()
        self.assertEqual(self.run_check().returncode, 0)

    def test_added_project_file_fails(self):
        self.write("proyectos/2026-inventado/datos/año.csv")
        self.commit()
        result = self.run_check()
        self.assertEqual(result.returncode, 1)
        self.assertIn(r"'proyectos/2026-inventado/datos/a\xf1o.csv'", result.stdout)

    def test_message_asks_not_to_rewrite_the_branch(self):
        self.write("proyectos/2026-inventado/estado.md")
        self.commit()
        self.assertIn("Do not force push", self.run_check().stdout)

    def test_history_is_complete_from_a_subfolder_with_diff_relative(self):
        self.write("docs/a.md")
        self.write("proyectos/2026-inventado/estado.md")
        self.commit()
        (self.dir / "proyectos/2026-inventado/estado.md").unlink()
        self.commit()
        self.git("config", "diff.relative", "true")
        result = subprocess.run([sys.executable, str(SCRIPT), self.base, "HEAD"], cwd=self.dir / "docs",
                                env=self.env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)

    def test_extra_file_in_template_fails(self):
        self.write("proyectos/_plantilla-proyecto/datos/medidas.csv")
        self.commit()
        self.assertEqual(self.run_check().returncode, 1)

    def test_added_then_deleted_still_fails(self):
        self.write("proyectos/2026-inventado/estado.md")
        self.commit()
        (self.dir / "proyectos/2026-inventado/estado.md").unlink()
        self.commit()
        self.assertEqual(self.run_check().returncode, 1)

    def test_moved_into_projects_fails(self):
        self.write("docs/a.csv")
        base = self.commit()
        (self.dir / "proyectos/2026-inventado").mkdir()
        self.git("mv", "docs/a.csv", "proyectos/2026-inventado/a.csv")
        self.commit()
        self.assertEqual(self.run_check(base).returncode, 1)

    def test_deleting_a_forbidden_file_of_the_base_passes(self):
        self.write("proyectos/2026-inventado/estado.md")
        base = self.commit()
        (self.dir / "proyectos/2026-inventado/estado.md").unlink()
        self.commit()
        self.assertEqual(self.run_check(base).returncode, 0)

    def test_added_in_a_merge_commit_then_deleted_fails(self):
        self.git("switch", "-q", "-c", "side")
        self.write("docs/side.md")
        self.commit()
        self.git("switch", "-q", "pr")
        self.write("docs/pr.md")
        self.commit()
        self.git("merge", "-q", "--no-ff", "--no-commit", "side")
        self.write("proyectos/2026-inventado/a.csv")
        self.commit()
        (self.dir / "proyectos/2026-inventado/a.csv").unlink()
        self.commit()
        self.assertEqual(self.run_check().returncode, 1)

    def test_forbidden_file_already_in_the_base_fails(self):
        self.write("proyectos/2026-inventado/estado.md")
        base = self.commit()
        self.write("docs/a.md")
        self.commit()
        self.assertEqual(self.run_check(base).returncode, 1)
        # Same result when the script runs from a subfolder
        result = subprocess.run([sys.executable, str(SCRIPT), base, "HEAD"], cwd=self.dir / "docs",
                                env=self.env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)

    def test_hidden_submodule_fails(self):
        self.write(".gitmodules", '[submodule "s"]\n\tpath = proyectos/s\n\turl = ./s\n\tignore = all\n')
        self.git("add", ".gitmodules")
        self.git("update-index", "--add", "--cacheinfo", f"160000,{self.base},proyectos/s")
        self.git("commit", "-q", "-m", "t")
        self.git("rm", "-q", "--cached", "proyectos/s")
        self.git("commit", "-q", "-m", "t")
        self.assertEqual(self.run_check().returncode, 1)

    def test_file_name_cannot_write_a_workflow_command(self):
        self.write("proyectos/2026-inventado/##[add-mask]x")
        self.commit()
        result = self.run_check()
        self.assertEqual(result.returncode, 1)
        self.assertNotIn("##[", result.stdout)

    def test_unreadable_input_does_not_pass(self):
        self.assertEqual(self.run_check(base="0" * 40).returncode, 2)
        self.assertEqual(self.run_check(head="").returncode, 2)
        self.assertEqual(self.run_check(base="").returncode, 2)


if __name__ == "__main__":
    unittest.main()
