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

The app builds for Cortex-M chips through libhal-arm-mcu. To support another
kind of processor, add its libhal library in three places:

1. `self.requires(...)` in `requirements()` in `conanfile.py`
2. `find_package(...)` in `CMakeLists.txt`
3. `target_link_libraries(...)` in `CMakeLists.txt`

Then add a `platforms/<board>.cpp` for the board.

## Layout

| File | What it holds |
| --- | --- |
| `main.cpp` | Your application, starting at `main()`. |
| `resource_list.cppm` | The drivers the application uses. |
| `platforms/<board>.cpp` | How each board makes those drivers. |
| `runtime.cpp` | The crash handler and memory for exceptions. |

To use a new driver, declare a function for it in `resource_list.cppm`. Then
implement that function in each board file.
