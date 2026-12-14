{%- set platform = platform | default("stm32f103c8") -%}
from pathlib import Path

from conan import ConanFile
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

    def requirements(self):
        self.requires("libhal/[>=5.0.0-alpha.37 <6, include_prerelease]")
        self.requires("libhal-util/[>=6.0.0-alpha.25 <7, include_prerelease]")
        self.requires(
            "libhal-arm-mcu/[>=2.0.0-alpha.9 <3, include_prerelease]")
        self.requires("libexcept/[>=0.1.18 <0.2]")

    def generate(self):
        toolchain = CMakeToolchain(self)
        toolchain.generator = "Ninja"
        toolchain.variables["LIBHAL_PLATFORM"] = str(self.options.platform)
        toolchain.generate()
        CMakeDeps(self).generate()

    def build(self):
        cmake = CMake(self)
        cmake.configure()
        cmake.build()
