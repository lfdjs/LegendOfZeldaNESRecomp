# EN: Isolated Linux Stock build; no Zelda enhancement code or foreign discovery inputs.
# PT-BR: Build Stock Linux isolado; sem código de aprimoramentos nem dados de descoberta de outra revisão.
if(NOT CMAKE_SYSTEM_NAME STREQUAL "Linux")
    message(FATAL_ERROR "Portable Stock is currently a Linux-only validation target")
endif()
if(NOT NESRECOMP_ROM OR NOT EXISTS "${NESRECOMP_ROM}")
    message(FATAL_ERROR "Portable Stock requires NESRECOMP_ROM pointing to a local retail ROM")
endif()
if(ZELDA_EXTRA_ROMS)
    message(FATAL_ERROR "Portable Stock accepts only the compiled cartridge; unset ZELDA_EXTRA_ROMS")
endif()

# EN: Validate the two retail payload identities and the expected iNES board shape.
# The header is not part of the payload hash; the engine still validates board metadata.
# PT-BR: Valida as duas identidades de payload retail e a geometria iNES esperada.
# O cabeçalho não integra o hash do payload; o motor ainda valida os metadados da placa.
find_package(Python3 3.11 REQUIRED COMPONENTS Interpreter)
execute_process(COMMAND "${Python3_EXECUTABLE}" -c
"import sys, hashlib, zlib
d=open(sys.argv[1], 'rb').read()
if len(d)!=131088 or d[:4]!=b'NES\\x1a' or d[4]!=8 or d[5]!=0 or (d[6]&4) or ((d[6]>>4)|(d[7]&240))!=1 or not (d[6]&2):
    sys.exit('Expected 128 KiB MMC1 battery-backed iNES cartridge without trainer')
p=d[16:]
sha=hashlib.sha256(p).hexdigest()
known={'085e5397a3487357c263dfa159fb0fe20a5f3ea8ef82d7af6a7e848d3b9364e8':'USA PRG0','ec0d4ebf6d2fcecd1d95fef7329954efe79676959bc281ea908b226459bc6dc2':'USA Rev A (PRG1)'}
if sha not in known:
    sys.exit('Unsupported Stock payload SHA256: '+sha)
print('%s CRC32=%08x SHA256=%s' % (known[sha], zlib.crc32(p)&0xffffffff, sha))"
    "${NESRECOMP_ROM}"
    RESULT_VARIABLE _stock_result OUTPUT_VARIABLE _stock_identity
    ERROR_VARIABLE _stock_error OUTPUT_STRIP_TRAILING_WHITESPACE)
if(NOT _stock_result EQUAL 0)
    message(FATAL_ERROR "Portable Stock cartridge validation failed: ${_stock_error}")
endif()
message(STATUS "Portable Stock cartridge: ${_stock_identity}")

# EN: Optional locally observed ROM instruction starts, bound to the payload hash.
# PT-BR: Pontos de entrada ROM observados localmente, vinculados ao hash do payload.
set(ZELDA_PORTABLE_SEED_FILE "" CACHE FILEPATH "Local stock seed file from portable_baseline.py")
set(_stock_discovery "")
# EN: Compute the identity even when only RAM captures are supplied.
# PT-BR: Calcula a identidade mesmo quando apenas capturas RAM são informadas.
string(REGEX MATCH "SHA256=([0-9a-f]+)$" _stock_match "${_stock_identity}")
set(_stock_payload_sha "${CMAKE_MATCH_1}")
if(ZELDA_PORTABLE_SEED_FILE)
    get_filename_component(_stock_seeds "${ZELDA_PORTABLE_SEED_FILE}" ABSOLUTE BASE_DIR "${CMAKE_CURRENT_SOURCE_DIR}")
    if(NOT EXISTS "${_stock_seeds}")
        message(FATAL_ERROR "Portable Stock seed file not found: ${_stock_seeds}")
    endif()
    file(STRINGS "${_stock_seeds}" _stock_seed_header LIMIT_COUNT 1)
    if(NOT _stock_payload_sha OR NOT _stock_seed_header STREQUAL "# payload-sha256=${_stock_payload_sha}")
        message(FATAL_ERROR "Portable Stock seed file belongs to a different cartridge or lacks identity")
    endif()
    list(APPEND _stock_discovery SEED_FILE "${_stock_seeds}")
    message(STATUS "Portable Stock seeds: ${_stock_seeds}")
endif()

