cmake_minimum_required(VERSION 4.5)

project({{ name }} LANGUAGES CXX)

find_package(LibhalCMakeUtil REQUIRED)
find_package(libhal REQUIRED)
find_package(libhal-util REQUIRED)
# The libraries for the target's processor, picked in conanfile.py
foreach(package IN LISTS LIBHAL_PLATFORM_PACKAGES)
    find_package(${package} REQUIRED)
endforeach()

libhal_project_init()

if(NOT LIBHAL_PLATFORM)
    message(FATAL_ERROR
        "LIBHAL_PLATFORM must be set (see conanfile.py's `platform` option)")
endif()

libhal_add_executable({{ name }}
    SOURCES
        main.cpp
        runtime.cpp
        platforms/${LIBHAL_PLATFORM}.cpp
)

target_sources({{ name }} PRIVATE
    FILE_SET CXX_MODULES
    TYPE CXX_MODULES
    FILES resource_list.cppm
)

target_link_libraries({{ name }} PRIVATE
    libhal::libhal
    libhal::util
    ${LIBHAL_PLATFORM_TARGETS}
)

if(CMAKE_CROSSCOMPILING)
    libhal_create_hex_file_from({{ name }})
    libhal_create_binary_file_from({{ name }})
    libhal_print_size_of({{ name }})
    libhal_create_disassembly_from({{ name }})
endif()
