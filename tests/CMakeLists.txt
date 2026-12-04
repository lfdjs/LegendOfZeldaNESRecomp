# EN: Standalone title-side tests: no cartridge, SDL or engine checkout required.
# PT-BR: Testes independentes do jogo: dispensam cartucho, SDL e o código do motor.
cmake_minimum_required(VERSION 3.20)
project(ZeldaPortableTests LANGUAGES C)
# EN: Require C11 to match the main project and avoid compiler-dependent defaults.
# PT-BR: Exige C11 para acompanhar o projeto principal e evitar padrões dependentes do compilador.
set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)
# EN: Register the existing differential canvas test with CTest, without building the game.
# PT-BR: Registra no CTest o teste diferencial de composição existente, sem compilar o jogo.
enable_testing()
add_executable(zelda_world_canvas_test world_canvas_test.c)
add_test(NAME zelda_world_canvas_test COMMAND zelda_world_canvas_test)
