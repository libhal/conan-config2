{%- set platform = platform | default("stm32f103c8") -%}
from pathlib import Path

from conan import ConanFile
from conan.errors import ConanInvalidConfiguration
from conan.tools.cmake import CMake, CMakeDeps, CMakeToolchain, cmake_layout


class Application(ConanFile):
    name = "{{ name }}"
    settings = "compiler", "build_type", "os", "arch"
    # The board to build for: the file platforms/<platform>.cpp
    options = {"platform": ["ANY"]}
    default_options = {"platform": "{{ platform }}"}

    def layout(self):
        build_path = Path("build") / (
            str(self.options.platform) + "-" +
            str(self.settings.compiler) + "-" +
            str(self.settings.compiler.version)
        )
        cmake_layout(self, build_folder=str(build_path))

    def build_requirements(self):
        self.tool_requires("cmake/[^4.5.0]")
        self.tool_requires("ninja/[^1.13.1]")
        self.tool_requires("libhal-cmake-util/[^5.0.17]")

    def platform_library(self):
        """The libhal library for the processor the profile targets.

        Returns the part after "libhal-", e.g. "arm-mcu" for libhal-arm-mcu,
        or None if no libhal library supports the target yet.
        """
        if str(self.settings.arch).startswith("cortex-m"):
            return "arm-mcu"
        # Add other targets here as their libhal libraries support v5, e.g.
        # "riscv" for RISC-V, "mac" for os=Macos, "linux" for os=Linux
        return None

    def validate(self):
        if self.platform_library() is None:
            raise ConanInvalidConfiguration(
                f"No libhal library supports os={self.settings.os} "
                f"arch={self.settings.arch} yet")

    def requirements(self):
        self.requires("libhal/[>=5.0.0-alpha.37 <6, include_prerelease]")
        self.requires("libhal-util/[>=6.0.0-alpha.25 <7, include_prerelease]")

        library = self.platform_library()
        if library == "arm-mcu":
            self.requires(
                "libhal-arm-mcu/[>=2.0.0-alpha.17 <3, include_prerelease]")
            # Optional: faster than the toolchain's exception runtime. See
            # exception_allocation.cpp.
            self.requires("libexcept/[>=0.1.18 <0.2]")

    def generate(self):
        toolchain = CMakeToolchain(self)
        toolchain.generator = "Ninja"
        toolchain.variables["LIBHAL_PLATFORM"] = str(self.options.platform)
        toolchain.variables["LIBHAL_PLATFORM_LIBRARY"] = self.platform_library()
        toolchain.generate()
        CMakeDeps(self).generate()

    def build(self):
        cmake = CMake(self)
        cmake.configure()
        cmake.build()
