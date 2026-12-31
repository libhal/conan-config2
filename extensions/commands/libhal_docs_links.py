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

"""
Link a library's API docs to the docs of the libraries it requires.

Names from another library, such as a base class from libhal, become links to
that library's docs on the API site, through Sphinx's intersphinx extension.
The libraries come from the requirements() of the recipe next to the docs
directory. Each link goes to the library's main docs: they always exist, while
the docs of each alpha are removed when the next alpha is published.

The libhal_docs_names extension finds the names that Sphinx leaves as plain
text.

Each API also links to its source code on GitHub, through the
libhal_docs_source extension.
"""

import contextlib
import json
import logging
import re
import subprocess
import urllib.request
from pathlib import Path

logger = logging.getLogger(__name__)

API_SITE = "https://libhal.github.io/api/"
GITHUB_REMOTE = re.compile(
    r"(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)"
    r"([\w.-]+/[\w.-]+?)(?:\.git)?/?")


def required_libraries(conan_api, recipe: Path) -> list:
    """The names of the packages that the recipe's requirements() requires."""
    conanfile = conan_api.local.inspect(str(recipe), remotes=[],
                                        lockfile=None)
    names = []

    def record(reference, **options):
        names.append(reference.split("/")[0])

    conanfile.requires = record
    conanfile.requirements()
    return names


def libraries_with_main_docs() -> set:
    """The names of the libraries that have main docs on the API site."""
    with urllib.request.urlopen(API_SITE + "libraries.json",
                                timeout=30) as response:
        libraries = json.load(response)
    names = set()
    for library in libraries:
        for version in library["versions"]:
            if version["version"] == "main":
                names.add(library["name"])
    return names


def find_links(conan_api, docs_dir: Path) -> dict:
    """
    The docs to link to, by library name.

    Returns no links when the docs have no recipe next to them, or when the
    recipe or the API site's list of libraries can't be read. The docs still
    build then, with names from other libraries as plain text.
    """
    recipe = docs_dir.parent / "conanfile.py"
    if not recipe.exists():
        return {}
    try:
        required = required_libraries(conan_api, recipe)
        published = libraries_with_main_docs()
    except Exception as error:
        logger.warning(f"⚠️ Not linking other libraries' docs: {error}")
        return {}
    links = {}
    for name in required:
        if name in published:
            links[name] = f"{API_SITE}{name}/main/"
    return links


def run_git(directory: Path, *arguments) -> str:
    return subprocess.run(["git", *arguments], cwd=directory, check=True,
                          capture_output=True, text=True).stdout.strip()


def find_source_url(docs_dir: Path) -> str:
    """
    The address on GitHub of the commit that's checked out.

    Returns "" when the docs aren't in a clone of a GitHub repository.
    """
    try:
        remote = GITHUB_REMOTE.fullmatch(
            run_git(docs_dir, "remote", "get-url", "origin"))
        commit = run_git(docs_dir, "rev-parse", "HEAD")
    except (subprocess.SubprocessError, FileNotFoundError):
        return ""
    if remote is None:
        return ""
    return f"https://github.com/{remote.group(1)}/blob/{commit}"


def conf_addition(links: dict) -> str:
    """
    Python to append to a docs conf.py, which turns on intersphinx and the
    libhal_docs_names and libhal_docs_source extensions, and links to each
    library in links.

    A link that conf.py already has, by name or by address, is left as it is.
    """
    return f'''


# Added by conan hal docs for this build only: C++ names link to their docs,
# in this library and in the ones it requires, and each API links to its code.
def _link_names(settings):
    extensions = list(settings.get("extensions", []))
    for extension in ("sphinx.ext.intersphinx", "libhal_docs_names",
                      "libhal_docs_source"):
        if extension not in extensions:
            extensions.append(extension)
    mapping = dict(settings.get("intersphinx_mapping", {{}}))
    addresses = [target[0] for target in mapping.values()]
    for name, address in {links!r}.items():
        if name not in mapping and address not in addresses:
            mapping[name] = (address, None)
    settings["extensions"] = extensions
    settings["intersphinx_mapping"] = mapping


_link_names(globals())
del _link_names
'''


@contextlib.contextmanager
def added_to_conf(docs_dir: Path, links: dict):
    """
    Add the links to the docs' conf.py.

    conf.py is put back on exit, so a build leaves nothing behind in the
    library's repository.
    """
    conf_path = docs_dir / "conf.py"
    conf = conf_path.read_bytes()
    try:
        conf_path.write_bytes(conf + conf_addition(links).encode("utf-8"))
        yield
    finally:
        conf_path.write_bytes(conf)
