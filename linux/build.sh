#!/usr/bin/env bash
# Native Arch Linux build. The game and its dependencies are built on the host; no container is used.
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

BUILD_DIR="${BUILD_DIR:-build/linux}"
DXVK_VERSION="v3.2.1"
DXVK_SOURCE_DIR="${DXVK_SOURCE_DIR:-$ROOT/build/dxvk}"
DXVK_BUILD_DIR="${DXVK_BUILD_DIR:-$ROOT/build/dxvk-build}"
VKD3D_VERSION="vkd3d-2.2"
VKD3D_SOURCE_DIR="${VKD3D_SOURCE_DIR:-$ROOT/build/vkd3d}"
VKD3D_PREFIX="${VKD3D_PREFIX:-$ROOT/build/vkd3d-prefix}"
WINE_INCLUDE="${WINE_INCLUDE:-/usr/include/wine/windows}"

if [[ "$BUILD_DIR" = /* ]]; then
    BUILD_DIR_ABS="$BUILD_DIR"
else
    BUILD_DIR_ABS="$ROOT/$BUILD_DIR"
fi

missing_commands=()
for command in clang clang++ gcc objcopy cmake ninja meson git python3 pkg-config flex bison make widl autoconf automake libtoolize; do
    command -v "$command" >/dev/null 2>&1 || missing_commands+=("$command")
done

missing_modules=()
for module in sdl3 libavformat libavcodec libswscale libswresample libavutil; do
    pkg-config --exists "$module" || missing_modules+=("$module")
done

missing_runtime=()
[[ -d "$WINE_INCLUDE" ]] || missing_runtime+=("Wine headers: $WINE_INCLUDE")
perl -MJSON -e 1 >/dev/null 2>&1 || missing_runtime+=("Perl JSON module (install perl-json)")

if (("${#missing_commands[@]}" || "${#missing_modules[@]}" || "${#missing_runtime[@]}")); then
    echo "Missing Arch Linux build dependencies:" >&2
    (("${#missing_commands[@]}")) && printf 'Commands: %s\n' "${missing_commands[*]}" >&2
    (("${#missing_modules[@]}")) && printf 'pkg-config modules: %s\n' "${missing_modules[*]}" >&2
    (("${#missing_runtime[@]}")) && printf 'Other: %s\n' "${missing_runtime[*]}" >&2
    echo >&2
    echo "Install the required packages with:" >&2
    echo "  sudo pacman -S --needed base-devel clang cmake ffmpeg flex bison git glslang ninja pkgconf python sdl3 spirv-headers vulkan-headers vulkan-icd-loader wine perl-json meson" >&2
    exit 1
fi

# Runtime data is pinned as a Git submodule. Source-only CI can skip its large checkout.
if [[ "${PIRATES_SKIP_RESOURCE_FETCH:-0}" != "1" ]]; then
    git submodule update --init --depth 1 -- resources

    for path in Assets/Pak Assets/Shaders/FX Config.ini custom; do
        if [[ ! -e "$ROOT/resources/$path" ]]; then
            echo "Required game resources are missing: resources/$path" >&2
            exit 1
        fi
    done
else
    echo "Skipping runtime resource checkout (PIRATES_SKIP_RESOURCE_FETCH=1)"
fi

# Prepare Gamebryo once. The Linux patch is applied on top of the shared port.
if [[ ! -d build/gamebryo/src ]]; then
    python3 tools/gamebryo/port.py prepare
fi

if ! git apply --reverse --check -p2 --directory=build/gamebryo/src linux/gamebryo-linux.patch >/dev/null 2>&1; then
    python3 linux/tools/enginepatch.py apply
fi

# The source list is generated from the checked-in project manifest; casefix handles Windows-era include casing.
python3 linux/tools/gensources.py
python3 linux/tools/casefix.py "$WINE_INCLUDE"

# Build the vkd3d-shader 2.2 API used by this port. Arch currently ships 2.1, which is too old.
if [[ ! -f "$VKD3D_PREFIX/lib/libvkd3d-shader.a" ]]; then
    if [[ ! -f "$VKD3D_SOURCE_DIR/configure" ]]; then
        if [[ -e "$VKD3D_SOURCE_DIR" ]]; then
            echo "vkd3d source directory exists but has no configure script: $VKD3D_SOURCE_DIR" >&2
            exit 1
        fi
        mkdir -p "$(dirname "$VKD3D_SOURCE_DIR")"
        git clone --depth 1 --branch "$VKD3D_VERSION"             https://gitlab.winehq.org/wine/vkd3d.git "$VKD3D_SOURCE_DIR"
    fi

    (
        cd "$VKD3D_SOURCE_DIR"
        ./autogen.sh
        ./configure WIDL="$(command -v widl)"             --prefix="$VKD3D_PREFIX"             --disable-tests --disable-demos --disable-doc             --enable-static --disable-shared --with-pic             CFLAGS="-O2 -fPIC"
        make -j"$(nproc)"
        make install
    )
fi

# Build the pinned DXVK Native SDL3 backend locally. The installed .so lives beside the game binary.
if [[ ! -f "$DXVK_SOURCE_DIR/meson.build" ]]; then
    if [[ -e "$DXVK_SOURCE_DIR" ]]; then
        echo "DXVK source directory exists but is not a DXVK checkout: $DXVK_SOURCE_DIR" >&2
        exit 1
    fi
    mkdir -p "$(dirname "$DXVK_SOURCE_DIR")"
    git clone --depth 1 --branch "$DXVK_VERSION" --recurse-submodules --shallow-submodules \
        https://github.com/doitsujin/dxvk.git "$DXVK_SOURCE_DIR"
fi

if [[ -f "$DXVK_BUILD_DIR/build.ninja" ]]; then
    meson configure "$DXVK_BUILD_DIR" --prefix "$BUILD_DIR_ABS" --libdir lib
else
    rm -rf "$DXVK_BUILD_DIR"
    CC=clang CXX=clang++ meson setup "$DXVK_BUILD_DIR" "$DXVK_SOURCE_DIR" \
        --buildtype=release --prefix "$BUILD_DIR_ABS" --libdir lib \
        -Dnative_sdl3=enabled -Dnative_sdl2=disabled -Dnative_glfw=disabled \
        -Denable_d3d8=false -Denable_d3d10=false -Denable_d3d11=false -Denable_dxgi=false
fi

ninja -C "$DXVK_BUILD_DIR"
ninja -C "$DXVK_BUILD_DIR" install

mkdir -p "$BUILD_DIR_ABS"
extra_cmake_args=()
if [[ -n "${CMAKE_ARGS:-}" ]]; then
    read -r -a extra_cmake_args <<< "$CMAKE_ARGS"
fi

cmake -S linux -B "$BUILD_DIR_ABS" -G Ninja \
    -DCMAKE_C_COMPILER=clang \
    -DCMAKE_CXX_COMPILER=clang++ \
    -DCMAKE_EXPORT_COMPILE_COMMANDS=ON \
    -DWINE_INCLUDE="$WINE_INCLUDE" \
    -DVKD3D_PREFIX="$VKD3D_PREFIX" \
    -DDXVK_PREFIX="$BUILD_DIR_ABS" \
    "${extra_cmake_args[@]}"

ninja -C "$BUILD_DIR_ABS" "$@"
echo "Built: $BUILD_DIR_ABS/pirates64"
