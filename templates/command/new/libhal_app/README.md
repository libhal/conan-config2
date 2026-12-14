# {{ name }}

A libhal application.

## Build

```bash
conan build . -pr:a hal/tc/llvm-23 -pr hal/mcu/{{ platform | default("stm32f103c8") }}
```

The binary, hex file and disassembly land in
`build/<platform>-<compiler>-<version>/<build type>/`.

To build for another board, pass `-o platform=<board>`. The board needs a
`platforms/<board>.cpp` file.

The profile picks the libhal library for the processor, in
`platform_library()` in `conanfile.py`. Today that's Cortex-M, through
libhal-arm-mcu. To support another processor, add a branch there and its
`self.requires(...)` in `requirements()`, then add a `platforms/<board>.cpp`.

## Layout

| File | What it holds |
| --- | --- |
| `main.cpp` | Your application, starting at `main()`. |
| `resource_list.cppm` | The drivers the application uses. |
| `platforms/<board>.cpp` | How each board makes those drivers. |
| `runtime.cpp` | The crash handler, and no heap. |
| `exception_allocation.cpp` | Memory for exceptions, for libexcept (Arm only). |

To use a new driver, declare a function for it in `resource_list.cppm`. Then
implement that function in each board file.
