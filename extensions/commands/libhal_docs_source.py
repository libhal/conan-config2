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
A Sphinx extension that links each documented API to its source code.

Each class, function, enum and so on gets a [source] link to the line on GitHub
where it's declared, in the exact commit that the docs were built from. Doxygen
writes the file and line of each entry into its XML, and Breathe puts Doxygen's
id of the entry into the page, which is how the two are matched.

An enum's values have no link of their own, because Doxygen doesn't write their
location.
"""

import re
import subprocess
import xml.etree.ElementTree as ElementTree
from pathlib import Path

from docutils import nodes
from sphinx import addnodes
from sphinx.util import logging

logger = logging.getLogger(__name__)

# `using base::read;` repeats a name that's declared somewhere else
USING_DECLARATION = re.compile(r"\s*(export\s+)?using\s+[\w:]+;")


def is_declared_at(name: str, file: Path, line: int) -> bool:
    """Whether a name is in the first lines of the declaration at a line."""
    lines = file.read_text(encoding="utf-8").splitlines()
    if USING_DECLARATION.match(lines[line - 1]):
        return False
    # A template's parameters and a long return type come before the name
    return name in "\n".join(lines[line - 1:line + 7])


def find_declaration(entry, docs_dir: Path) -> tuple:
    """The file and line where an entry of Doxygen's XML is declared."""
    location = entry.find("location")
    if location is None or not location.get("line"):
        return None
    # A function with a separate definition has both. Doxygen can write paths
    # that are relative to the docs directory.
    file = Path(docs_dir, location.get("declfile", location.get("file")))
    line = int(location.get("declline", location.get("line")))

    # Doxygen sometimes writes the line of a using declaration, or of another
    # function with a similar name. The line of the body is right then.
    name = entry.findtext("name", "")
    body = int(location.get("bodystart", "-1"))
    if (body > 0 and location.get("bodyfile") == location.get("file")
            and not is_declared_at(name, file, line)
            and is_declared_at(name, file, body)):
        line = body
    return file.resolve(), line


def read_locations(xml_dir: Path, docs_dir: Path) -> dict:
    """
    The file and line of each entry's declaration, by Doxygen's id.

    A documentation group has None, because it isn't part of the code.
    """
    locations = {}
    for xml_file in xml_dir.glob("*.xml"):
        for entry in ElementTree.parse(xml_file).getroot().iter():
            if entry.tag not in ("compounddef", "memberdef"):
                continue
            declaration = find_declaration(entry, docs_dir)
            if declaration is not None or entry.get("kind") == "group":
                locations[entry.get("id")] = declaration
    return locations


def load_locations(app):
    """Read the locations of every Breathe project once, before the build."""
    app.libhal_locations = {}
    if not app.config.libhal_source_url:
        return
    top = Path(subprocess.run(
        ["git", "rev-parse", "--show-toplevel"], cwd=app.confdir, check=True,
        capture_output=True, text=True).stdout.strip()).resolve()
    docs_dir = Path(app.confdir)
    for xml_dir in getattr(app.config, "breathe_projects", {}).values():
        locations = read_locations(docs_dir / xml_dir, docs_dir)
        for identifier, declaration in locations.items():
            if declaration is None:
                app.libhal_locations[identifier] = None
                continue
            file, line = declaration
            if file.is_relative_to(top):
                path = file.relative_to(top).as_posix()
                app.libhal_locations[identifier] = f"{path}#L{line}"


def add_links(app, doctree):
    if not app.config.libhal_source_url:
        return
    for description in doctree.findall(addnodes.desc):
        if (description.get("domain") != "cpp"
                or description.get("objtype") == "enumerator"):
            continue
        for signature in description.children:
            if isinstance(signature, addnodes.desc_signature):
                add_link(app, signature)


def add_link(app, signature):
    identifiers = []
    for target in signature.findall(nodes.target):
        identifiers.extend(target["ids"])
    if not identifiers:
        # Written by hand in the docs, not taken from the code
        return
    known = [name for name in identifiers if name in app.libhal_locations]
    if not known:
        logger.warning("No source code found for %s", signature.astext(),
                       location=signature)
        return
    location = app.libhal_locations[known[0]]
    if location is None:
        return
    # The same nodes as Sphinx's own linkcode extension, so that themes know
    # how to show them
    text = nodes.inline("", "[source]", classes=["viewcode-link"])
    link = nodes.reference(
        "", "", text, internal=False,
        refuri=f"{app.config.libhal_source_url}/{location}")
    # Next to the name, which is on the last line of a template's signature
    lines = list(signature.findall(addnodes.desc_signature_line))
    if lines:
        lines[-1] += link
    else:
        signature += link


def setup(app):
    # A new commit moves lines, so changing the address rebuilds every page
    app.add_config_value("libhal_source_url", "", "env", str)
    app.connect("builder-inited", load_locations)
    app.connect("doctree-read", add_links)
    return {"parallel_read_safe": True, "parallel_write_safe": True}
