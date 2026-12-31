#!/usr/bin/python
#
# Copyright 2024 - 2025 Khalil Estell and the libhal contributors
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

import logging
import subprocess
import os

# Conan installs every configuration's modules into one folder, so ours start
# with libhal_ to stay apart from others.
import libhal_api_changes
import libhal_docs_links

from pathlib import Path
from conan.api.conan_api import ConanAPI
from conan.api.model import Remote
from conan.errors import ConanException
from conan.cli.command import conan_command, conan_subcommand

logger = logging.getLogger(__name__)


@conan_subcommand()
def hal_setup(conan_api: ConanAPI, parser, subparser, *args):
    """
    Set up libhal development environment (remotes + profiles)
    """

    logger.info("Setting up libhal environment...")

    REPO = "https://libhal.jfrog.io/artifactory/api/conan/trunk-conan"
    REMOTE_NAME = "libhal"

    logger.info("📦 Adding libhal-trunk to conan remotes...")
    REPO_REMOTE = Remote(REMOTE_NAME, REPO)
    logger.debug(f"Remote URL: {REPO}")

    def remote_exists(conan_api: ConanAPI, remote_name: str):
        try:
            conan_api.remotes.get(remote_name)
            return True
        except Exception:
            return False

    try:
        if remote_exists(conan_api, REMOTE_NAME):
            logger.debug(
                f"Remote '{REMOTE_NAME}' already exists, updating...")
            conan_api.remotes.update(REMOTE_NAME, url=REPO)
            logger.info(f"✅ Remote '{REMOTE_NAME}' updated successfully")
        else:
            logger.debug(
                f"Remote '{REMOTE_NAME}' does not exist, adding...")
            conan_api.remotes.add(REPO_REMOTE)
            logger.info(f"✅ Remote '{REMOTE_NAME}' added successfully")
    except Exception as e:
        logger.error(f"❌ Failed to configure remote: {e}")
        return

    try:
        # If this succeeds then there is nothing to do. If it fails, then we
        # should create a default host profile for the user.
        conan_api.profiles.get_default_host()
        logger.info("✅ System already has a default host profile, proceeding!")
    except ConanException:
        logger.info("❌ Default host profile NOT found! Generating one now!")
        HOME_PATH = Path(conan_api.home_folder)
        DEFAULT_PROFILE_PATH = HOME_PATH / "profiles" / "default"
        DETECTED_PROFILE_INFO = conan_api.profiles.detect()
        DEFAULT_PROFILE_PATH.write_text(str(DETECTED_PROFILE_INFO))
        logger.info("✅ Default profile generated!")
        logger.debug(f"🔍 Profile Contents:\n{DETECTED_PROFILE_INFO}")

    logger.info("✅ libhal environment setup COMPLETE 🚀")


@conan_subcommand()
def hal_update(conan_api: ConanAPI, parser, subparser, *args):
    """
    Update the libhal conan configuration to the latest version
    """

    subparser.add_argument('--tag',
                           help='Specific release tag to install (optional)')
    args = parser.parse_args(*args)

    logger.info("📥 Updating libhal conan configuration...")

    # Build the conan config install command
    CONFIG_URL = 'https://github.com/libhal/conan-config2.git'
    cmd = ['conan', 'config', 'install', CONFIG_URL]

    # Add tag argument if specified
    if args.tag:
        cmd.extend(['--args', f'branch={args.tag}'])
        logger.info(f"Installing from: {CONFIG_URL} (tag: {args.tag})")
    else:
        logger.info(f"Installing from: {CONFIG_URL} (latest)")
    try:
        # Run the command
        logger.debug(cmd)
        result = subprocess.run(cmd, timeout=60)
        if result.returncode == 0:
            logger.info("✅ Configuration updated successfully!")
        else:
            logger.error("❌ Failed to update configuration")
            return 1
    except subprocess.TimeoutExpired:
        logger.error("❌ Update timed out after 60 seconds")
        return 1
    except Exception as e:
        logger.error(f"❌ Error during update: {e}")
        return 1

    return 0


