# {{ name }}

Device drivers for libhal 5. They only use libhal's interfaces, so they work on
every platform.

## Build

Build the library for your computer, and run the unit tests and clang-tidy:

```bash
# On Linux, use hal/os/linux_x86_64 instead
conan build . -pr:a hal/tc/llvm-23 -pr hal/os/mac_arm --build=missing
```

Create the package for a microcontroller:

```bash
conan create . -pr:a hal/tc/llvm-23 -pr hal/mcu/stm32f103c8 --build=missing
```

An application can then use it with `self.requires("{{ name }}/latest")` in its
`conanfile.py`.

## Layout

| File | What it holds |
| --- | --- |
| `conanfile.py` | The recipe: how to build and package the library. |
| `CMakeLists.txt` | The list of source files. |
| `modules/{{ package_name }}.cppm` | The module that applications import. |
| `modules/soil_probe.cppm` | The API of the example driver. |
| `src/soil_probe.cpp` | The implementation of the example driver. |
| `tests/soil_probe.test.cpp` | The unit tests of the example driver. |
| `test_package/` | A small program that checks the package. |

`soil_probe` is an example. Replace it with your own driver.
