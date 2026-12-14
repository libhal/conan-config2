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

The profile's processor picks the libraries that support it, in
`platform_libraries()` in `conanfile.py`. Today that's Cortex-M, through
libhal-arm-mcu and libexcept.

## Layout

| File | What it holds |
| --- | --- |
| `main.cpp` | Your application, starting at `main()`. |
| `resource_list.cppm` | The drivers the application uses. |
| `platforms/<board>.cpp` | How each board makes those drivers. |
| `runtime.cpp` | The crash handler and memory for exceptions. |

To use a new driver, declare a function for it in `resource_list.cppm`. Then
implement that function in each board file.
