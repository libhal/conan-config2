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
Writes the API changes page of a library's docs.

The page compares the library's public API with the newest release of the
previous minor version, such as 4.23.2 with 4.22.0. The first version of a
major line, such as 5.0.0, starts a new API, so its page lists everything.

Both APIs are read from Doxygen's XML output. The earlier release is downloaded
and goes through the same Doxygen as the version being documented.
"""

import re
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ElementTree

from contextlib import contextmanager
from pathlib import Path

# Libraries specialize templates from these, but they aren't the library's API
OTHER_NAMESPACES = ["std", "mp_units"]

COMMAND_TIMEOUT_SECONDS = 120

# Added to the end of index.rst
INDEX_LINK = """

.. toctree::
   :caption: Releases

   api_changes
"""


class Symbol:
    """A named part of an API, such as a class, or a function's overloads"""

    def __init__(self, name: str, kind: str):
        self.name = name
        self.kind = kind
        # The text to show for each declaration, by the text to compare it
        # with. They differ in what can change without changing the API, such
        # as the names of parameters.
        self.declarations = {}


# =============================== Find a release ==============================


def run(command: list, cwd: Path, stdin: str = None) -> str:
    """Run a command and return what it prints. Raises if it fails."""
    result = subprocess.run(
        command, cwd=str(cwd), input=stdin, capture_output=True, text=True,
        timeout=COMMAND_TIMEOUT_SECONDS)
    if result.returncode != 0:
        raise RuntimeError(f"{' '.join(command)} failed:\n{result.stderr}")
    return result.stdout


def parse_release(text: str) -> tuple:
    """Get (major, minor, patch) from text like "4.23.2", or None"""
    match = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", text)
    if match is None:
        return None
    return (int(match.group(1)), int(match.group(2)), int(match.group(3)))


def list_releases(repository_url: str, cwd: Path) -> list:
    """Get the (major, minor, patch) of every release tag, oldest first"""
    releases = []
    for line in run(["git", "ls-remote", "--tags", "--refs",
                     repository_url], cwd).splitlines():
        release = parse_release(line.split("refs/tags/")[-1])
        if release is not None:
            releases.append(release)
    releases.sort()
    return releases


def find_previous_release(version: str,
                          docs_dir: Path,
                          releases: list) -> tuple:
    """
    Choose the release to compare a version with.

    Args:
        version: What is being documented: a version such as 4.23.2 or
            5.0.0-alpha.37, or anything else for a branch or commit
        docs_dir: Path to the docs. A branch holds the next version of the
            line its folder is for, such as 5 for v5/docs.
        releases: Every release, oldest first

    Returns:
        tuple: (major, minor, patch) of the newest earlier release whose major
        version is the same and whose minor version is lower, or None if the
        version starts a new API
    """
    current = parse_release(version.split("-")[0])
    line_folder = re.fullmatch(r"v(\d+)", docs_dir.parent.name)
    if current is not None:
        major = current[0]
    elif line_folder is not None:
        major = int(line_folder.group(1))
    elif releases:
        major = releases[-1][0]
    else:
        return None

    previous = None
    for release in releases:
        if release[0] != major:
            continue
        if current is not None and release[1] >= current[1]:
            continue
        previous = release
    return previous


# ================================ Read an API ================================


def public_name(name: str) -> str:
    """Remove inline namespaces, so hal::v5::i2c becomes hal::i2c"""
    return re.sub(r"::v\d+(?=::|$)", "", name)


def tidy(code: str) -> str:
    """Write code the way a person would, from how Doxygen writes it"""
    # Doxygen makes up a new name for an unnamed type in every build
    code = re.sub(r"[\w:]*@\d+", "(unnamed)", public_name(code))
    code = re.sub(r"\s+", " ", code).strip()
    code = re.sub(r"<\s+", "<", code)
    code = re.sub(r"\s+>", ">", code)
    return re.sub(r"\s+([&*]+)", r"\1", code)