@conan_subcommand()
def hal_docs(conan_api: ConanAPI, parser, subparser, *args):
    """
    Generate API documentation using Doxygen and Sphinx
    """
    subparser.add_argument('--doc_version',
                           default='local',
                           help='Version label for the docs (default: local)')
    subparser.add_argument('--open', action='store_true',
                           help='Open the generated docs in a browser')
    subparser.add_argument('--warnings-as-errors', action='store_true',
                           help='Fail if Sphinx emits documentation warnings')
    subparser.add_argument(
        'docs_dir', nargs='?', default=Path.cwd() / "docs", type=Path,
        help='Path to docs directory containing doxygen.conf and sphinx conf.py')
    args = parser.parse_args(*args)

    DOCS_DIR = args.docs_dir.resolve()

    if not DOCS_DIR.exists():
        logger.error(f"❌ No {DOCS_DIR} directory found")
        raise ConanException("API documentation generation failed")

    doxygen_conf = DOCS_DIR / "doxygen.conf"
    if not doxygen_conf.exists():
        logger.error("❌ No docs/doxygen.conf found")
        raise ConanException("API documentation generation failed")

    # Check for doxygen
    try:
        subprocess.run(["doxygen", "--version"],
                       stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE,
                       check=True)
    except (subprocess.SubprocessError, FileNotFoundError):
        logger.error("❌ doxygen is not installed")
        logger.error("""
    Install with:

    macOS:    brew install doxygen
    Ubuntu:   sudo apt install doxygen
    Windows:  winget install -e --id DimitriVanHeesch.Doxygen
""")

        raise ConanException("API documentation generation failed")

    # Check for sphinx-build
    try:
        subprocess.run(["sphinx-build", "--version"],
                       stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE,
                       check=True)
    except (subprocess.SubprocessError, FileNotFoundError):
        logger.error("❌ sphinx-build is not installed")
        logger.error("""
  Install the requirements via:

      python3 -m pip install -r docs/requirements.txt
""")
        raise ConanException("API documentation generation failed")

    VERSION_LABEL = args.doc_version
    output_dir = DOCS_DIR / "build" / VERSION_LABEL

    # Step 1: Run doxygen from docs/
    logger.info("📄 Running doxygen...")
    try:
        result = subprocess.run(["doxygen", "doxygen.conf"],
                                cwd=str(DOCS_DIR),
                                timeout=120)
        if result.returncode != 0:
            logger.error("❌ Doxygen failed")
            raise ConanException("API documentation generation failed")
        logger.info("✅ Doxygen XML generated")
    except subprocess.TimeoutExpired:
        logger.error("❌ Doxygen timed out")
        raise ConanException("API documentation generation failed")

    # Step 2: Write the API changes page
    logger.info("🔍 Looking for API changes...")
    changes_page = libhal_api_changes.write_page(DOCS_DIR, VERSION_LABEL)
    logger.info("✅ API changes page written")

    # Step 3: Link the docs of the libraries this one requires
    links = libhal_docs_links.find_links(conan_api, DOCS_DIR)
    if links:
        logger.info(f"🔗 Linking the docs of {', '.join(links)}")

    # Step 4: Link each API to its source code. A local build may contain changes
    # that aren't on GitHub, so its links would lead to the wrong lines.
    source_url = ""
    if VERSION_LABEL != "local":
        source_url = libhal_docs_links.find_source_url(DOCS_DIR)
        if source_url:
            logger.info(f"🔗 Linking the source code at {source_url}")
        else:
            logger.warning("⚠️ Not linking the source code: the docs aren't in "
                           "a clone of a GitHub repository")

    # Step 5: Run sphinx-build from docs/
    logger.info("📚 Running sphinx-build...")
    env = {**os.environ, "LIBHAL_API_VERSION": VERSION_LABEL}
    if VERSION_LABEL == "local":
        env["LIBHAL_LOCAL_BUILD"] = "1"
    # Lets Sphinx find the libhal_docs_names and libhal_docs_source extensions
    python_path = [str(Path(libhal_docs_links.__file__).parent)]
    if "PYTHONPATH" in env:
        python_path.append(env["PYTHONPATH"])
    env["PYTHONPATH"] = os.pathsep.join(python_path)
    try:
        sphinx_command = ["sphinx-build", "-b", "html"]
        if args.warnings_as_errors:
            # Re-read sources so a previous permissive build cannot hide warnings.
            sphinx_command.extend(["-W", "--keep-going", "-E"])
        sphinx_command.extend(["-D", f"libhal_source_url={source_url}"])
        # Hide the theme's "Show Source" link. It opens the page's text file, so
        # it's easy to confuse with the [source] links to the code.
        sphinx_command.extend(["-D", "html_show_sourcelink=0"])
        sphinx_command.extend([".", str(output_dir)])
        with (libhal_api_changes.added_to_docs(DOCS_DIR, changes_page),
              libhal_docs_links.added_to_conf(DOCS_DIR, links)):
            result = subprocess.run(
                sphinx_command,
                cwd=str(DOCS_DIR),
                env=env,
                timeout=120)
        if result.returncode != 0:
            logger.error("❌ Sphinx build failed")
            logger.error("""
  If you see an error like:

      Extension error:
      Could not import extension breathe (exception: No module named 'breathe')

  Then you need to install the docs requirements:

      python3 -m pip install -r docs/requirements.txt
""")
            raise ConanException("API documentation generation failed")
        logger.info(f"✅ Documentation generated at: {output_dir}")
    except subprocess.TimeoutExpired:
        logger.error("❌ Sphinx build timed out")
        raise ConanException("API documentation generation failed")

    # Step 6: Optionally open in browser
    if args.open:
        import webbrowser
        index_file = output_dir / "index.html"
        if index_file.exists():
            webbrowser.open(f"file://{index_file}")
            logger.info("🌐 Opened docs in browser")
        else:
            logger.error("❌ index.html not found in output")

    return 0


