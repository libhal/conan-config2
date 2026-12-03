# Copyright 2026 Khalil Estell and the libhal contributors
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#      http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Exercise the docs command's exit status with real Doxygen and Sphinx."""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


@unittest.skipUnless(
    all(shutil.which(tool) for tool in ("conan", "doxygen", "sphinx-build")),
    "Requires Conan, Doxygen and Sphinx on PATH",
)
class DocsCommandTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workspace = tempfile.TemporaryDirectory(prefix="hal-docs-test-")
        cls.addClassCleanup(cls.workspace.cleanup)
        cls.root = Path(cls.workspace.name)
        cls.env = {**os.environ, "CONAN_HOME": str(cls.root / "conan-home")}
        repo = Path(__file__).resolve().parents[1]
        subprocess.run(
            ["conan", "config", "install", str(repo)],
            cwd=cls.root,
            env=cls.env,
            check=True,
            capture_output=True,
            text=True,
        )

    def setUp(self):
        self.docs = self.root / self._testMethodName / "docs"
        self.docs.mkdir(parents=True)
        (self.docs / "conf.py").write_text(
            'project = "docs-test"\nexclude_patterns = ["build"]\n'
        )
        (self.docs / "index.rst").write_text("Docs test\n=========\n")
        (self.docs / "api.hpp").write_text(
            "/** @file */\n/** A documented type. */\nstruct thing {};\n"
        )
        (self.docs / "doxygen.conf").write_text(
            "INPUT = api.hpp\n"
            "GENERATE_HTML = NO\nGENERATE_LATEX = NO\nGENERATE_XML = YES\n"
            "OUTPUT_DIRECTORY = build\nQUIET = YES\nWARN_AS_ERROR = YES\n"
        )

    def run_docs(self, *flags):
        return subprocess.run(
            ["conan", "hal", "docs", *flags, str(self.docs)],
            cwd=self.root,
            env=self.env,
            capture_output=True,
            text=True,
        )

    def add_sphinx_warning(self):
        (self.docs / "index.rst").write_text(
            "Docs test\n=========\n\n.. nonexistent-directive::\n"
        )

    def test_config_install_excludes_repository_files(self):
        home = Path(self.env["CONAN_HOME"])
        for name in ("tests", ".github", ".git", "README.md", ".conanignore"):
            with self.subTest(excluded=name):
                self.assertFalse((home / name).exists())
        for name in (
            "profiles/hal/tc/llvm",
            "settings_user.yml",
            "extensions/commands/cmd_hal.py",
        ):
            with self.subTest(installed=name):
                self.assertTrue((home / name).is_file())

    def test_clean_strict_build_succeeds(self):
        result = self.run_docs("--warnings-as-errors")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue((self.docs / "build/local/index.html").exists())

    def test_default_allows_sphinx_warnings(self):
        self.add_sphinx_warning()
        result = self.run_docs()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("nonexistent-directive", result.stderr)

    def test_strict_build_rejects_sphinx_warnings(self):
        self.add_sphinx_warning()
        result = self.run_docs("--warnings-as-errors")
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Sphinx build failed", result.stderr)

    def test_strict_build_rechecks_permissive_build(self):
        self.add_sphinx_warning()
        self.assertEqual(self.run_docs().returncode, 0)
        result = self.run_docs("--warnings-as-errors")
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Sphinx build failed", result.stderr)

    def test_doxygen_failure_stops_before_sphinx(self):
        with (self.docs / "doxygen.conf").open("a") as config:
            config.write("INPUT = missing.hpp\n")
        result = self.run_docs("--warnings-as-errors")
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Doxygen failed", result.stderr)
        self.assertFalse((self.docs / "build/local/index.html").exists())


if __name__ == "__main__":
    unittest.main()
