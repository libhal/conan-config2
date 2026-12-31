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

"""Check what the docs command adds to a library's conf.py."""

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "extensions/commands"))

import libhal_docs_links

LINKS = {
    "libhal": "https://libhal.github.io/api/libhal/main/",
    "libhal-util": "https://libhal.github.io/api/libhal-util/main/",
}


def run_conf(conf: str, links: dict = LINKS) -> dict:
    """The settings that conf.py, with the links added, leaves behind."""
    settings = {}
    exec(conf + libhal_docs_links.conf_addition(links), settings)
    return settings


class ConfAdditionTest(unittest.TestCase):
    def test_turns_on_intersphinx_and_links(self):
        # Exercise
        settings = run_conf('extensions = ["breathe"]\n')

        # Verify
        self.assertEqual(settings["extensions"],
                         ["breathe", "sphinx.ext.intersphinx",
                          "libhal_docs_names", "libhal_docs_source"])
        self.assertEqual(settings["intersphinx_mapping"], {
            "libhal": ("https://libhal.github.io/api/libhal/main/", None),
            "libhal-util": ("https://libhal.github.io/api/libhal-util/main/",
                            None),
        })

    def test_works_without_extensions(self):
        # Exercise
        settings = run_conf('project = "test"\n')

        # Verify
        self.assertEqual(settings["extensions"],
                         ["sphinx.ext.intersphinx", "libhal_docs_names",
                          "libhal_docs_source"])
        self.assertEqual(len(settings["intersphinx_mapping"]), 2)

    def test_keeps_the_links_conf_py_already_has(self):
        # Setup
        # One link by the same name and one to the same address: Sphinx
        # rejects a mapping that names one address twice.
        conf = (
            'extensions = ["breathe", "sphinx.ext.intersphinx"]\n'
            'intersphinx_mapping = {\n'
            '    "libhal": ("https://example.com/libhal/", None),\n'
            '    "util": ("https://libhal.github.io/api/libhal-util/main/",'
            ' None),\n'
            '}\n'
        )

        # Exercise
        settings = run_conf(conf)

        # Verify
        self.assertEqual(settings["extensions"],
                         ["breathe", "sphinx.ext.intersphinx",
                          "libhal_docs_names", "libhal_docs_source"])
        self.assertEqual(settings["intersphinx_mapping"], {
            "libhal": ("https://example.com/libhal/", None),
            "util": ("https://libhal.github.io/api/libhal-util/main/", None),
        })

    def test_links_names_without_other_libraries(self):
        # Exercise
        settings = run_conf("", {})

        # Verify
        self.assertEqual(settings["extensions"],
                         ["sphinx.ext.intersphinx", "libhal_docs_names",
                          "libhal_docs_source"])
        self.assertEqual(settings["intersphinx_mapping"], {})

    def test_leaves_no_helper_names_behind(self):
        # Exercise
        settings = run_conf("")

        # Verify
        self.assertEqual([name for name in settings if name.startswith("_")],
                         ["__builtins__"])


class AddedToConfTest(unittest.TestCase):
    def setUp(self):
        self.workspace = tempfile.TemporaryDirectory()
        self.addCleanup(self.workspace.cleanup)
        self.docs = Path(self.workspace.name)
        self.conf = self.docs / "conf.py"
        self.conf.write_text('project = "test"\n')

    def test_restores_conf_py_after_a_failure(self):
        # Exercise
        with self.assertRaises(RuntimeError):
            with libhal_docs_links.added_to_conf(self.docs, LINKS):
                self.assertIn("intersphinx", self.conf.read_text())
                raise RuntimeError("the build failed")

        # Verify
        self.assertEqual(self.conf.read_text(), 'project = "test"\n')

    def test_docs_without_a_recipe_have_no_links(self):
        # Exercise + Verify
        self.assertEqual(libhal_docs_links.find_links(None, self.docs), {})


class FindSourceUrlTest(unittest.TestCase):
    def setUp(self):
        self.workspace = tempfile.TemporaryDirectory()
        self.addCleanup(self.workspace.cleanup)
        self.docs = Path(self.workspace.name)

    def git(self, *arguments):
        return subprocess.run(
            ["git", "-c", "user.name=Test", "-c", "user.email=test@localhost",
             "-c", "commit.gpgsign=false", *arguments],
            cwd=self.docs, check=True, capture_output=True,
            text=True).stdout.strip()

    def test_every_form_of_a_github_address(self):
        # Setup
        self.git("init", "--quiet")
        self.git("commit", "--quiet", "--allow-empty", "-m", "First")
        commit = self.git("rev-parse", "HEAD")
        self.git("remote", "add", "origin", "https://github.com/libhal/libhal")

        for address in ("https://github.com/libhal/libhal",
                        "https://github.com/libhal/libhal.git",
                        "git@github.com:libhal/libhal.git",
                        "ssh://git@github.com/libhal/libhal.git"):
            with self.subTest(address=address):
                # Exercise
                self.git("remote", "set-url", "origin", address)
                url = libhal_docs_links.find_source_url(self.docs)

                # Verify
                self.assertEqual(
                    url, f"https://github.com/libhal/libhal/blob/{commit}")

    def test_other_hosts_have_no_address(self):
        # Setup
        self.git("init", "--quiet")
        self.git("commit", "--quiet", "--allow-empty", "-m", "First")
        self.git("remote", "add", "origin", "https://example.com/a/b.git")

        # Exercise + Verify
        self.assertEqual(libhal_docs_links.find_source_url(self.docs), "")

    def test_docs_outside_of_a_repository_have_no_address(self):
        # Exercise + Verify
        self.assertEqual(libhal_docs_links.find_source_url(self.docs), "")


if __name__ == "__main__":
    unittest.main()
