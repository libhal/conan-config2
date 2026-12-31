cmake_minimum_required(VERSION 4.5)
project(test_package LANGUAGES CXX)

find_package(LibhalCMakeUtil REQUIRED)
find_package({{ name }} REQUIRED)

libhal_project_init()

add_executable(test_package main.cpp)
target_compile_features(test_package PRIVATE cxx_std_23)
target_compile_options(test_package PRIVATE -fno-rtti)
target_link_libraries(test_package PRIVATE {{ name }}::{{ name }})
