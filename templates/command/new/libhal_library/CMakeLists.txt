cmake_minimum_required(VERSION 4.5)
project({{ name }} LANGUAGES CXX)

find_package(LibhalCMakeUtil REQUIRED)
find_package(libhal REQUIRED)
find_package(libhal-util REQUIRED)

libhal_project_init()

libhal_add_library({{ name }}
    MODULES
        modules/{{ package_name }}.cppm
        modules/example_led.cppm
    SOURCES
        src/example_led.cpp
)

target_link_libraries({{ name }}
    PUBLIC
        libhal::libhal
        libhal::util
)

libhal_apply_compile_options({{ name }})
libhal_install_library({{ name }} NAMESPACE {{ name }})

libhal_add_tests({{ name }}
    TEST_NAMES
        example_led
    LINK_LIBRARIES
        libhal::libhal
        libhal::util
    PACKAGES
        libhal
        libhal-util
)
