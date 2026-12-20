#!/bin/sh
set -eu
. ./peel-adreno-env.sh
(
    export LD_LIBRARY_PATH=/opt/app/runtime/mesa:/custom/lib:/opt/app/runtime/mesa/
    export GBM_BACKENDS_PATH=/opt/app/runtime/mesa/gbm PAN_GLTHREAD_SAFE=1 PAN_JM_OVERLAP=1
    export MESA_SHADER_CACHE_DIR=/data/peel/shaders AZAHAR_GL_ASYNC_SHADERS=3
    peel_duo_adreno_env duolite /opt/app/runtime/mesa
    [ "$LD_LIBRARY_PATH" = /custom/lib ]
    [ "${GBM_BACKENDS_PATH-unset}" = unset ] && [ "${PAN_GLTHREAD_SAFE-unset}" = unset ]
    [ "${PAN_JM_OVERLAP-unset}" = unset ]
    [ "$AZAHAR_GL_ASYNC_SHADERS" = 2 ] && [ "$PEEL_GL_SHADER_AHEAD" = 1 ]
    [ "$MESA_SHADER_CACHE_DIR" = /data/peel/shaders/duolite-freedreno ] && [ "$PEEL_MENU_TRIM" = 0 ] && [ "$PEEL_DUOLITE_FREEDRENO" = 1 ]
)
(
    export LD_LIBRARY_PATH=/opt/app/runtime/mesa AZAHAR_GL_ASYNC_SHADERS=0 PEEL_GL_SHADER_AHEAD=0
    ! peel_duo_adreno_env rgds /opt/app/runtime/mesa
    [ "$LD_LIBRARY_PATH" = /opt/app/runtime/mesa ]
    peel_duo_adreno_env duolite /opt/app/runtime/mesa
    [ "${LD_LIBRARY_PATH-unset}" = unset ]
    [ "$AZAHAR_GL_ASYNC_SHADERS" = 0 ] && [ "$PEEL_GL_SHADER_AHEAD" = 0 ]
)
(
    unset MESA_SHADER_CACHE_DIR
    peel_duo_adreno_env duolite /opt/app/runtime/mesa
    [ "$MESA_SHADER_CACHE_DIR" = /data/peel/mesa/duolite-freedreno ]
    peel_duo_adreno_env duolite /opt/app/runtime/mesa
    [ "$MESA_SHADER_CACHE_DIR" = /data/peel/mesa/duolite-freedreno ]
    export MESA_SHADER_CACHE_DIR=relative-cache
    peel_duo_adreno_env duolite /opt/app/runtime/mesa
    [ "$MESA_SHADER_CACHE_DIR" = /data/peel/mesa/duolite-freedreno ]
)
printf 'Duo board gate, bundled-driver isolation, async shader defaults and explicit opt-out passed\n'
