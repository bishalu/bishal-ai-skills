"""install.sh in a throwaway home.   python3 -I tests/install_test.py"""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAMES = sorted(p.parent.name for p in ROOT.glob("skills/*/SKILL.md"))


class Install(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.home)
        self.skills = self.home / ".claude" / "skills"

    def install(self, *args, code=0):
        done = subprocess.run([ROOT / "install.sh", *args], env={**os.environ, "HOME": str(self.home)}, capture_output=True, text=True, check=False)
        self.assertEqual(done.returncode, code, done.stdout + done.stderr)
        return done.stdout + done.stderr

    def linked(self):
        return sorted(p.name for p in self.skills.iterdir())

    def test_links_every_skill_and_a_second_run_changes_nothing(self):
        self.install()
        self.assertEqual(self.linked(), NAMES)
        self.assertIn("already linked: mc", self.install())
        self.assertTrue(all((self.skills / n / "SKILL.md").is_file() for n in NAMES))

    def test_links_only_the_named_skill(self):
        self.install("mc")
        self.assertEqual(self.linked(), ["mc"])

    def test_a_name_that_is_not_here_links_nothing(self):
        self.install("mc", "nope", code=2)
        self.install("../skills/mc", code=2)
        self.assertFalse(self.skills.exists())

    def test_never_replaces_or_removes_what_it_did_not_link(self):
        (self.skills / "mc").mkdir(parents=True)
        (self.skills / "mc" / "SKILL.md").write_text("mine")
        self.assertIn("kept yours", self.install(code=1))
        self.assertEqual(self.linked(), NAMES)
        self.install("--remove")
        self.assertEqual((self.skills / "mc" / "SKILL.md").read_text(), "mine")
        self.assertEqual(self.linked(), ["mc"])

    def test_each_skill_is_named_after_its_folder(self):
        for name in NAMES:
            self.assertIn(f"\nname: {name}\n", (ROOT / "skills" / name / "SKILL.md").read_text())


if __name__ == "__main__":
    unittest.main()
