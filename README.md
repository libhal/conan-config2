# Welcome to the conan-config2

## Installation

To install the libhal conan configuration (recommended if you want to use
libhal), execute this command in your command line:

```bash
conan config install https://github.com/libhal/conan-config2.git
```

This will install all of the latest profiles and custom settings for libhal development.

## About This Repository

This repository contains Conan 2.x configuration files for libhal development.
The `.conanignore` file keeps tests, CI workflows, repository metadata, and this
README out of the user's Conan home during `conan config install`.

The repository follows the official Conan 2 home directory layout with regards
to placement of the `profiles` and `settings_user.yml` files.

## What's Included

### 🔧 `conan hal` command

#### `conan hal setup`

Set up your libhal development environment by configuring remotes and installing profiles.

**What it does:**

1. Adds/updates the `libhal` remote repository
2. Generates and installs default system profile if it does not already exist.

#### `conan hal docs`

Generate API documentation using Doxygen and Sphinx. By default, looks for a
`docs/` directory in the current working directory. The docs directory must
contain a `doxygen.conf` and Sphinx `conf.py`.

```bash
# Generate docs (expects ./docs/ in current directory)
conan hal docs

# Generate and open in browser
conan hal docs --open

# Generate with a specific version label (for CI/deployment)
conan hal docs --doc_version 1.0.0

# Specify a custom docs directory path
conan hal docs path/to/docs

# Fail on Sphinx warnings (Doxygen warning policy comes from doxygen.conf)
conan hal docs --warnings-as-errors path/to/docs

# Run documentation command regression tests (also requires Doxygen)
python3 -m pip install -r tests/requirements.txt
python3 -m unittest discover -s tests -v
```

The regression tests also run in GitHub Actions on pull requests and pushes to
`main`, using real Conan, Doxygen and Sphinx installations.

Each build adds an "API changes" page to the docs, which lists what was added,
changed and removed:

- A version is compared with the newest release of the previous minor version,
  such as 4.23.2 with 4.22.0.
- The first version of a major line, such as 5.0.0 and its alphas, starts a new
  API, so its page lists everything.
- `main`, and any other label that isn't a version, shows what each of the newest
  commits changed.

Earlier code is downloaded from the `origin` remote. If that fails, the page
lists the whole API and says that the comparison failed.

