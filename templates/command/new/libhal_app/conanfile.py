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

    def platform_libraries(self):
        """The libraries that support the processor the profile targets.

        Each entry is (Conan reference, CMake package, CMake target). Add a
        processor family here when its library supports libhal v5, such as
        libhal-riscv, libhal-mac or libhal-linux.
        """
        if str(self.settings.arch).startswith("cortex-m"):
            return [
                ("libhal-arm-mcu/[>=2.0.0-alpha.9 <3, include_prerelease]",
                 "libhal-arm-mcu", "libhal::arm-mcu"),
                # Exception runtime for bare-metal Arm: smaller and faster
                # than the toolchain's
                ("libexcept/[>=0.1.18 <0.2]",
                 "libexcept", "libexcept::libexcept"),
            ]
        return []

    def validate(self):
        if not self.platform_libraries():
            raise ConanInvalidConfiguration(
                f"No libhal v5 library supports arch={self.settings.arch} "
                "yet. Add one to platform_libraries() in conanfile.py.")

    def requirements(self):
        self.requires("libhal/[>=5.0.0-alpha.37 <6, include_prerelease]")
        self.requires("libhal-util/[>=6.0.0-alpha.25 <7, include_prerelease]")
        for reference, _, _ in self.platform_libraries():
            self.requires(reference)

    def generate(self):
        toolchain = CMakeToolchain(self)
        toolchain.generator = "Ninja"
        toolchain.variables["LIBHAL_PLATFORM"] = str(self.options.platform)

        # CMakeLists.txt finds and links the platform libraries from these
        libraries = self.platform_libraries()
        toolchain.variables["LIBHAL_PLATFORM_PACKAGES"] = ";".join(
            package for _, package, _ in libraries)
        toolchain.variables["LIBHAL_PLATFORM_TARGETS"] = ";".join(
            target for _, _, target in libraries)
        toolchain.generate()
        CMakeDeps(self).generate()

    def build(self):
        cmake = CMake(self)
        cmake.configure()
        cmake.build()
