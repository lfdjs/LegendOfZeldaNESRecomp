#!/usr/bin/env bash
# Title policy only; platform orchestration belongs to the pinned engine.
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
NES_ENGINE="${NESRECOMP_ROOT:-$REPO/nesrecomp}"
APP_NAME="ZeldaNES"
CMAKE_TARGET="LegendOfZeldaNESRecomp"
ROM_EXTS="nes"                             # AppRun auto-finds *.nes next to the AppImage
EXTRA_ARGS=""
REGEN_CMD=""                               # generated C is produced in the build tree at configure
PREBUILD_CMD=""
POSTBUILD_CMD=""
# prod/debug -> engine cmake flags (debug adds the window's developer surface).
# EN: Linux portability work defaults to stock; OFF restores the upstream feature build.
# PT-BR: O trabalho de portabilidade Linux usa Stock por padrão; OFF restaura o build completo.
STOCK_ONLY="${ZELDA_PORTABLE_STOCK_ONLY:-ON}"
case "$STOCK_ONLY" in ON|OFF) ;; *) echo "ZELDA_PORTABLE_STOCK_ONLY must be ON or OFF" >&2; exit 2;; esac
PROD_CMAKE_FLAGS=( "-DZELDA_PORTABLE_STOCK_ONLY=$STOCK_ONLY" )
DEBUG_CMAKE_FLAGS=( "-DZELDA_PORTABLE_STOCK_ONLY=$STOCK_ONLY" -DNESRECOMP_DEV_UI=ON )
nes_platform_configure() {
    # EN: Resolve the supplied path before the engine changes its working directory.
    # PT-BR: Resolve o caminho informado antes de o motor mudar o diretório de trabalho.
    [ -f "${NESRECOMP_ROM:-}" ] || { echo 'Supply a USA retail image with --rom PATH.' >&2; exit 2; }
    NESRECOMP_ROM="$(realpath -- "$NESRECOMP_ROM")"
    # EN: Explicitly clear the cached seed path when no discovery file is supplied.
    # PT-BR: Limpa explicitamente o caminho de seeds em cache quando não há arquivo informado.
    if [[ "$STOCK_ONLY" == ON ]]; then
        local seeds="${ZELDA_PORTABLE_SEED_FILE:-}"
        if [[ -n "$seeds" ]]; then
            [ -f "$seeds" ] || { echo "Missing seed file: $seeds" >&2; exit 2; }
            seeds="$(realpath -- "$seeds")"
        fi
        FLAGS+=("-DZELDA_PORTABLE_SEED_FILE=$seeds")
        # EN: Pass local RAM evidence explicitly; an empty value clears stale cache state.
        # PT-BR: Informa evidências RAM locais; valor vazio limpa o estado antigo do cache.
        local capture="${ZELDA_PORTABLE_CAPTURE_FILE:-}"
        if [[ -n "$capture" ]]; then
            [ -f "$capture" ] || { echo "Missing capture file: $capture" >&2; exit 2; }
            capture="$(realpath -- "$capture")"
        fi
        FLAGS+=("-DZELDA_PORTABLE_CAPTURE_FILE=$capture")
    fi
}
source "$NES_ENGINE/tools/build_cycle_linux.sh" "$@"