def read_text(element, tag: str) -> str:
    """Get the code inside one of an element's tags, or an empty string"""
    child = element.find(tag)
    if child is None:
        return ""
    return tidy("".join(child.itertext()))


def declare_parameters(element, with_names: bool) -> str:
    """Write a function's or template's parameters, separated by commas"""
    parameters = []
    for parameter in element.findall("param"):
        declaration = read_text(parameter, "type")
        name = read_text(parameter, "declname")
        if with_names and name:
            declaration += f" {name}"
        declaration += read_text(parameter, "array")
        default = read_text(parameter, "defval")
        if default:
            declaration += f" = {default}"
        parameters.append(declaration)
    return ", ".join(parameters)


def declare_template(element, with_names: bool) -> str:
    """Write the template<...> that starts a declaration, if it has one"""
    template = element.find("templateparamlist")
    if template is None:
        return ""
    declaration = f"template<{declare_parameters(template, with_names)}> "
    constraint = read_text(element, "requiresclause")
    if constraint:
        declaration += f"requires {constraint} "
    return declaration


def declare_function(member, with_names: bool) -> str:
    """Write a function's declaration"""
    declaration = declare_template(member, with_names)
    for keyword in ["static", "explicit", "constexpr"]:
        if member.get(keyword) == "yes":
            declaration += f"{keyword} "
    if member.get("virt") in ["virtual", "pure-virtual"]:
        declaration += "virtual "
    return_type = read_text(member, "type")
    if return_type:
        declaration += f"{return_type} "
    declaration += read_text(member, "name")
    declaration += f"({declare_parameters(member, with_names)})"
    for keyword in ["const", "noexcept"]:
        if member.get(keyword) == "yes":
            declaration += f" {keyword}"
    if member.get("virt") == "pure-virtual":
        declaration += " = 0"
    if re.search(r"=\s*delete$", read_text(member, "argsstring")):
        declaration += " = delete"
    return declaration


def declare_class(compound, with_names: bool) -> str:
    """Write the first line of a class's definition"""
    declaration = declare_template(compound, with_names)
    name = read_text(compound, "compoundname").split("::")[-1]
    declaration += f"{compound.get('kind')} {name}"
    if compound.get("final") == "yes":
        declaration += " final"
    bases = []
    for base in compound.findall("basecompoundref"):
        if base.get("prot") == "public":
            bases.append(f"public {tidy(''.join(base.itertext()))}")
    if bases:
        declaration += f" : {', '.join(bases)}"
    return declaration


def declare(element, kind: str, with_names: bool) -> str:
    """Write the declaration of a class or of a member, on one line"""
    if kind in ["class", "struct", "union"]:
        return declare_class(element, with_names)
    if kind == "concept":
        return read_text(element, "initializer")
    if kind == "function":
        return declare_function(element, with_names)

    type_name = read_text(element, "type")
    name = read_text(element, "name")
    if kind == "enum":
        return f"enum {name} : {type_name}" if type_name else f"enum {name}"
    if kind == "typedef":
        template = declare_template(element, with_names)
        return f"{template}using {name} = {type_name}"
    return f"{type_name} {name}{read_text(element, 'argsstring')}"


def add_symbol(symbols: dict, name: str, kind: str, element):
    """Add a declaration to the symbol with this name"""
    if name not in symbols:
        symbols[name] = Symbol(name, kind)
    # Code can spell a name with or without its namespace
    key = declare(element, kind, False).replace("hal::", "")
    symbols[name].declarations[key] = declare(element, kind, True)


def is_public(member) -> bool:
    """
    Check if code outside of a class can depend on one of its members.

    This includes private virtual functions, since the classes that implement
    an interface override them.
    """
    if member.get("prot") in ["public", "protected"]:
        return True
    return member.get("virt") in ["virtual", "pure-virtual"]


