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

"""Check which C++ names libhal_docs_names links, with real Sphinx builds."""

from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

COMMANDS = Path(__file__).resolve().parents[1] / "extensions/commands"
sys.path.insert(0, str(COMMANDS))

import libhal_docs_names

# The docs of another library: an interface, a template and a free function
OTHER_LIBRARY = """
Other
=====

.. cpp:class:: hal::sensor

   .. cpp:function:: int read()

.. cpp:class:: template<typename T> hal::ref

.. cpp:function:: void write()
"""

LIBRARY = """
Library
=======

.. cpp:function:: void hal::free_function()

.. cpp:class:: hal::base : public hal::sensor

.. cpp:class:: hal::driver : public hal::base

   {text}

   .. cpp:function:: void start(hal::ref<int> p_value)
"""


class NameToLookUpTest(unittest.TestCase):
    def test_names(self):
        for text, name in (
            ("hal::i2c", "hal::i2c"),
            ("::hal::i2c", "hal::i2c"),
            ("hal::i2c::transaction()", "hal::i2c::transaction"),
            ("start()", "start"),
            ("write({}, time_limit)", "write"),
            ("min(a.size(), b.size())", "min"),
            ("hal::ref<hal::i2c>", "hal::ref"),
            ("hal::make_owner<T>(...)", "hal::make_owner"),
        ):
            with self.subTest(text=text):
                self.assertEqual(libhal_docs_names.name_to_look_up(text), name)

    def test_other_code(self):
        for text in ("can", "p_buffer", "nullptr", "std::span", "sizeof(x)",
                     "noexcept(true)", "bool()", "void(hal::u32)",
                     "hal::operator<<", "a < b", "x += 1", "0x68", "",
                     "current_waiter().sleep_for(p_duration)"):
            with self.subTest(text=text):
                self.assertEqual(libhal_docs_names.name_to_look_up(text), "")


@unittest.skipUnless(shutil.which("sphinx-build"), "Requires Sphinx on PATH")
class LinkNamesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        workspace = tempfile.TemporaryDirectory(prefix="docs-names-test-")
        cls.addClassCleanup(workspace.cleanup)
        cls.root = Path(workspace.name)
        cls.build("other", OTHER_LIBRARY, "")

    @classmethod
    def build(cls, name, page, conf) -> str:
        docs = cls.root / name
        docs.mkdir(exist_ok=True)
        (docs / "conf.py").write_text(f'project = "{name}"\n{conf}')
        (docs / "index.rst").write_text(page)
        result = subprocess.run(
            ["sphinx-build", "-W", "-E", "-b", "html", str(docs),
             str(docs / "build")],
            capture_output=True, text=True)
        if result.returncode != 0:
            raise AssertionError(result.stdout + result.stderr)
        return (docs / "build/index.html").read_text()

    def link_of(self, code) -> str:
        """Where a name in the comment of hal::driver links to, or ""."""
        inventory = self.root / "other/build/objects.inv"
        page = self.build(
            "library", LIBRARY.format(text=f"See ``{code}`` here."),
            f"import sys\nsys.path.insert(0, {str(COMMANDS)!r})\n"
            'extensions = ["libhal_docs_names"]\n'
            'intersphinx_mapping = {"other": '
            f'("https://other.test/", {str(inventory)!r})}}\n')
        self.page = page
        sentence = page[page.index("<p>See ") + len("<p>See "):]
        sentence = sentence[:sentence.index(" here.</p>")]
        self.assertLessEqual(sentence.count("<a "), 1)
        if "<a " not in sentence:
            return ""
        return sentence.split('href="')[1].split('"')[0]

    def test_member_of_the_class(self):
        self.assertIn("6driver5start", self.link_of("start()"))

    def test_function_of_the_enclosing_namespace(self):
        self.assertIn("13free_function", self.link_of("free_function()"))

    def test_member_inherited_through_two_classes(self):
        link = self.link_of("read()")
        self.assertTrue(link.startswith("https://other.test/"), link)
        self.assertIn("6sensor4read", link)

    def test_qualified_name_from_another_library(self):
        link = self.link_of("hal::sensor")
        self.assertTrue(link.startswith("https://other.test/"), link)

    def test_unrelated_function_of_another_library(self):
        # The other library has a write(), but this class doesn't inherit it
        self.assertEqual(self.link_of("write()"), "")

    def test_unknown_name_and_own_name(self):
        self.assertEqual(self.link_of("hal::missing"), "")
        self.assertEqual(self.link_of("hal::driver"), "")

    def test_function_type(self):
        # The build turns Sphinx's warnings into errors
        self.assertEqual(self.link_of("bool(int)"), "")

    def test_template_in_a_signature(self):
        self.link_of("start()")
        self.assertIn('href="https://other.test/index.html#_CPPv4I0EN3hal3refE"',
                      self.page)


if __name__ == "__main__":
    unittest.main()