@conan_subcommand()
def hal_flash(conan_api: ConanAPI, parser, subparser, *args):
    """
    Flash binary to target device
    """
    subparser.add_argument('--profile', required=True,
                           help='Profile of the binary to flash')
    subparser.add_argument('--port', help='Serial port for flashing')
    subparser.add_argument('--binary', help='Path to binary file')
    subparser.add_argument('--verify', action='store_true',
                           help='Verify after flashing')
    args = parser.parse_args(*args)

    logger.info(f"Flashing to device on {args.port}...")
    logger.info("TODO: Implement flash command")


@conan_subcommand()
def hal_debug(conan_api: ConanAPI, parser, subparser, *args):
    """
    Start debug session with target device
    """
    subparser.add_argument('--profile', help='Profile to debug')
    subparser.add_argument('--port', help='Debug port')
    subparser.add_argument('--gdb', action='store_true', help='Use GDB')
    args = parser.parse_args(*args)

    logger.info("Starting debug session...")
    logger.info("TODO: Implement debug command")


@conan_command(group="libhal")
def hal(conan_api: ConanAPI, parser, *args):
    """
    libhal development tools for embedded systems
    """
    parser.add_argument(
        '--verbose',
        action='store_true',
        help='Enable verbose output'
    )
    parser.add_argument(
        '--version',
        action='version',
        version='conan-config2: 1.1.1',
        help='Show version and exit'
    )

    parser.epilog = """
Examples:
  conan hal setup
  conan hal update

Use "conan hal <command> --help" for more information on a specific command.
"""

    # Parse args to get verbose flag
    parsed_args, _ = parser.parse_known_args(*args)

    # Configure logging based on verbose flag
    log_level = logging.DEBUG if parsed_args.verbose else logging.INFO
    logging.basicConfig(
        level=log_level,
        format='%(message)s',
        force=True
    )