def read_member(symbols: dict, scope: str, member):
    """Add one member of a namespace or class to symbols"""
    kind = member.get("kind")
    type_name = read_text(member, "type")
    if kind == "friend":
        if type_name.split(" ")[0] in ["class", "struct"]:
            return
        kind = "function"
    if kind not in ["function", "variable", "typedef", "enum"]:
        return
    if not is_public(member):
        return
    if read_text(member, "name") == "(unnamed)":
        # Doxygen lists the members of an unnamed union separately
        return

    name = f"{scope}::{read_text(member, 'name')}"
    add_symbol(symbols, name, kind, member)
    for value in member.findall("enumvalue"):
        value_name = f"{name}::{read_text(value, 'name')}"
        symbols[value_name] = Symbol(value_name, "enumerator")
        initializer = read_text(value, "initializer")
        declaration = f"{read_text(value, 'name')} {initializer}".strip()
        symbols[value_name].declarations[declaration] = declaration


def read_api(xml_dir: Path) -> dict:
    """
    Read the public API from Doxygen's XML output.

    Args:
        xml_dir: Path to the folder that holds index.xml

    Returns:
        dict: Each Symbol by its full name
    """
    symbols = {}
    index = ElementTree.parse(xml_dir / "index.xml").getroot()
    for entry in index.findall("compound"):
        kind = entry.get("kind")
        if kind not in ["namespace", "class", "struct", "union", "concept"]:
            continue
        path = xml_dir / f"{entry.get('refid')}.xml"
        compound = ElementTree.parse(path).getroot().find("compounddef")
        name = read_text(compound, "compoundname")
        if name.split("::")[0] in OTHER_NAMESPACES:
            continue
        if compound.get("prot", "public") == "private":
            continue
        if kind != "namespace":
            add_symbol(symbols, name, kind, compound)
        for section in compound.findall("sectiondef"):
            for member in section.findall("memberdef"):
                read_member(symbols, name, member)
    return symbols


def run_doxygen(docs_dir: Path) -> dict:
    """Run Doxygen in a release's docs and read the API it finds"""
    config = (docs_dir / "doxygen.conf").read_text(encoding="utf-8")
    # Only the XML matters here, not what is wrong with an old release's
    # comments
    config += ("\nOUTPUT_DIRECTORY = build\nGENERATE_XML = YES\n"
               "XML_OUTPUT = xml\nGENERATE_HTML = NO\nHAVE_DOT = NO\n"
               "WARN_AS_ERROR = NO\n")
    run(["doxygen", "-"], docs_dir, config)
    return read_api(docs_dir / "build" / "xml")


def read_release_api(repository_url: str,
                     release_name: str,
                     docs_dir: Path,
                     docs_path: Path) -> dict:
    """
    Download a release and read its public API.

    Args:
        repository_url: URL of the library's git repository
        release_name: The release's tag, such as 4.22.0
        docs_dir: Path to the docs of the version being documented
        docs_path: Path of those docs in the repository, such as v4/docs

    Returns:
        dict: Each Symbol by its full name
    """
    with tempfile.TemporaryDirectory() as temp_dir:
        repository = Path(temp_dir) / "repository"
        run(["git", "-c", "advice.detachedHead=false", "clone", "--quiet",
             "--depth", "1", "--branch", release_name, repository_url,
             str(repository)], Path(temp_dir))

        # Read both versions with the same settings, so that a change to the
        # settings doesn't look like a change to the API
        current_docs = (repository / docs_path).parent / "current_docs"
        shutil.copytree(docs_dir, current_docs,
                        ignore=shutil.ignore_patterns("build", ".venv"))

        # The release's own settings are for when its files were in other
        # folders. Before a repository held several major versions, its docs
        # were in the top folder.
        for release_docs in [current_docs, repository / docs_path,
                             repository / "docs"]:
            if not (release_docs / "doxygen.conf").exists():
                continue
            api = run_doxygen(release_docs)
            if api:
                return api
    raise RuntimeError(f"Doxygen found no public API in {release_name}")


# =============================== Write the page ==============================


def is_member_of_any(name: str, parents: dict) -> bool:
    """Check if a symbol is inside of any of the given symbols"""
    scope = name
    while "::" in scope:
        scope = scope.rpartition("::")[0]
        if scope in parents:
            return True
    return False