# EN: RAM evidence is optional, local and revision-bound. The engine validates
# captured instruction bytes and runtime RAM views; never disable those guards.
# PT-BR: Evidência RAM é opcional, local e vinculada à revisão. O motor valida
# bytes de instruções e views RAM em execução; nunca desative essas guardas.
set(ZELDA_PORTABLE_CAPTURE_FILE "" CACHE FILEPATH "Local stock RAM captures")
if(ZELDA_PORTABLE_CAPTURE_FILE)
    get_filename_component(_stock_capture "${ZELDA_PORTABLE_CAPTURE_FILE}" REALPATH BASE_DIR "${CMAKE_CURRENT_SOURCE_DIR}")
    get_filename_component(_stock_local "${CMAKE_CURRENT_SOURCE_DIR}/local" REALPATH)
    string(FIND "${_stock_capture}" "${_stock_local}/" _stock_local_prefix)
    if(NOT EXISTS "${_stock_capture}" OR NOT _stock_local_prefix EQUAL 0)
        message(FATAL_ERROR "Portable Stock capture must exist under the ignored local/ directory")
    endif()
    file(STRINGS "${_stock_capture}" _stock_capture_header LIMIT_COUNT 1)
    if(NOT _stock_payload_sha OR NOT _stock_capture_header STREQUAL "# payload-sha256=${_stock_payload_sha}")
        message(FATAL_ERROR "Portable Stock capture belongs to a different cartridge or lacks identity")
    endif()
    list(APPEND _stock_discovery CAPTURE_FILE "${_stock_capture}")
    message(STATUS "Portable Stock local RAM capture: ${_stock_capture}")
endif()

# EN: Check the desktop dependency before bootstrapping the recompiler.
# The engine consumes the SDL2 CONFIG package and its SDL2::SDL2 target.
# PT-BR: Verifica a dependência desktop antes de construir o recompilador.
# O motor utiliza o pacote CONFIG do SDL2 e seu alvo SDL2::SDL2.
find_package(SDL2 CONFIG QUIET)
if(NOT SDL2_FOUND OR NOT TARGET SDL2::SDL2)
    message(FATAL_ERROR
        "SDL2 development package not found. Install SDL2 or an SDL2-compatible "
        "development package providing SDL2Config.cmake and SDL2::SDL2. "
        "Pacote de desenvolvimento SDL2 nao encontrado. Instale o pacote da "
        "distribuicao ou configure SDL2_DIR com o diretorio do SDL2Config.cmake.")
endif()
message(STATUS "Portable Stock SDL2 config: ${SDL2_DIR}")

# EN: Do not share the upstream multi-image allowlist or optional HD/voxel hooks.
# Default discovery operates on the actual ROM; the engine owns the stock
# framebuffer, input, audio, saves and launcher. Keep the native PRG guards.
# PT-BR: Não compartilha a lista multi-imagem upstream nem hooks opcionais HD/voxel.
# A descoberta padrão usa a ROM real; o motor fornece framebuffer original,
# entrada, áudio, saves e launcher. Mantém as guardas de PRG nativo.
set(NESRECOMP_CYC_EXTRA_ROM_SHA256 "")
include("${NESRECOMP_ROOT}/runner/cyc/project.cmake")
nesrecomp_add_cycle_game(LegendOfZeldaNESRecomp
    ROM "${NESRECOMP_ROM}"
    GAME_CONFIG "${CMAKE_CURRENT_SOURCE_DIR}/config/cycle/game-cycle-portable-stock.toml"
    RECOMPILER "${NESRECOMP_HOST_COMPILER}"
    ${_stock_discovery}
    GAME_ID "legend-of-zelda-us" PLAYERS 1 REGION NTSC
    BOXART "${CMAKE_CURRENT_SOURCE_DIR}/assets/boxart.tga")
target_compile_definitions(LegendOfZeldaNESRecomp PRIVATE NESRECOMP_NATIVE_PRG_GUARDS=1)

# EN: Fail rather than silently producing a headless executable when SDL is absent.
# PT-BR: Falha em vez de produzir silenciosamente um executável sem janela quando SDL está ausente.
get_target_property(_stock_sdl LegendOfZeldaNESRecomp NESRECOMP_CYC_SDL)
if(NOT _stock_sdl)
    message(FATAL_ERROR "Portable Stock desktop requires SDL2 development files (SDL2Config.cmake)")
endif()
message(STATUS "Portable Stock: SDL2 desktop, original presentation, no title enhancements")
