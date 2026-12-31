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

"""Check which line libhal_docs_source links, with real Doxygen and Sphinx."""

import importlib.util
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

COMMANDS = Path(__file__).resolve().parents[1] / "extensions/commands"

ADDRESS = "https://github.com/libhal/test/blob/abc123"

HEADER = """
/** @file */
namespace hal {
/** A kind of sensor. */
enum class kind { hot, cold };

/** A sensor. */
class sensor
{
public:
  /** Read the sensor. */
  int read();

  /** Read it with an offset. */
  int read(int p_offset);
};

/** Declared here, and defined below. */
template<typename T>
T convert(T p_value);
}  // namespace hal

template<typename T>
T hal::convert(T p_value)
{
  return p_value;
}
"""

DOCS = """
Test
====

.. doxygenclass:: hal::sensor
   :members:

.. doxygenenum:: hal::kind

.. doxygenfunction:: hal::convert

.. cpp:function:: void written_by_hand()
"""

CONF = f"""
import sys

sys.path.insert(0, {str(COMMANDS)!r})
extensions = ["breathe", "libhal_docs_source"]
breathe_projects = {{"test": "build/xml"}}
breathe_default_project = "test"
exclude_patterns = ["build"]
"""


@unittest.skipUnless(
    shutil.which("doxygen") and importlib.util.find_spec("breathe"),
    "Requires Doxygen and Breathe",
)
class SourceLinksTest(unittest.TestCase):
    def setUp(self):
        self.workspace = tempfile.TemporaryDirectory()
        self.addCleanup(self.workspace.cleanup)
        self.root = Path(self.workspace.name)
        self.docs = self.root / "docs"
        self.docs.mkdir()
        (self.root / "include").mkdir()
        (self.root / "include/api.hpp").write_text(HEADER)
        (self.docs / "conf.py").write_text(CONF)
        (self.docs / "index.rst").write_text(DOCS)
        subprocess.run(["git", "init", "--quiet"], cwd=self.root, check=True)
        subprocess.run(
            ["doxygen", "-"], cwd=self.docs, check=True, capture_output=True,
            text=True, input="INPUT = ../include\nGENERATE_HTML = NO\n"
            "GENERATE_LATEX = NO\nGENERATE_XML = YES\n"
            "OUTPUT_DIRECTORY = build\nQUIET = YES\n")

    def build(self, address=ADDRESS):
        return subprocess.run(
            [sys.executable, "-m", "sphinx", "-W", "-b", "html", "-D",
             f"libhal_source_url={address}", ".", "build/html"],
            cwd=self.docs, capture_output=True, text=True)

    def linked_lines(self) -> list:
        """The code on each line that the page links to, in order."""
        page = (self.docs / "build/html/index.html").read_text()
        lines = HEADER.splitlines()
        address = re.escape(f"{ADDRESS}/include/api.hpp#L")
        return [lines[int(number) - 1].strip()
                for number in re.findall(rf'href="{address}(\d+)"', page)]

    def test_links_each_declaration(self):
        # Exercise
        result = self.build()

        # Verify
        # Not the enum's values, and not the function that's written by hand
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.linked_lines(), [
            "class sensor",
            "int read();",
            "int read(int p_offset);",
            "enum class kind { hot, cold };",
            # Not its definition further down
            "T convert(T p_value);",
        ])

    def test_no_address_means_no_links(self):
        # Exercise
        result = self.build(address="")

        # Verify
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("[source]",
                         (self.docs / "build/html/index.html").read_text())

    def test_missing_location_fails_a_strict_build(self):
        # Setup
        for xml_file in (self.docs / "build/xml").glob("class*.xml"):
            xml_file.write_text(
                re.sub(r' line="\d+"', "", xml_file.read_text()))

        # Exercise
        result = self.build()

        # Verify
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("No source code found for", result.stderr)

    def test_wrong_line_from_doxygen_is_corrected(self):
        # Setup
        # Doxygen sometimes writes the line of a different function. The line
        # of the body is still right.
        lines = HEADER.splitlines()
        right = lines.index("  int read();") + 1
        wrong = lines.index("}") + 1
        for xml_file in (self.docs / "build/xml").glob("class*.xml"):
            xml_file.write_text(re.sub(
                rf'line="{right}" column="\d+"',
                f'line="{wrong}" column="1" bodyfile="../include/api.hpp" '
                f'bodystart="{right}"',
                xml_file.read_text().replace(
                    str((self.root / "include/api.hpp").resolve()),
                    "../include/api.hpp")))

        # Exercise
        result = self.build()

        # Verify
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("int read();", self.linked_lines())
        self.assertNotIn("}", self.linked_lines())


if __name__ == "__main__":
    unittest.main()
