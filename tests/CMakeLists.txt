# Standalone title-side tests: no cartridge, SDL or engine checkout required.
cmake_minimum_required(VERSION 3.20)
project(ZeldaPortableTests LANGUAGES C)
set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)
enable_testing()
add_executable(zelda_world_canvas_test world_canvas_test.c)
add_test(NAME zelda_world_canvas_test COMMAND zelda_world_canvas_test)
