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

"""Check the API changes page against small APIs read by real Doxygen."""

from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "extensions/commands"))

import libhal_api_changes

RELEASES = [(0, 1, 0), (1, 0, 0), (1, 1, 0), (1, 1, 4), (1, 2, 0), (2, 0, 0),
            (2, 1, 0)]


class PreviousReleaseTest(unittest.TestCase):
    def check(self, version, expected, releases=RELEASES):
        previous = libhal_api_changes.find_previous_release(version, releases)
        self.assertEqual(previous, expected)

    def test_minor_version_uses_newest_patch_of_previous_minor(self):
        self.check((1, 2, 0), (1, 1, 4))

    def test_patch_version_skips_its_own_minor_version(self):
        self.check((1, 2, 3), (1, 1, 4))

    def test_first_version_of_a_major_line_is_new(self):
        self.check((2, 0, 0), None)

    def test_library_without_releases_is_new(self):
        self.check((1, 2, 0), None, releases=[])


class PageTest(unittest.TestCase):
    def write_commit(self, subject, url="https://github.com/libhal/a.git"):
        return libhal_api_changes.write_commit(
            f"0123456789\t2026-12-15\t{subject}", url, "changes")

    def test_commit_title_leaves_out_release_keywords(self):
        for subject in [":bug: (patch) Fix a_b (#1)",
                        "\U0001f41b (patch) Fix a_b (#1)",
                        " :sparkles: (minor) Fix a_b (#1)",
                        "Fix a_b (#1)"]:
            with self.subTest(subject=subject):
                self.assertTrue(self.write_commit(subject).startswith(
                    "Fix a\\_b (#1)\n-"))

    def test_commit_links_to_github(self):
        self.assertIn("<https://github.com/libhal/a/commit/0123456789>",
                      self.write_commit("Fix"))

    def test_index_link_goes_below_the_title(self):
        for before in ["", "\n"]:
            index = libhal_api_changes.add_index_link(
                f"{before}Title\n=====\n\nText\n\nOther\n=====\n")
            self.assertEqual(index.count("api_changes"), 1)
            self.assertLess(index.index("====="), index.index("api_changes"))
            self.assertLess(index.index("api_changes"), index.index("Text"))


@unittest.skipUnless(shutil.which("doxygen"), "Requires Doxygen on PATH")
class ComparisonTest(unittest.TestCase):
    def read_api(self, code):
        with tempfile.TemporaryDirectory(prefix="api-changes-test-") as folder:
            (Path(folder) / "api.hpp").write_text(code)
            subprocess.run(
                ["doxygen", "-"],
                input="INPUT = api.hpp\nGENERATE_HTML = NO\n"
                      "GENERATE_LATEX = NO\nGENERATE_XML = YES\n"
                      "EXTRACT_ALL = YES\nEXTRACT_PRIVATE = YES\nQUIET = YES\n",
                cwd=folder,
                check=True,
                capture_output=True,
                text=True,
            )
            return libhal_api_changes.read_api(Path(folder) / "xml")

    def compare(self, old_code, new_code):
        return libhal_api_changes.write_comparison(
            "1.0.0", self.read_api(old_code), self.read_api(new_code))

    def check_unchanged(self, old_code, new_code):
        self.assertEqual(self.compare(old_code, new_code),
                         "The public API is the same as in 1.0.0.\n")

    def test_lists_added_and_removed(self):
        page = self.compare("namespace hal { void before(); }",
                            "namespace hal { void after(); }")
        added, removed = page.split("Removed\n")
        self.assertIn("- function :cpp:any:`hal::after`", added)
        self.assertIn("- function ``hal::before``", removed)

    def test_added_class_hides_its_members(self):
        page = self.compare("namespace hal { void a(); }",
                            "namespace hal { void a(); class b { public: "
                            "void c(); }; }")
        self.assertIn("hal::b`", page)
        self.assertNotIn("hal::b::c", page)

    def test_changed_overload_shows_only_that_overload(self):
        page = self.compare(
            "namespace hal { void a(int p_x); void a(char p_x); }",
            "namespace hal { void a(long p_x); void a(char p_x); }")
        self.assertIn("- void a(int p_x)", page)
        self.assertIn("+ void a(long p_x)", page)
        self.assertNotIn("char", page)

    def test_changed_enumerator_value(self):
        page = self.compare("namespace hal { enum class a : int { b = 1 }; }",
                            "namespace hal { enum class a : int { b = 2 }; }")
        self.assertIn("- b = 1", page)
        self.assertIn("+ b = 2", page)

    def test_new_private_virtual_is_listed(self):
        page = self.compare(
            "namespace hal { class a { private: int m_b; }; }",
            "namespace hal { class a { private: int m_c; "
            "virtual void driver_d() = 0; }; }")
        self.assertIn("hal::a::driver_d", page)
        self.assertNotIn("m_c", page)

    def test_parameter_names_are_not_changes(self):
        self.check_unchanged("namespace hal { void a(int p_x); }",
                             "namespace hal { void a(int p_y); }")

    def test_inline_namespace_is_not_a_change(self):
        self.check_unchanged(
            "namespace hal { struct a {}; void b(a p_a); }",
            "namespace hal { inline namespace v5 { struct a {}; "
            "void b(hal::v5::a p_a); } }")

    def test_unnamed_union_is_not_a_change(self):
        self.check_unchanged(
            "namespace hal { struct a { union { int b; char c; }; }; }",
            "namespace hal {\n/** Documented */\nstruct a { union { int b; "
            "char c; }; }; }")

    def test_std_specialization_is_not_listed(self):
        self.check_unchanged(
            "namespace hal { struct a {}; }",
            "namespace hal { struct a {}; } namespace std { template<> "
            "struct hash<hal::a> {}; }")

    def test_new_api_lists_everything(self):
        page = libhal_api_changes.write_whole_api(
            "This version starts a new API",
            self.read_api("namespace hal { struct a {}; void b(); }"))
        self.assertIn("starts a new API", page)
        self.assertIn("- struct :cpp:any:`hal::a`", page)
        self.assertIn("- function :cpp:any:`hal::b`", page)


if __name__ == "__main__":
    unittest.main()
