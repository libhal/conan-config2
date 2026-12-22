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
A Sphinx extension that links the C++ names written in a library's API docs.

It links two kinds of names that Sphinx and Doxygen leave as plain text:

- Names in backticks, such as `hal::i2c` or `configure()`. A name is looked up
  as C++ does: in the class it's written in, then that class's bases, then the
  scopes around it. The docs of the libraries that intersphinx links are
  searched too.
- Names with template arguments from those libraries, such as
  `hal::ref<hal::i2c>` in a function's parameters.

A bare word such as `can` isn't linked, because it's often not meant as a name.
"""

import re

from docutils import nodes
from sphinx import addnodes
from sphinx.errors import NoUri
from sphinx.ext import intersphinx
from sphinx.transforms.post_transforms import SphinxPostTransform

QUALIFIED_NAME = re.compile(r"(::)?~?[A-Za-z_]\w*(::~?[A-Za-z_]\w*)*")
# A name followed by one pair of parentheses, which can have others inside
CALL = re.compile(r"([^()]*)\((?:[^()]|\([^()]*\))*\)")
# `sizeof(x)` and `void(int)` look like calls. Sphinx warns when it's asked to
# look up a keyword, which fails a strict build, so this has to be all of them.
CPP_KEYWORDS = set("""
    alignas alignof and and_eq asm auto bitand bitor bool break case catch char
    char16_t char32_t char8_t class co_await co_return co_yield compl concept
    const const_cast consteval constexpr constinit continue contract_assert
    decltype default delete do double dynamic_cast else enum explicit export
    extern false float for friend goto if inline int long mutable namespace new
    noexcept not not_eq nullptr operator or or_eq private protected public
    register reinterpret_cast requires return short signed sizeof static
    static_assert static_cast struct switch template this thread_local throw
    true try typedef typeid typename union unsigned using virtual void volatile
    wchar_t while xor xor_eq
""".split())


def without_template_arguments(name: str) -> str:
    """`a::b<c<d>>::e` becomes `a::b::e`."""
    kept = []
    depth = 0
    for character in name:
        if character == "<":
            depth += 1
        elif character == ">":
            depth -= 1
        elif depth == 0:
            kept.append(character)
    return "".join(kept)


def name_to_look_up(text: str) -> str:
    """The C++ name in a piece of code, or "" if it isn't one to link."""
    name = without_template_arguments(text)
    call = CALL.fullmatch(name)
    if call:
        name = call.group(1)
    if not QUALIFIED_NAME.fullmatch(name):
        return ""
    if "::" not in name and not call:
        return ""
    if name.startswith("std::"):
        return ""
    for part in name.split("::"):
        if part in CPP_KEYWORDS:
            return ""
    return name.removeprefix("::")


def full_name(symbol) -> str:
    return without_template_arguments(str(symbol.get_full_nested_name()))


def scopes_around(symbol) -> list:
    """The symbol and the scopes it's in, from the inside out."""
    scopes = []
    while symbol is not None and symbol.identOrOp is not None:
        scopes.append(symbol)
        symbol = symbol.parent
    return scopes


class LinkNames(SphinxPostTransform):
    """Replaces the names in backticks with links to their docs."""

    # Runs before Sphinx resolves its own references, which it does at 10
    default_priority = 5

    def run(self, **options):
        self.domain = self.env.get_domain("cpp")
        self.symbols = {}
        self.classes = {}
        for symbol in self.domain.data["root_symbol"].get_all_symbols():
            if symbol.declaration is None:
                continue
            self.symbols[symbol.declaration.get_newest_id()] = symbol
            if symbol.declaration.objectType == "class":
                self.classes[full_name(symbol)] = symbol
        for literal in list(self.document.findall(nodes.literal)):
            self.link(literal)

    def link(self, literal):
        # Doxygen already links many of the names from the same library
        for child in literal.findall(nodes.Element):
            if isinstance(child, (nodes.reference, addnodes.pending_xref)):
                return
        name = name_to_look_up(literal.astext())
        if not name:
            return

        scope = None
        documented_ids = set()
        parent = literal.parent
        while parent is not None:
            if isinstance(parent, (nodes.reference, addnodes.pending_xref,
                                   addnodes.desc_signature, nodes.title)):
                return
            if isinstance(parent, addnodes.desc):
                for child in parent.children:
                    if isinstance(child, addnodes.desc_signature):
                        documented_ids.update(child["ids"])
                        for identifier in child["ids"]:
                            if scope is None:
                                scope = self.symbols.get(identifier)
            parent = parent.parent

        link = self.look_up(name, scope, literal)
        if link is None:
            return
        # A link from a function's docs to themselves is only noise
        target = link.get("refid") or link["refuri"].split("#")[-1]
        if target not in documented_ids:
            literal.replace_self(link)

    def look_up(self, name, scope, literal):
        for around in scopes_around(scope):
            member = f"{full_name(around)}::{name}"
            link = self.find_here(member, literal)
            if link is None and "::" in name:
                link = self.find_elsewhere(member, literal)
            if link is not None:
                return link
            for base in self.bases_of(around):
                member = f"{base}::{name}"
                link = (self.find_here(member, literal)
                        or self.find_elsewhere(member, literal))
                if link is not None:
                    return link
        link = self.find_here(name, literal)
        # A bare read() could be any library's, so only a qualified name is
        # looked up in the others.
        if link is None and "::" in name:
            link = self.find_elsewhere(name, literal)
        return link

    def bases_of(self, symbol) -> list:
        """The names of a class's bases and of their bases, nearest first."""
        names = []
        remaining = [symbol]
        while remaining:
            derived = remaining.pop(0)
            if (derived.declaration is None
                    or derived.declaration.objectType != "class"):
                continue
            for base in derived.declaration.declaration.bases:
                name = without_template_arguments(str(base.name))
                if name in names:
                    continue
                names.append(name)
                base_class = self.find_class(name, derived)
                if base_class is not None:
                    remaining.append(base_class)
        return names

    def find_class(self, name, scope):
        """The class of this library that a name written in scope means."""
        for around in scopes_around(scope):
            found = self.classes.get(f"{full_name(around)}::{name}")
            if found is not None:
                return found
        return self.classes.get(name)

    def make_reference(self, name):
        return addnodes.pending_xref(
            "", refdomain="cpp", reftype="identifier", reftarget=name,
            refdoc=self.env.docname, refexplicit=True, refwarn=False)

    def find_here(self, name, literal):
        try:
            return self.domain.resolve_xref(
                self.env, self.env.docname, self.app.builder, "identifier",
                name, self.make_reference(name), literal.deepcopy())
        except NoUri:
            return None

    def find_elsewhere(self, name, literal):
        return intersphinx.missing_reference(
            self.app, self.env, self.make_reference(name), literal.deepcopy())


def link_templated_name(app, env, node, content):
    """
    Look up a name with template arguments in the other libraries' docs.

    They list a template by its name alone, and intersphinx only finds exact
    matches.
    """
    if node.get("refdomain") != "cpp" or "<" not in node["reftarget"]:
        return None
    node = node.copy()
    node["reftarget"] = without_template_arguments(node["reftarget"])
    return intersphinx.missing_reference(app, env, node, content)


def setup(app):
    app.setup_extension("sphinx.ext.intersphinx")
    app.add_post_transform(LinkNames)
    app.connect("missing-reference", link_templated_name)
    return {"parallel_read_safe": True, "parallel_write_safe": True}
