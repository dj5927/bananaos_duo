#!/bin/sh
# SPDX-License-Identifier: MIT
# Opt-in environment adapter for a Duo-specific Peel executable, not the RG DS release updater.
# Source only after the stock run-peel script has read its per-game settings.
peel_duo_adreno_env() {
    [ "$#" -eq 2 ] || return 64
    [ "$1" = duolite ] || return 65
    case "$2" in /*/mesa) ;; *) return 64 ;; esac
    local peel_left peel_path peel_part peel_more
    peel_left=${LD_LIBRARY_PATH-}
    peel_path=
    # Eliminate the app's Mesa directory, but retain unrelated search directories.
    while :; do
        peel_more=0
        case "$peel_left" in
            *:*) peel_part=${peel_left%%:*}; peel_left=${peel_left#*:}; peel_more=1 ;;
            *) peel_part=$peel_left ;;
        esac
        case "$peel_part" in
            ""|"$2"|"$2"/) ;;
            *) peel_path=${peel_path:+$peel_path:}$peel_part ;;
        esac
        [ "$peel_more" = 1 ] || break
    done
    if [ -n "$peel_path" ]; then export LD_LIBRARY_PATH="$peel_path"; else unset LD_LIBRARY_PATH; fi
    unset GBM_BACKENDS_PATH
    unset PAN_GLTHREAD_ASYNC_FENCE PAN_GLTHREAD_KEEP_RANGE PAN_BO_KEEP_MAP PAN_BO_CACHE_NO_LABEL
    unset PAN_GLTHREAD_SAFE PAN_JM_OVERLAP
    export PEEL_MENU_TRIM=0 PEEL_DUOLITE_FREEDRENO=1
    # Shared-context compilation and looking ahead in the game's draw list are CORE features.
    # Retain the user's explicit opt-out, and don't allow the skip-draw mode in the initial port.
    case "${AZAHAR_GL_ASYNC_SHADERS-}" in 0) ;; *) export AZAHAR_GL_ASYNC_SHADERS=2 ;; esac
    export PEEL_GL_SHADER_AHEAD="${PEEL_GL_SHADER_AHEAD:-1}"
    # Keep Mesa's disk cache on the data card, not implicit XDG/HOME.
    # The stock launcher sets an absolute state/mesa; also handle direct starts.
    case "${MESA_SHADER_CACHE_DIR-}" in
        /*/duolite-freedreno|/*/duolite-freedreno/) ;;
        /*) export MESA_SHADER_CACHE_DIR="${MESA_SHADER_CACHE_DIR%/}/duolite-freedreno" ;;
        *) export MESA_SHADER_CACHE_DIR="/data/peel/mesa/duolite-freedreno" ;;
    esac
}