Names from the libraries a library requires, such as a base class from
libhal, link to those libraries' docs on the
[API site](https://libhal.github.io/api/):

- The libraries come from the `requirements()` of the `conanfile.py` next to
  the docs directory. Only those with `main` docs on the API site are linked.
- Each link goes to the library's `main` docs, which are always there, while
  each alpha's docs are removed when the next alpha is published.
- The build adds Sphinx's intersphinx extension, the `libhal_docs_names` and
  `libhal_docs_source` extensions and the links to `conf.py`, and puts `conf.py`
  back afterwards.
  Links that `conf.py` already has are kept.
- If the recipe or the API site's list of libraries can't be read, the docs
  build without these links.

C++ names in backticks link to their docs too, in the library itself and in
the ones it requires:

- A name is linked if it's qualified, such as `hal::i2c`, or a call, such as
  `configure()`. A bare word, such as `can`, stays plain text.
- It's looked up as C++ does: in the class it's written in, then that class's
  bases, then the scopes around it. An unqualified call is only linked to
  another library's function if the class inherits it.

Each class, function, enum and so on has a `[source]` link to its declaration on
GitHub:

- It opens the exact commit that the docs were built from, so the line stays
  right when the code changes later.
- The repository comes from the `origin` remote. If it isn't on GitHub, the docs
  build without these links.
- The `local` version has no links, because your changes aren't on GitHub yet.
  To see the links, build with another label, such as `--doc_version main`.
- If the source code of an API can't be found, Sphinx prints a warning, which
  fails a build with `--warnings-as-errors`.
- The theme's "Show Source" link, which opens the page's text file instead of
  the code, is turned off.

**Prerequisites:**

- `doxygen` installed on your system
- Python packages from `docs/requirements.txt` installed
  (`python3 -m pip install -r docs/requirements.txt`)

#### `conan hal update`

This is a short hand for the conan config install command above. This will
simply call `conan config install https://github.com/libhal/conan-config2.git`
which will update this command and all of the profiles.

### 📦 `libhal_app` template

Starts a new libhal application with `conan new`:

```bash
conan new libhal_app -d name=blink_led -o blink_led
cd blink_led
conan build . -pr:a hal/tc/llvm-23 -pr hal/mcu/stm32f103c8
```

The application starts at `main()` in `main.cpp`. The drivers it uses are
listed in `resource_list.cppm`, and each board makes them in
`platforms/<board>.cpp`. The template has one board so far: `stm32f103c8`.

### 📦 `libhal_library` template

Starts a new device library, whose drivers work on every platform:

```bash
conan new libhal_library -d name=garden -o garden
cd garden
conan build . -pr:a hal/tc/llvm-23 -pr hal/os/linux_x86_64 --build=missing
```

It contains an example driver with unit tests, and a test package. On a Mac, use
`hal/os/mac_arm`.

### Custom Settings (`settings_user.yml`)

- **Architecture settings**: Support for ARM Cortex-M processors (M0, M0+, M1, M3, M4, M4F, M7, M7F, M7D, M23, M33, M33F, M35P, M35PF, M55, M85)
- (DEPRECATED) ~~**libc settings**: Options for null, default, or custom C library implementations~~

### Profiles

The configuration includes profiles organized into five categories under
`profiles/hal/`:

#### 1. **Bare Metal Profiles** (`profiles/hal/bare/`)

Architecture-specific bare metal profiles for direct hardware targeting without
an MCU-specific configuration:

- cortex-m0, cortex-m0plus, cortex-m1, cortex-m3, cortex-m4, cortex-m4f
- cortex-m7, cortex-m7d, cortex-m7f
- cortex-m23, cortex-m33, cortex-m33f, cortex-m35p, cortex-m35pf
- cortex-m55, cortex-m85

These profiles set only the architecture and baremetal OS, allowing maximum
flexibility for custom hardware configurations.

#### 2. **MCU Profiles** (`profiles/hal/mcu/`)

Target-specific profiles for microcontrollers including:

- **LPC40 series**: lpc4072, lpc4074, lpc4076, lpc4078, lpc4088
- **STM32 series**: stm32f103c4, stm32f103c6, stm32f103c8, and more
- _More series to come..._

> [!important]
> When using MCU profiles, use the `-pr:a` (apply to all) flag instead of `-pr`
> (host only). This ensures the profile is applied to both build and host
> contexts, allowing the context-aware logic to properly configure each
> environment. Using `-pr` would only apply to the host context and miss
> build-time configuration.

#### 3. **Toolchain Profiles** (`profiles/hal/tc/`)

Compiler toolchain configurations with multiple tiers:

**Sliding window profiles** (for prebuilt binary compatibility):

- `llvm`, `gcc` - Current recommended stable version
- `llvm-prev`, `gcc-prev` - Previous major version (extended support)
- `llvm-next`, `gcc-next` - Next major version (early adopter)

> [!note]
> Currently all three point to the same version (llvm-20, gcc-14) as
> the sliding window is being established. These profiles will differentiate as
> new major versions are released.

**Base version profiles** (auto-detect platform and select latest minor/patch):

- `gcc-14` - Major version with Jinja2 templating for automatic OS/arch detection
- `llvm-20` - Major version with Jinja2 templating for automatic OS/arch detection

The `llvm-20` and `gcc-14` profiles use Jinja2 templating with `detect_api` to
automatically detect your OS and architecture, configuring both host and build
contexts appropriately. This eliminates the need for separate platform-specific
profiles.

See the "Toolchain Version Strategy" section below for guidance on which to use.

> [!WARNING]
> **ARM GCC profiles are deprecated.** The `arm-gcc`, `arm-gcc-prev`,
> `arm-gcc-next`, and version-specific `arm-gcc-*` profiles are deprecated in
> favor of the new multiarch `gcc` profiles. The new `gcc` profiles use the
> `multiarch-gnu-toolchain` package which supports multiple target architectures
> from a single installation. Please migrate to `gcc`, `gcc-prev`, `gcc-next`,
> or `gcc-14` profiles.

#### 4. **BSP Profiles** (`profiles/hal/bsp/`)

Board Support Package profiles:

- mod-lpc40-v5
- mod-stm32f1-v4, mod-stm32f1-v5, mod-stm32f1-p7

> [!important]
> When using MCU profiles, use the `-pr:a` (apply to all) flag instead of `-pr`
> (host only). This ensures the profile is applied to both build and host
> contexts, allowing the context-aware logic to properly configure each
> environment. Using `-pr` would only apply to the host context and miss
> build-time configuration.

#### 5. **OS Profiles** (`profiles/hal/os/`)

Host operating system profiles for native development:

**Auto-detecting profiles** (recommended for most users):

- `linux` - Automatically detects your Linux architecture (ARM or x86_64)
- `mac` - Automatically detects your macOS architecture (ARM or x86_64)
- `windows` - Automatically detects your Windows architecture (ARM or x86_64)

**Architecture-specific profiles** (for explicit control or cross-compilation):

- `linux_arm`, `linux_x86_64`
- `mac_arm`, `mac_x86_64`
- `windows_arm`, `windows_x86_64`

## Using the Profiles

After installation, you can use these profiles with the `-pr` flags:

```bash
# Native build with LLVM (auto-detects your OS and architecture)
conan build . -pr:a hal/tc/llvm

# Native build with specific OS profile and LLVM
conan build . -pr:a hal/tc/llvm -pr:h hal/os/linux

# Cross-compile for STM32F103C8 with LLVM
conan build . -pr:a hal/tc/llvm -pr:h hal/mcu/stm32f103c8

# Cross-compile for bare metal Cortex-M85 with current LLVM
conan build . -pr:a hal/tc/llvm -pr:h hal/bare/cortex-m85

# Build for an LPC4078 with latest GCC 14.x available for your platform
conan build . -pr:a hal/tc/gcc-14 -pr:h hal/mcu/lpc4078

# Build for a LPC4078 MicroMod board with GCC
conan build . -pr:a hal/tc/gcc-14 -pr:h hal/bsp/mod-lpc40-v5
```

> [!IMPORTANT]
> **Profile ordering matters for cross-compilation:** The target profile (e.g.,
> `hal/mcu/stm32f103c8` or `hal/bare/cortex-m85`) must come **after** the
> toolchain profile (`hal/tc/llvm`). Conan processes profiles in order, and
> later profiles override earlier ones. Placing the target profile last ensures
> its settings (like `os=baremetal` and the target architecture) take precedence
> over the auto-detected host settings.

> [!NOTE]
> **Toolchain profiles require `-pr:a` for full functionality:** The `llvm-20`
> and `gcc-14` profiles use Jinja2 templating to configure both host and build
> contexts. Using `-pr:a` (apply to all) ensures that both contexts are
> configured with the toolchain, which is necessary if you want to build tools
> (like ninja or cmake) from source using the compiler for your build platform.

### Toolchain Version Strategy

#### Base vs Specific Versions

**Base version profiles** (e.g., `gcc-14`, `llvm-20`) use Conan version
ranges to automatically select the latest available minor/patch version for your
target platform:

- You automatically benefit from new minor versions without profile changes
- Recommended for most development workflows
- `llvm-20` uses Jinja2 templating to auto-detect your OS and architecture

#### Prebuilt Binary Support & Sliding Window

libhal maintains prebuilt binaries for a **sliding window of compiler**
**versions** to balance resource usage with backward compatibility:

- **`llvm`/`gcc`**: Current recommended stable version (e.g., llvm-20,
  gcc-14)
- **`llvm-prev`/`gcc-prev`**: Previous major version (coming soon - ensures
  users on older versions continue getting prebuilts)
- **`llvm-next`/`gcc-next`**: Next major version (coming soon - for early
  adopters testing upcoming compilers)

Prebuilts are built against these three profiles. Users on specific base
versions (e.g., `llvm-20`) will receive prebuilt support until that version
ages out of the window, at which point we'll provide migration notices.

**Example migration path:**

1. Today: `llvm-20` is current, prebuilts available
2. LLVM 22 is released and LLVM 21 becomes the new current releases
3. Migration path:
   1. `llvm-prev` → `llvm-20`
   2. `llvm` → `llvm-21`
   3. `llvm-next` → `llvm-22`
4. Users on `llvm-20` continue getting prebuilts via `llvm-prev`
5. Eventually: `llvm-20` ages out, migration notice provided

#### Which Profile Should You Use?

**For application/project development:**

- Use **current version profiles** (e.g., `llvm`, `gcc`) to ensure
  maximum compatibility with libhal ecosystem libraries (recommended - all
  prebuilts available)
- Use **base version profiles** (e.g., `llvm-20`, `gcc-14`) for stability
  within a major version while getting minor updates (some libraries may
  require building from source)

**For library development or staying current:**

- Use **`llvm`/`gcc`** to always track the currently recommended stable
  version
- Use **`llvm-next`/`gcc-next`** to test compatibility with upcoming
  versions
- Use **`llvm-prev`/`gcc-prev`** if you need extra time before upgrading
  (note: this will eventually auto-upgrade when the window slides)

> [!important]
> All sliding window profiles (`llvm`, `llvm-prev`, `llvm-next`) will
> eventually force major version upgrades as the support window moves. For
> long-term version stability within a major release, use base version profiles
> like `llvm-20`.

#### Upgrade Frequency

Currently, toolchain versions are updated as frequently as upstream releases
allow while the libhal ecosystem is growing. As the user base expands, we
expect to stabilize around ~6-month cycles between major version upgrades,
dependent on upstream release schedules from ARM, LLVM, RISC-V, and Xtensa
toolchain providers.

## Verifying Installation

To verify the profiles were installed correctly:

```bash
conan profile list
```

You should see profiles under the `hal/` directory.

To check the location of your Conan home directory:

```bash
conan config home
```

## Updating the Configuration

To update to the latest profiles:

```bash
conan config install https://github.com/libhal/conan-config2.git
```

This will overwrite existing configuration with the latest version.

## Additional Resources

- [libhal Documentation](https://libhal.github.io/libhal)
- [Conan 2.x Documentation](https://docs.conan.io/2/)
- [libhal Organization](https://github.com/libhal)
