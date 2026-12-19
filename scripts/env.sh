#!/usr/bin/env bash
# Source from the repository root:
#   source scripts/env.sh
# Sourced into the caller's shell, so it must not change shell options.

O2N_ROOT="${O2N_ROOT:-$(pwd)}"
export O2N_ROOT

if [ -f "$O2N_ROOT/.env" ]; then
    set -a
    # shellcheck disable=SC1091
    . "$O2N_ROOT/.env"
    set +a
fi

if [ -z "${DEVKITPRO:-}" ]; then
    for candidate in /opt/devkitpro "$HOME/devkitpro"; do
        if [ -d "$candidate" ]; then
            DEVKITPRO="$candidate"
            break
        fi
    done
fi
export DEVKITPRO="${DEVKITPRO:-/opt/devkitpro}"
export DEVKITARM="$DEVKITPRO/devkitARM"
export DEVKITA64="$DEVKITPRO/devkitA64"
export PATH="$DEVKITPRO/tools/bin:$DEVKITPRO/devkitA64/bin:$PATH"

o2n_python_ok() {
    "$1" -c 'import sys; sys.exit(sys.version_info < (3, 10))' >/dev/null 2>&1
}
if ! o2n_python_ok python3; then
    o2n_n=20
    while [ "$o2n_n" -ge 10 ]; do
        o2n_py="$(command -v "python3.$o2n_n" 2>/dev/null || true)"
        if [ -n "$o2n_py" ] && o2n_python_ok "$o2n_py"; then
            mkdir -p "$O2N_ROOT/external/pybin"
            ln -sf "$o2n_py" "$O2N_ROOT/external/pybin/python3"
            break
        fi
        o2n_n=$((o2n_n - 1))
    done
    unset o2n_n o2n_py
fi
if [ -L "$O2N_ROOT/external/pybin/python3" ] && o2n_python_ok "$O2N_ROOT/external/pybin/python3"; then
    case ":$PATH:" in
        *":$O2N_ROOT/external/pybin:"*) ;;
        *) export PATH="$O2N_ROOT/external/pybin:$PATH" ;;
    esac
fi
unset -f o2n_python_ok
