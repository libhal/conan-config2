from conan import ConanFile
from conan.errors import ConanInvalidConfiguration
from conan.tools.build import check_min_cppstd
from conan.tools.cmake import CMake, CMakeDeps, CMakeToolchain, cmake_layout


class {{ package_name }}_conan(ConanFile):
    name = "{{ name }}"
    description = "Device drivers for libhal 5"
    settings = "compiler", "build_type", "os", "arch"
    exports_sources = "modules/*", "src/*", "tests/*", "CMakeLists.txt"
    package_type = "static-library"

    def set_version(self):
        # Used if the command line doesn't give a version
        if not self.version:
            self.version = "latest"

    def validate(self):
        check_min_cppstd(self, "23")
        if self.settings.compiler != "clang":
            raise ConanInvalidConfiguration("Use LLVM 23 or newer")

    def build_requirements(self):
        self.tool_requires("cmake/[^4.5.0]")
        self.tool_requires("ninja/[^1.13.1]")
        self.tool_requires("libhal-cmake-util/[^5.0.17]")
        self.test_requires("boost-ext-ut/2.3.1")

    def requirements(self):
        self.requires("libhal/[>=5.0.0-alpha.50 <6, include_prerelease]",
                      transitive_headers=True)
        self.requires("libhal-util/[>=6.0.0-alpha.35 <7, include_prerelease]",
                      transitive_headers=True)

    def layout(self):
        # One build folder for each platform
        cmake_layout(self, build_folder=(
            f"build/{self.settings.os}-{self.settings.arch}"))

    def generate(self):
        toolchain = CMakeToolchain(self)
        toolchain.generator = "Ninja"
        toolchain.generate()
        CMakeDeps(self).generate()

    def build(self):
        cmake = CMake(self)
        cmake.configure()
        cmake.build()
        if not self.conf.get("tools.build:skip_test", default=False):
            cmake.ctest(["--output-on-failure"])

    def package(self):
        CMake(self).install()

    def package_info(self):
        # libhal_install_library() already creates the files that
        # find_package() looks for, so Conan must not generate its own
        self.cpp_info.set_property("cmake_find_mode", "none")
        self.cpp_info.builddirs.append("lib/cmake")