def link(name: str) -> str:
    """Write a symbol's name as a link to its docs"""
    if re.fullmatch(r"[\w:]+", name):
        return f":cpp:any:`{name}`"
    # Sphinx can't look up names such as operators and destructors
    return f"``{name}``"


def list_symbols(title: str, symbols: dict, has_docs: bool) -> str:
    """Write a section that lists symbols, leaving out members of listed ones"""
    lines = []
    for name in sorted(symbols):
        if is_member_of_any(name, symbols):
            continue
        shown_name = link(name) if has_docs else f"``{name}``"
        lines.append(f"- {symbols[name].kind} {shown_name}\n")
    if not lines:
        return ""
    return f"{title}\n{'-' * len(title)}\n\n{''.join(lines)}\n"


def list_changes(old_api: dict, new_api: dict) -> str:
    """Write a section that shows how the symbols in both APIs changed"""
    section = ""
    for name in sorted(new_api):
        if name not in old_api:
            continue
        old = old_api[name].declarations
        new = new_api[name].declarations
        lines = []
        for key in sorted(old):
            if key not in new:
                lines.append(f"     - {old[key]}\n")
        for key in sorted(new):
            if key not in old:
                lines.append(f"     + {new[key]}\n")
        if lines:
            section += (f"- {new_api[name].kind} {link(name)}\n\n"
                        f"  .. code-block:: diff\n\n{''.join(lines)}\n")
    if not section:
        return ""
    return f"Changed\n-------\n\n{section}"


def without(api: dict, other: dict) -> dict:
    """Get the symbols of an API that another one doesn't have"""
    result = {}
    for name in api:
        if name not in other:
            result[name] = api[name]
    return result


def write_new_api(api: dict) -> str:
    """Write the page of a version that starts a new API"""
    return ("This version starts a new API, so this page lists all of it "
            "instead of comparing it\nto an earlier version. Members are in "
            "the docs of each class.\n\n"
            + list_symbols("New", api, True))


def write_comparison(old_name: str, old_api: dict, new_api: dict) -> str:
    """Write the page of a version that changes an earlier API"""
    sections = (list_symbols("Added", without(new_api, old_api), True)
                + list_changes(old_api, new_api)
                + list_symbols("Removed", without(old_api, new_api), False))
    if not sections:
        return f"The public API is the same as in {old_name}.\n"
    return f"Changes to the public API since {old_name}.\n\n{sections}"


def write_page(docs_dir: Path, version: str) -> str:
    """
    Write the API changes page, in reStructuredText.

    Args:
        docs_dir: Path to the library's docs, after Doxygen has run
        version: What is being documented, such as 4.23.2 or main

    Returns:
        str: The page
    """
    new_api = read_api(docs_dir / "build" / "xml")
    repository_url = run(["git", "remote", "get-url", "origin"],
                         docs_dir).strip()
    releases = list_releases(repository_url, docs_dir)
    previous = find_previous_release(version, docs_dir, releases)

    if previous is None:
        body = write_new_api(new_api)
    else:
        previous_name = f"{previous[0]}.{previous[1]}.{previous[2]}"
        top = run(["git", "rev-parse", "--show-toplevel"], docs_dir).strip()
        docs_path = docs_dir.resolve().relative_to(Path(top).resolve())
        old_api = read_release_api(repository_url, previous_name, docs_dir,
                                   docs_path)
        body = write_comparison(previous_name, old_api, new_api)
    return f"API changes\n===========\n\n{body}"


@contextmanager
def added_to_docs(docs_dir: Path, page: str):
    """
    Add the page to the docs, with a link from their first page.

    Both files are put back on exit, so a build leaves nothing behind in the
    library's repository.
    """
    page_path = docs_dir / "api_changes.rst"
    index_path = docs_dir / "index.rst"
    index = index_path.read_bytes()
    try:
        page_path.write_text(page, encoding="utf-8")
        index_path.write_bytes(index + INDEX_LINK.encode())
        yield
    finally:
        index_path.write_bytes(index)
        page_path.unlink(missing_ok=True)
