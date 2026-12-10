import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


GENERATOR = Path(__file__).resolve().parents[1] / "scripts/generate_sbom.py"


class SbomTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.repo = Path(self.directory.name)
        subprocess.run(["git", "init", "--quiet", self.repo], check=True)
        self.generator = self.repo / "scripts/generate_sbom.py"
        self.generator.parent.mkdir()
        shutil.copyfile(GENERATOR, self.generator)
        self.exercise = self.repo / "ex1.py"
        self.exercise.write_bytes(b'print "Python 2"\n')

    def run_generator(self, *args):
        return subprocess.run(
            [sys.executable, self.generator, *args], capture_output=True, text=True,
        )

    def test_checks_committed_inventory_against_source_changes(self):
        self.assertIn("missing or stale", self.run_generator("--check").stderr)
        generated = self.run_generator()
        self.assertEqual(generated.returncode, 0, generated.stderr)
        bom = json.loads((self.repo / "sbom.cdx.json").read_text())
        self.assertEqual(bom["components"], [])
        self.assertEqual(bom["metadata"]["component"]["components"][0]["name"], "ex1.py")
        self.assertEqual(self.run_generator("--check").returncode, 0)
        self.exercise.write_bytes(b'print "Python 2"\r\n')
        self.assertEqual(self.run_generator("--check").returncode, 0)
        (self.repo / "ex2.py").write_bytes(b'print "another exercise"\n')
        self.assertIn("missing or stale", self.run_generator("--check").stderr)
        (self.repo / "ex2.py").unlink()
        self.exercise.write_bytes(b'print "changed"\n')
        self.assertIn("missing or stale", self.run_generator("--check").stderr)

    def test_rejects_dependency_loading_markers(self):
        for line in (b"import data", b"from data import value", b"__import__('data')"):
            with self.subTest(line=line):
                self.exercise.write_bytes(b'print "Python 2"\n' + line + b"\n")
                result = self.run_generator()
                self.assertEqual(result.returncode, 1)
                self.assertIn("ex1.py:2: review", result.stderr)

    def test_rejects_unreviewed_dependency_manifests(self):
        (self.repo / "requirements").mkdir()
        (self.repo / "requirements/dev.in").write_text("example-library\n")
        result = self.run_generator()
        self.assertEqual(result.returncode, 1)
        self.assertIn("requirements/dev.in: add dependency manifest support", result.stderr)


if __name__ == "__main__":
    unittest.main()
